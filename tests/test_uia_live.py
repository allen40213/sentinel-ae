r"""Live Windows UI Automation validation: the built C++/WinRT helper against the Qt native fixture app.

Requires an interactive desktop session and the helper built at native/windows/build/Release.
Fixture and helper run at the same integrity level as the test process (no elevation tricks). Run with:
    SENTINEL_LIVE_UIA=1 .venv\Scripts\python -m pytest -q -m uia
Set SENTINEL_LIVE_EVIDENCE=<dir> to save helper captures (Windows.Graphics.Capture PNGs) of each stage.
"""

import base64
import ctypes
import json
import os
import signal
import subprocess
import sys
import time
from pathlib import Path

import pytest

pytestmark = [pytest.mark.uia,
              pytest.mark.skipif(os.environ.get("SENTINEL_LIVE_UIA") != "1" or sys.platform != "win32",
                                 reason="set SENTINEL_LIVE_UIA=1 in an interactive Windows desktop session")]

APP = "Sentinel Native Fixture"
EVIDENCE = os.environ.get("SENTINEL_LIVE_EVIDENCE")


def _brief(payload: dict) -> str:
    out = []
    for k, v in payload.items():
        if k in ("receipt", "result"):
            out.append(f"{k}={v.model_dump(exclude={'start_ns', 'end_ns'}) if hasattr(v, 'model_dump') else v}")
    return "; ".join(out)


def _window_owner_pid(launcher_pid: int) -> int:
    """A venv python.exe is a redirector that starts the base interpreter as a child process, which then
    owns the Qt window. Target that child by pid (pids are authoritative in the helper)."""
    from ctypes import wintypes

    class PROCESSENTRY32W(ctypes.Structure):
        _fields_ = [("dwSize", wintypes.DWORD), ("cntUsage", wintypes.DWORD), ("th32ProcessID", wintypes.DWORD),
                    ("th32DefaultHeapID", ctypes.c_size_t), ("th32ModuleID", wintypes.DWORD),
                    ("cntThreads", wintypes.DWORD), ("th32ParentProcessID", wintypes.DWORD),
                    ("pcPriClassBase", ctypes.c_long), ("dwFlags", wintypes.DWORD), ("szExeFile", wintypes.WCHAR * 260)]

    k32 = ctypes.WinDLL("kernel32", use_last_error=True)
    k32.CreateToolhelp32Snapshot.restype = wintypes.HANDLE
    deadline = time.time() + 10
    while time.time() < deadline:
        snap = k32.CreateToolhelp32Snapshot(0x2, 0)  # TH32CS_SNAPPROCESS
        e = PROCESSENTRY32W()
        e.dwSize = ctypes.sizeof(e)
        child = None
        ok = k32.Process32FirstW(snap, ctypes.byref(e))
        while ok:
            if e.th32ParentProcessID == launcher_pid and e.szExeFile.lower().startswith("python"):
                child = e.th32ProcessID
            ok = k32.Process32NextW(snap, ctypes.byref(e))
        k32.CloseHandle(snap)
        if child:
            return child
        if os.path.normcase(sys.executable) == os.path.normcase(getattr(sys, "_base_executable", sys.executable)):
            return launcher_pid  # not a venv redirector
        time.sleep(0.1)
    return launcher_pid


def _fresh_values(target: dict) -> dict:
    """Independent read-back: a separate helper process and session key, never the writer's adapter."""
    from sentinel_ae.broker import ExecutionLease
    from sentinel_ae.helpers.client import HelperAdapter, new_session_key

    reader = HelperAdapter(new_session_key(), ExecutionLease(), target, scope_app=APP)
    try:
        obs = reader.observe("readback")
    finally:
        reader.close()
    vals = {n.name: n.value for n in obs.nodes if n.role in ("textbox", "password")}
    vals["status"] = next(n.name for n in obs.nodes if n.role == "label" and n.name.startswith("Record "))
    vals["_roles"] = sorted({n.role for n in obs.nodes})
    vals["_pin_protected"] = all(n.sensitivity.value == "protected" and n.value is None
                                 for n in obs.nodes if n.name == "Approver PIN" and n.role != "label")
    return vals


