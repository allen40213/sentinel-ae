"""Durable local action journal (SQLite, WAL) with a hash chain.

Intent is written *before* dispatch. After a crash, any intent that reached
DISPATCHED without a recorded result becomes UNKNOWN and blocks duplicates of
that effect; it is never retried automatically.
"""

from __future__ import annotations

import hashlib
import json
import sqlite3
import threading
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path

PENDING, DISPATCHED, KNOWN_OK, KNOWN_FAILED, UNKNOWN, ABANDONED = (
    "pending", "dispatched", "known_ok", "known_failed", "unknown", "abandoned",
)
BLOCKING = {DISPATCHED, KNOWN_OK, UNKNOWN}


@dataclass
class Intent:
    ticket_id: str
    task_id: str
    step_id: str
    effect_key: str
    idempotent: bool
    status: str
    detail: str


class ActionJournal:
    def __init__(self, path: str | Path = ":memory:") -> None:
        self.path = str(path)
        if self.path != ":memory:":
            Path(self.path).parent.mkdir(parents=True, exist_ok=True)
        self._lock = threading.Lock()
        self._db = sqlite3.connect(self.path, check_same_thread=False, isolation_level=None)
        self._db.execute("PRAGMA journal_mode=WAL" if self.path != ":memory:" else "PRAGMA journal_mode=MEMORY")
        self._db.execute("PRAGMA synchronous=FULL")
        self._db.executescript(
            """
            CREATE TABLE IF NOT EXISTS intents(
              seq INTEGER PRIMARY KEY AUTOINCREMENT,
              ticket_id TEXT UNIQUE NOT NULL, task_id TEXT NOT NULL, step_id TEXT NOT NULL,
              effect_key TEXT NOT NULL, idempotent INTEGER NOT NULL, status TEXT NOT NULL,
              detail TEXT NOT NULL DEFAULT '', updated TEXT NOT NULL, row_hash TEXT NOT NULL);
            CREATE INDEX IF NOT EXISTS intents_effect ON intents(effect_key);
            CREATE TABLE IF NOT EXISTS tasks(
              task_id TEXT PRIMARY KEY, state TEXT NOT NULL, payload TEXT NOT NULL, updated TEXT NOT NULL);
            CREATE TABLE IF NOT EXISTS audit(
              seq INTEGER PRIMARY KEY AUTOINCREMENT, ts TEXT NOT NULL, kind TEXT NOT NULL,
              payload TEXT NOT NULL, prev_hash TEXT NOT NULL, hash TEXT NOT NULL);
            """
        )

    # ------------------------------------------------------------ helpers
    @staticmethod
    def _now() -> str:
        return datetime.now(timezone.utc).isoformat()

    def _hash(self, *parts: str) -> str:
        return hashlib.sha256("\x1f".join(parts).encode()).hexdigest()

    def audit(self, kind: str, payload: dict) -> None:
        """Append-only sanitized audit record, hash-chained for tamper evidence."""
        with self._lock:
            row = self._db.execute("SELECT hash FROM audit ORDER BY seq DESC LIMIT 1").fetchone()
            prev = row[0] if row else "0" * 64
            body = json.dumps(payload, sort_keys=True, default=str)
            ts = self._now()
            self._db.execute(
                "INSERT INTO audit(ts, kind, payload, prev_hash, hash) VALUES (?,?,?,?,?)",
                (ts, kind, body, prev, self._hash(prev, ts, kind, body)),
            )

    def verify_audit_chain(self) -> bool:
        prev = "0" * 64
        for ts, kind, body, p, h in self._db.execute("SELECT ts, kind, payload, prev_hash, hash FROM audit ORDER BY seq"):
            if p != prev or self._hash(prev, ts, kind, body) != h:
                return False
            prev = h
        return True

    def audit_rows(self, limit: int = 200) -> list[tuple[str, str, str]]:
        return list(self._db.execute("SELECT ts, kind, payload FROM audit ORDER BY seq DESC LIMIT ?", (limit,)))

    # ------------------------------------------------------------ intents
    def record_intent(self, ticket_id: str, task_id: str, step_id: str, effect_key: str, idempotent: bool) -> None:
        with self._lock:
            self._db.execute(
                "INSERT INTO intents(ticket_id, task_id, step_id, effect_key, idempotent, status, updated, row_hash)"
                " VALUES (?,?,?,?,?,?,?,?)",
                (ticket_id, task_id, step_id, effect_key, int(idempotent), PENDING, self._now(),
                 self._hash(ticket_id, effect_key, PENDING)),
            )

    def set_status(self, ticket_id: str, status: str, detail: str = "") -> None:
        with self._lock:
            cur = self._db.execute(
                "UPDATE intents SET status=?, detail=?, updated=?, row_hash=? WHERE ticket_id=?",
                (status, detail[:500], self._now(), self._hash(ticket_id, status, detail), ticket_id),
            )
            if cur.rowcount != 1:
                raise KeyError(ticket_id)

    def get(self, ticket_id: str) -> Intent | None:
        r = self._db.execute(
            "SELECT ticket_id, task_id, step_id, effect_key, idempotent, status, detail FROM intents WHERE ticket_id=?",
            (ticket_id,),
        ).fetchone()
        return Intent(r[0], r[1], r[2], r[3], bool(r[4]), r[5], r[6]) if r else None

    def intents_for_effect(self, effect_key: str) -> list[Intent]:
        rows = self._db.execute(
            "SELECT ticket_id, task_id, step_id, effect_key, idempotent, status, detail FROM intents WHERE effect_key=? ORDER BY seq",
            (effect_key,),
        ).fetchall()
        return [Intent(r[0], r[1], r[2], r[3], bool(r[4]), r[5], r[6]) for r in rows]

    def duplicate_block_reason(self, effect_key: str, idempotent: bool, max_dispatches: int) -> str | None:
        prior = self.intents_for_effect(effect_key)
        if not idempotent:
            for i in prior:
                if i.status == UNKNOWN:
                    return "A previous attempt has an unknown outcome. Inspect the record before any further write."
                if i.status in (DISPATCHED, PENDING):
                    return "A previous attempt was interrupted mid-dispatch; outcome must be reconciled first."
                if i.status == KNOWN_OK:
                    return "This exact write already succeeded; repeating it would duplicate the effect."
        attempts = sum(1 for i in prior if i.status not in (ABANDONED,))
        if attempts >= max_dispatches:
            return f"Retry budget exhausted ({attempts}/{max_dispatches} dispatches)."
        return None

    def reconcile_after_restart(self) -> list[Intent]:
        """Called at startup. PENDING (never dispatched) -> ABANDONED; DISPATCHED -> UNKNOWN."""
        changed: list[Intent] = []
        rows = self._db.execute(
            "SELECT ticket_id, task_id, step_id, effect_key, idempotent, status, detail FROM intents WHERE status IN (?,?)",
            (PENDING, DISPATCHED),
        ).fetchall()
        for r in rows:
            new = ABANDONED if r[5] == PENDING else UNKNOWN
            self.set_status(r[0], new, "crash reconciliation: " + ("never dispatched" if new == ABANDONED else "outcome unknown"))
            changed.append(Intent(r[0], r[1], r[2], r[3], bool(r[4]), new, ""))
        if changed:
            self.audit("reconcile", {"intents": [(c.ticket_id, c.status) for c in changed]})
        return changed

    def unknown_intents(self, task_id: str | None = None) -> list[Intent]:
        q = "SELECT ticket_id, task_id, step_id, effect_key, idempotent, status, detail FROM intents WHERE status=?"
        args: tuple = (UNKNOWN,)
        if task_id:
            q += " AND task_id=?"
            args += (task_id,)
        return [Intent(r[0], r[1], r[2], r[3], bool(r[4]), r[5], r[6]) for r in self._db.execute(q, args)]

    def resolve_unknown(self, ticket_id: str, observed_ok: bool, evidence: str, user_confirmed: bool = False) -> None:
        """Reconciliation from fresh observation (never by re-dispatching).

        user_confirmed=True with observed_ok=False records that the user checked the
        external record and the write did not apply; it no longer counts as an attempt,
        so a new attempt is possible only through a fresh plan and fresh approval."""
        i = self.get(ticket_id)
        if i is None or i.status != UNKNOWN:
            raise ValueError("not an unknown intent")
        status = KNOWN_OK if observed_ok else (ABANDONED if user_confirmed else KNOWN_FAILED)
        self.set_status(ticket_id, status, "reconciled: " + evidence)
        self.audit("reconcile_resolved", {"ticket": ticket_id, "ok": observed_ok})

    # ------------------------------------------------------------ tasks
    def save_task(self, task_id: str, state: str, payload: dict) -> None:
        with self._lock:
            self._db.execute(
                "INSERT INTO tasks(task_id, state, payload, updated) VALUES (?,?,?,?) "
                "ON CONFLICT(task_id) DO UPDATE SET state=excluded.state, payload=excluded.payload, updated=excluded.updated",
                (task_id, state, json.dumps(payload, default=str), self._now()),
            )

    def load_tasks(self) -> list[tuple[str, str, dict]]:
        return [(t, s, json.loads(p)) for t, s, p in self._db.execute("SELECT task_id, state, payload FROM tasks")]

    def close(self) -> None:
        self._db.close()
