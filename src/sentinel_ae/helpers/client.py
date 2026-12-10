"""Spawn and talk to a native helper; expose it as a SurfaceAdapter."""

from __future__ import annotations

import json
import os
import platform
import queue
import secrets
import subprocess
import sys
import threading
from pathlib import Path
from typing import Any

from ..adapters.base import SurfaceAdapter, all_unavailable, current_os_family
from ..broker import DispatchRejected, DispatchTimeout, ExecutionLease
from ..clock import SYSTEM_CLOCK, Clock
from ..contracts import (
    ActionReceipt,
    ActionStep,
    CapabilityReport,
    DispatchTicket,
    EffectStatus,
    Observation,
    SceneNode,
    Surface,
    Trust,
)
from ..records import probe_records
from ..scene import compute_edges
from .protocol import MAX_LINE, PROTOCOL_VERSION

REPO_ROOT = Path(__file__).resolve().parents[3]


def default_helper_command() -> tuple[list[str] | None, str]:
    env = os.environ.get("SENTINEL_HELPER")
    if env:
        return [env], "SENTINEL_HELPER"
    system = platform.system()
    if system == "Linux":
        return [sys.executable, "-m", "sentinel_ae.helpers.linux_helper"], "python linux helper"
    if system == "Darwin":
        p = REPO_ROOT / "native/macos/.build/release/sentinel-macos-helper"
        return ([str(p)], "swift helper") if p.exists() else (None, f"macOS helper not built ({p}); run native/macos build")
    if system == "Windows":
        for c in ("native/windows/build/Release/sentinel-windows-helper.exe", "native/windows/build/sentinel-windows-helper.exe"):
            p = REPO_ROOT / c
            if p.exists():
                return [str(p)], "C++/WinRT helper"
        return None, "Windows helper not built; run native/windows build"
    return None, f"unsupported OS {system}"


class HelperError(Exception):
    pass


class HelperProcess:
    def __init__(self, cmd: list[str], key: bytes, timeout_s: float = 5.0) -> None:
        self.key = key
        self.timeout_s = timeout_s
        env = dict(os.environ)
        env.setdefault("PYTHONPATH", str(REPO_ROOT / "src"))
        self.proc = subprocess.Popen(cmd, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                                     text=True, encoding="utf-8", errors="replace", bufsize=1, env=env)
        self._q: queue.Queue[dict] = queue.Queue()
        self._id = 0
        self._lock = threading.Lock()
        self._wlock = threading.Lock()
        threading.Thread(target=self._reader, daemon=True).start()
        threading.Thread(target=self._stderr, daemon=True).start()
        self.stderr_tail: list[str] = []
        self.info = self.request("hello", key=key.hex(), protocol=PROTOCOL_VERSION)

    def _reader(self) -> None:
        assert self.proc.stdout
        for line in self.proc.stdout:
            if len(line) > MAX_LINE:
                continue
            try:
                self._q.put(json.loads(line))
            except json.JSONDecodeError:
                continue

    def _stderr(self) -> None:
        assert self.proc.stderr
        for line in self.proc.stderr:
            self.stderr_tail = (self.stderr_tail + [line.rstrip()])[-20:]

    def request(self, op: str, timeout_s: float | None = None, **kw: Any) -> dict:
        with self._lock:
            self._id += 1
            rid = self._id
            if self.proc.poll() is not None:
                raise HelperError(f"helper exited ({self.proc.returncode}): {' | '.join(self.stderr_tail[-3:])}")
            self._write({"id": rid, "op": op, **kw})
            deadline = timeout_s or self.timeout_s
            while True:
                try:
                    msg = self._q.get(timeout=deadline)
                except queue.Empty:
                    raise TimeoutError(f"helper did not answer {op} within {deadline}s") from None
                if msg.get("id") == rid:
                    if not msg.get("ok", False):
                        raise HelperError(msg.get("error", "helper error"))
                    return msg

    def _write(self, msg: dict) -> None:
        assert self.proc.stdin
        with self._wlock:
            self.proc.stdin.write(json.dumps(msg) + "\n")
            self.proc.stdin.flush()

    def notify(self, op: str, **kw: Any) -> None:
        """Fire-and-forget (stop path): never waits behind an in-flight request."""
        if self.proc.poll() is None:
            self._write({"id": -1, "op": op, **kw})

    def close(self) -> None:
        try:
            self.request("shutdown", timeout_s=1)
        except Exception:
            pass
        try:
            self.proc.terminate()
            self.proc.wait(timeout=2)
        except Exception:
            self.proc.kill()