def _save_capture(ad, name: str) -> None:
    if not EVIDENCE:
        return
    shot = ad.capture_png()
    d = Path(EVIDENCE)
    d.mkdir(parents=True, exist_ok=True)
    (d / f"{name}.png").write_bytes(base64.b64decode(shot["png_b64"]))
    (d / f"{name}.ocr.json").write_text(json.dumps(shot.get("ocr_lines", []), indent=1))
    print("capture", name, shot["width"], "x", shot["height"], [ln["text"] for ln in shot.get("ocr_lines", [])], flush=True)


@pytest.fixture
def live(tmp_path):
    from sentinel_ae.broker import ActionBroker
    from sentinel_ae.coordinator import TaskRunner
    from sentinel_ae.helpers.client import HelperAdapter
    from sentinel_ae.journal import ActionJournal

    eff = tmp_path / "effects.json"
    env = {k: v for k, v in os.environ.items() if k != "QT_QPA_PLATFORM"}  # offscreen windows are not in the UIA tree
    app = subprocess.Popen([sys.executable, "-m", "sentinel_ae.fixtures_native.qt_timesheet", "--effects", str(eff)], env=env)
    pid = _window_owner_pid(app.pid)
    target = {"app_name": APP, "pid": pid}
    b = ActionBroker(ActionJournal())
    ad = HelperAdapter(b.key, b.lease, target, scope_app=APP)
    deadline = time.time() + 20
    while time.time() < deadline:
        try:
            if any(n.name == "Submit" for n in ad.observe("probe").nodes):
                break
        except Exception:
            time.sleep(0.3)
    r = TaskRunner(b, ad)
    r.events = []

    def on_event(kind, payload):
        r.events.append((kind, _brief(payload)))
        if r.events[-1][1]:
            print(kind, r.events[-1][1], flush=True)
        if kind == "verification" and r.obs is not None:
            print("nodes", [(n.node_id, n.role, n.name, n.value, n.source_ref) for n in r.obs.nodes], flush=True)
    r.on_event = on_event
    yield r, ad, eff, target
    ad.close()
    if pid != app.pid:
        os.kill(pid, signal.SIGTERM)  # TerminateProcess on the interpreter that owns the window
    app.terminate()
    app.wait(5)


def test_live_uia_capabilities(live):
    _, ad, _, _ = live
    rep = ad.capabilities()
    caps = {c.name.value: c.status.value for c in rep.capabilities}
    print("capabilities", rep.backend, caps, flush=True)
    assert rep.os_family == "windows" and not rep.is_fixture
    assert caps["structural_read"] == "supported" and caps["semantic_action"] == "supported"


def test_live_uia_observe_reads_fixture(live):
    _, ad, eff, target = live
    obs = ad.observe("observe")
    print("observe", obs.backend, obs.app_identity, obs.pid, [(n.role, n.name, n.value) for n in obs.nodes], flush=True)
    assert obs.os_family == "windows" and obs.pid == target["pid"] and obs.app_identity == APP
    by = {(n.role, n.name): n for n in obs.nodes}
    for f in ("Project", "Hours", "Notes"):
        assert by[("textbox", f)].value == "" and "set_value" in by[("textbox", f)].actions
    pin = by[("password", "Approver PIN")]
    assert pin.sensitivity.value == "protected" and pin.value is None and "set_value" not in pin.actions
    assert "invoke" in by[("button", "Submit")].actions
    assert obs.records.get("TE-3001") == "Draft"
    assert all(n.bounds is not None for n in obs.nodes if n.role in ("textbox", "button"))
    _save_capture(ad, "01-before-fill")
    assert not eff.exists()


