"""Local vault: Markdown + YAML front matter (human-editable source of truth) with a
rebuildable SQLite index (FTS5 when the startup probe finds it, LIKE otherwise).

No sync, no cloud, no third-party plugins. Deletion removes the file, derived index
rows and evidence-manifest references. Physical SSD erasure cannot be promised.
"""

from __future__ import annotations

import json
import os
import platform
import re
import shutil
import sqlite3
import subprocess
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any

import yaml

REQUIRED_META = (
    "type", "source", "created", "updated", "verified", "sensitivity",
    "approval", "retention", "app_scope", "supersedes",
)
SECRETISH = re.compile(r"(password|passcode|secret|token|api[_-]?key|bearer)\s*[:=]", re.IGNORECASE)
TASK_RETENTION_DAYS = 30


def fts5_available() -> bool:
    try:
        con = sqlite3.connect(":memory:")
        con.execute("CREATE VIRTUAL TABLE t USING fts5(x)")
        con.close()
        return True
    except sqlite3.OperationalError:
        return False


def storage_encryption_status(path: Path) -> tuple[str, str]:
    """Best-effort, read-only detection. Returns (verified|unverified, reason)."""
    system = platform.system()
    try:
        if system == "Darwin":
            out = subprocess.run(["fdesetup", "status"], capture_output=True, text=True, timeout=3).stdout
            if "FileVault is On" in out:
                return "verified", "FileVault reports On"
            return "unverified", out.strip()[:200] or "FileVault status unknown"
        if system == "Linux":
            target = str(path.resolve())
            best = ("", "")
            with open("/proc/mounts") as f:
                for line in f:
                    dev, mnt = line.split()[:2]
                    if target.startswith(mnt) and len(mnt) > len(best[1]):
                        best = (dev, mnt)
            dev = best[0]
            if dev.startswith("/dev/mapper/") or dev.startswith("/dev/dm-"):
                if shutil.which("lsblk"):
                    out = subprocess.run(["lsblk", "-s", "-no", "TYPE", dev], capture_output=True, text=True, timeout=3).stdout
                    if "crypt" in out.split():
                        return "verified", f"{dev} is backed by dm-crypt/LUKS"
            return "unverified", f"vault device {dev or 'unknown'} not confirmed as LUKS"
        if system == "Windows":
            return "unverified", "BitLocker status needs an elevated query; not performed (no automatic elevation)"
    except Exception as e:  # pragma: no cover - environment dependent
        return "unverified", f"detection failed: {e}"
    return "unverified", f"unsupported OS {system}"


def _now() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat()


def _retry_sharing_violation(fn: Any, attempts: int = 20) -> Any:
    """On Windows, os.replace onto a file another thread has open (or an open racing that replace)
    fails with PermissionError; both are transient, so retry briefly."""
    for i in range(attempts):
        try:
            return fn()
        except PermissionError:
            if os.name != "nt" or i == attempts - 1:
                raise
            time.sleep(0.01)