class HelperAdapter(SurfaceAdapter):
    """Native desktop adapter backed by a platform helper process."""

    surface = Surface.NATIVE
    is_fixture = False

    def __init__(self, key: bytes, lease: ExecutionLease, target: dict[str, Any], scope_app: str,
                 cmd: list[str] | None = None, clock: Clock = SYSTEM_CLOCK) -> None:
        self.key, self.lease, self.target, self.scope_app, self.clock = key, lease, target, scope_app, clock
        self.name = f"native-{current_os_family()}"
        found, why = (cmd, "explicit") if cmd else default_helper_command()
        self.unavailable_reason = "" if found else why
        self.proc: HelperProcess | None = None
        self._pushed_lease: tuple[str | None, int] = (None, -1)
        self._last_scene_revision = 0
        self._cmd = found

    def _ensure(self) -> HelperProcess:
        if self.proc is None:
            if not self._cmd:
                raise HelperError(self.unavailable_reason)
            self.proc = HelperProcess(self._cmd, self.key)
            self.name = f"native-{self.proc.info.get('helper', current_os_family())}"
        return self.proc

    def capabilities(self) -> CapabilityReport:
        try:
            raw = self._ensure().request("capabilities")["report"]
            return CapabilityReport.model_validate(raw)
        except Exception as e:
            fam = current_os_family()
            return CapabilityReport(backend=self.name, os_family=fam if fam in ("macos", "windows", "linux") else "any",
                                    capabilities=all_unavailable(f"native helper unavailable: {e}"))

    def observe(self, task_id: str) -> Observation:
        recv0 = self.clock.monotonic_ns()
        msg = self._ensure().request("observe", task_id=task_id, target=self.target,
                                     budget={"max_nodes": 1500, "max_depth": 40, "max_ms": 2000}, timeout_s=6)
        p = msg["observation"]
        now = self.clock.monotonic_ns()
        age_ns = int(float(p.pop("age_ms", 0)) * 1e6)
        frame_age = p.pop("frame_age_ms", None)
        nodes = [SceneNode.model_validate(n) for n in p.pop("nodes", [])]
        self._last_scene_revision = int(p.get("scene_revision", 0))
        obs = Observation(
            task_id=task_id, monotonic_ns=max(recv0, now - age_ns), producer=self.name, trust=Trust.STRUCTURAL,
            nodes=nodes, frame_monotonic_ns=(now - int(float(frame_age) * 1e6)) if frame_age is not None else None,
            records=probe_records([n.name for n in nodes]), **p,
        )
        obs.edges = compute_edges(obs)
        if not self.scope_app and self.target.get("pid"):
            self.scope_app = obs.app_identity  # helper matched by pid only; bind scope to that app
        return obs

    def _sync_lease(self) -> None:
        cur = (self.lease.token, self.lease.epoch)
        if cur != self._pushed_lease and self.proc is not None:
            if cur[0] is None:
                self.proc.request("revoke")
            else:
                self.proc.request("lease", token=cur[0], epoch=cur[1])
            self._pushed_lease = cur

    def dispatch(self, ticket: DispatchTicket, step: ActionStep, node: SceneNode) -> ActionReceipt:
        start = self.clock.monotonic_ns()
        proc = self._ensure()
        self._sync_lease()
        try:
            msg = proc.request("dispatch", ticket=ticket.model_dump(), step={"kind": step.kind.value, "params": step.params},
                               node_id=node.node_id, scene_revision=self._last_scene_revision,
                               timeout_s=step.deadline_ms / 1000)
        except TimeoutError as e:
            raise DispatchTimeout(str(e)) from e
        except HelperError as e:
            raise DispatchRejected(str(e)) from e  # helper refuses before acting
        r = msg["receipt"]
        return ActionReceipt(ticket_id=ticket.ticket_id, backend=self.name, resolved_target=node.node_id, start_ns=start,
                             end_ns=self.clock.monotonic_ns(), result=r.get("result", "dispatched"),
                             effect=EffectStatus(r.get("effect", "unknown")), detail=str(r.get("detail", ""))[:500])

    def cancel(self) -> None:
        if self.proc is not None:
            try:
                self.proc.notify("revoke")
                self._pushed_lease = (None, self.lease.epoch)
            except Exception:
                pass

    def release_all_input(self) -> None:
        if self.proc is not None:
            self.proc.notify("release_all_input")

    def capture_png(self) -> dict:
        return self._ensure().request("capture", target=self.target, timeout_s=5)

    def close(self) -> None:
        if self.proc is not None:
            self.proc.close()
            self.proc = None


def new_session_key() -> bytes:
    return secrets.token_bytes(32)