def test_live_uia_pid_is_authoritative(live):
    from sentinel_ae.broker import ExecutionLease
    from sentinel_ae.helpers.client import HelperAdapter, HelperError, new_session_key

    other = HelperAdapter(new_session_key(), ExecutionLease(), {"app_name": APP, "pid": os.getpid()}, scope_app=APP)
    try:
        with pytest.raises(HelperError, match="target window not found"):
            other.observe("wrong-pid")  # same title, different process: refused, no title fallback
    finally:
        other.close()


def test_live_uia_workflow_exact_approval_single_submit(live):
    from sentinel_ae.planner import parse_request
    from sentinel_ae.state_machine import TaskState as S

    r, ad, eff, target = live
    assert r.start(parse_request("Project=Apollo; Hours=8; submit")) == S.AWAITING_CONFIRMATION, (
        r.message, [(s.step_id, s.status) for s in r.steps], [e for e in r.events if e[1]])
    assert not eff.exists()
    ch = r.challenge
    print("challenge", ch.action_summary, "|", ch.target_summary, "|", ch.record_summary, flush=True)
    assert ch.record_summary == "TE-3001: Draft"
    back = _fresh_values(target)
    print("readback-after-fill", back, flush=True)
    assert (back["Project"], back["Hours"], back["Notes"], back["status"]) == ("Apollo", "8", "", "Record TE-3001 status: Draft")
    assert back["_pin_protected"]
    _save_capture(ad, "02-after-fill")
    assert r.decide(True) == S.COMPLETED, (r.message, [e for e in r.events if e[1]])
    data = json.loads(eff.read_text())
    assert data == [{"record": "TE-3001", "payload": {"Project": "Apollo", "Hours": "8", "Notes": ""}}]
    back = _fresh_values(target)
    print("readback-after-submit", back, flush=True)
    assert back["status"] == "Record TE-3001 status: Submitted"
    assert r.decide(True) == S.COMPLETED  # a repeated approval is a no-op
    time.sleep(0.5)
    assert len(json.loads(eff.read_text())) == 1
    _save_capture(ad, "03-after-submit")


def test_live_uia_stop_revokes_helper_lease_and_pre_stop_ticket(live):
    from sentinel_ae.contracts import ActionKind, ActionStep, Surface, Target
    from sentinel_ae.helpers.client import HelperError
    from sentinel_ae.planner import parse_request
    from sentinel_ae.state_machine import TaskState as S

    r, ad, eff, target = live
    assert r.start(parse_request("Project=Apollo; submit")) == S.AWAITING_CONFIRMATION, r.message
    b = r.broker
    obs = ad.observe(r.task_id)
    submit = next(n for n in obs.nodes if n.role == "button" and n.name == "Submit")
    step = ActionStep(step_id="pre-stop", kind=ActionKind.INVOKE, explanation="pre-stop ticket", expected_effect="none",
                      target=Target(surface=Surface.NATIVE, app_identity=APP, role="button", name_exact="Submit"))
    ticket = b._issue(r.task_id, step, submit, b.lease.token, False, b.clock.monotonic_ns(), "e" * 64)
    ad._sync_lease()  # the helper holds the same lease as the broker before stop
    assert ad._pushed_lease == (b.lease.token, b.lease.epoch) and ticket.lease_epoch == b.lease.epoch

    r.stop("test stop")
    assert b.stop.stopped and b.lease.token is None, "lease not revoked"
    assert ad._pushed_lease[0] is None, "adapter not cancelled"
    with pytest.raises(HelperError, match="lease revoked"):
        ad.proc.request("dispatch", ticket=ticket.model_dump(), step={"kind": "invoke", "params": {}},
                        node_id=submit.node_id, scene_revision=ad._last_scene_revision)
    print("pre-stop ticket rejected by helper after stop", flush=True)

    assert r.decide(True) == S.PAUSED  # late approval after stop
    time.sleep(0.5)
    assert not eff.exists()
    back = _fresh_values(target)
    print("readback-after-stop", back, flush=True)
    assert back["status"] == "Record TE-3001 status: Draft"