def _write_md(path: Path, meta: dict[str, Any], body: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text("---\n" + yaml.safe_dump(meta, sort_keys=True) + "---\n" + body, encoding="utf-8")
    _retry_sharing_violation(lambda: os.replace(tmp, path))


def _read_md(path: Path) -> tuple[dict[str, Any], str]:
    text = _retry_sharing_violation(lambda: path.read_text(encoding="utf-8"))
    if not text.startswith("---\n"):
        raise ValueError(f"{path} has no front matter")
    _, fm, body = text.split("---\n", 2)
    meta = yaml.safe_load(fm) or {}
    if not isinstance(meta, dict):
        raise ValueError("front matter must be a mapping")
    return meta, body


class VaultPolicyError(Exception):
    pass


class Vault:
    def __init__(self, root: str | Path, allow_unverified_storage: bool = False) -> None:
        self.root = Path(root)
        self.root.mkdir(parents=True, exist_ok=True)
        try:
            os.chmod(self.root, 0o700)
        except OSError:
            pass
        self.encryption, self.encryption_reason = storage_encryption_status(self.root)
        self.allow_unverified = allow_unverified_storage
        self.fts5 = fts5_available()
        self._db = sqlite3.connect(str(self.root / "index.sqlite"), check_same_thread=False)
        self._init_index()

    # ------------------------------------------------------------ policy
    @property
    def sensitive_memory_enabled(self) -> bool:
        return self.encryption == "verified" or self.allow_unverified

    def status(self) -> dict[str, Any]:
        return {
            "root": str(self.root), "encryption": self.encryption, "encryption_reason": self.encryption_reason,
            "sensitive_memory_enabled": self.sensitive_memory_enabled, "fts5": self.fts5,
        }

    def _guard(self, sensitivity: str, text: str) -> None:
        if SECRETISH.search(text):
            raise VaultPolicyError("Refusing to store text that looks like a credential.")
        if sensitivity == "sensitive" and not self.sensitive_memory_enabled:
            raise VaultPolicyError("Encrypted storage is not verified; sensitive memory is disabled.")

    # ------------------------------------------------------------ index
    def _init_index(self) -> None:
        if self.fts5:
            self._db.execute("CREATE VIRTUAL TABLE IF NOT EXISTS docs USING fts5(path UNINDEXED, kind UNINDEXED, body)")
        else:
            self._db.execute("CREATE TABLE IF NOT EXISTS docs(path TEXT, kind TEXT, body TEXT)")
        self._db.commit()

    def _index(self, rel: str, kind: str, body: str) -> None:
        self._db.execute("DELETE FROM docs WHERE path=?", (rel,))
        self._db.execute("INSERT INTO docs(path, kind, body) VALUES (?,?,?)", (rel, kind, body))
        self._db.commit()

    def rebuild_index(self) -> int:
        self._db.execute("DELETE FROM docs")
        n = 0
        for p in self.root.rglob("*.md"):
            try:
                meta, body = _read_md(p)
            except ValueError:
                continue
            self._db.execute("INSERT INTO docs(path, kind, body) VALUES (?,?,?)", (str(p.relative_to(self.root)), meta.get("type", ""), body))
            n += 1
        self._db.commit()
        return n

    def search(self, query: str, limit: int = 10) -> list[tuple[str, str]]:
        if self.fts5:
            q = " ".join('"' + w.replace('"', "") + '"' for w in query.split() if w)
            if not q:
                return []
            rows = self._db.execute("SELECT path, kind FROM docs WHERE docs MATCH ? LIMIT ?", (q, limit)).fetchall()
        else:
            rows = self._db.execute("SELECT path, kind FROM docs WHERE body LIKE ? LIMIT ?", (f"%{query}%", limit)).fetchall()
        return [(r[0], r[1]) for r in rows]

    def index_paths(self) -> list[str]:
        return [r[0] for r in self._db.execute("SELECT path FROM docs")]

    # ------------------------------------------------------------ records
    def _meta(self, kind: str, source: str, sensitivity: str, approval: str, retention: str, app_scope: str,
              created: str | None = None) -> dict[str, Any]:
        now = _now()
        return {"type": kind, "source": source, "created": created or now, "updated": now, "verified": now,
                "sensitivity": sensitivity, "approval": approval, "retention": retention,
                "app_scope": app_scope, "supersedes": []}

    def save_preferences(self, prefs: dict[str, Any]) -> Path:
        body = "# Presentation preferences\n\n" + "\n".join(f"- {k}: {json.dumps(v)}" for k, v in sorted(prefs.items())) + "\n"
        self._guard("normal", body)
        path = self.root / "preferences" / "presentation.md"
        created = None
        if path.exists():
            created = _read_md(path)[0].get("created")
        meta = self._meta("preference", "user", "normal", "user_approved", "until_changed", "sentinel", created)
        meta["values"] = prefs
        _write_md(path, meta, body)
        self._index("preferences/presentation.md", "preference", body)
        return path

    def load_preferences(self) -> dict[str, Any]:
        path = self.root / "preferences" / "presentation.md"
        if not path.exists():
            return {}
        meta, _ = _read_md(path)
        vals = meta.get("values", {})
        return vals if isinstance(vals, dict) else {}

    def save_checkpoint(self, *, task_id: str, goal: str, state: str, completed: list[str], unresolved: list[str],
                        next_step: str, app: str) -> Path:
        if not re.fullmatch(r"[A-Za-z0-9_-]{1,64}", task_id):
            raise VaultPolicyError("invalid task id")
        body = (
            f"# Task checkpoint\n\nGoal: {goal}\n\nState: {state}\n\n## Verified completed steps\n"
            + "".join(f"- {c}\n" for c in completed or ["(none)"])
            + "\n## Unresolved\n" + "".join(f"- {u}\n" for u in unresolved or ["(none)"])
            + f"\n## Next step\n{next_step or '(none)'}\n\n"
            "Live state must be re-inspected before resuming; this note is not evidence of current screen state.\n"
        )
        self._guard("task_metadata", body)
        path = self.root / "tasks" / task_id / "checkpoint.md"
        created = _read_md(path)[0].get("created") if path.exists() else None
        meta = self._meta("checkpoint", "sentinel_verified_events", "task_metadata", "automatic_task_metadata",
                          f"{TASK_RETENTION_DAYS}d", app, created)
        meta.update({"task_id": task_id, "state": state, "next_step": next_step, "completed": completed, "unresolved": unresolved, "goal": goal})
        _write_md(path, meta, body)
        self._index(f"tasks/{task_id}/checkpoint.md", "checkpoint", body)
        return path

    def list_checkpoints(self) -> list[dict[str, Any]]:
        out = []
        for p in sorted((self.root / "tasks").glob("*/checkpoint.md")):
            try:
                meta, _ = _read_md(p)
            except ValueError:
                continue
            out.append(meta)
        return sorted(out, key=lambda m: m.get("updated", ""), reverse=True)

    def load_checkpoint(self, task_id: str) -> dict[str, Any] | None:
        p = self.root / "tasks" / task_id / "checkpoint.md"
        return _read_md(p)[0] if p.exists() else None

    def add_evidence(self, ref: str, task_id: str, note: str) -> None:
        self._guard("task_metadata", note)
        mf = self.root / "evidence" / "manifest.jsonl"
        mf.parent.mkdir(parents=True, exist_ok=True)
        with mf.open("a", encoding="utf-8") as f:
            f.write(json.dumps({"ref": ref, "task_id": task_id, "note": note, "at": _now()}) + "\n")

    def evidence_for(self, task_id: str) -> list[dict]:
        mf = self.root / "evidence" / "manifest.jsonl"
        if not mf.exists():
            return []
        return [r for r in (json.loads(x) for x in mf.read_text().splitlines() if x.strip()) if r.get("task_id") == task_id]

    def delete_task(self, task_id: str) -> None:
        """Remove checkpoint/summary files, index rows and evidence references."""
        d = self.root / "tasks" / task_id
        if d.exists():
            shutil.rmtree(d)
        self._db.execute("DELETE FROM docs WHERE path LIKE ?", (f"tasks/{task_id}/%",))
        self._db.commit()
        mf = self.root / "evidence" / "manifest.jsonl"
        if mf.exists():
            keep = [x for x in mf.read_text().splitlines() if x.strip() and json.loads(x).get("task_id") != task_id]
            mf.write_text("".join(k + "\n" for k in keep))

    def purge_expired(self, now: datetime | None = None) -> list[str]:
        now = now or datetime.now(timezone.utc)
        removed = []
        for meta in self.list_checkpoints():
            try:
                updated = datetime.fromisoformat(str(meta["updated"]))
            except (KeyError, ValueError):
                continue
            if now - updated > timedelta(days=TASK_RETENTION_DAYS):
                self.delete_task(meta["task_id"])
                removed.append(meta["task_id"])
        return removed

    def close(self) -> None:
        self._db.close()
