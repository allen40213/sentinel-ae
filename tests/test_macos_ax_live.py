"""Live macOS AX validation of the Swift helper against the Qt native fixture app.

Requires a logged-in Aqua session, the built helper
(swift build -c release --package-path native/macos) and Accessibility granted through
System Settings > Privacy & Security to the app that launches pytest. Run with:
    SENTINEL_LIVE_MACOS=1 .venv/bin/python -m pytest -q -s -m macos_ax
SENTINEL_LIVE_EVIDENCE_DIR=<dir> also saves full-screen screenshots (screencapture) per stage.
"""

import base64
import json
import os
import subprocess
import sys
import time
from pathlib import Path

import pytest

pytestmark = [pytest.mark.macos_ax,
              pytest.mark.skipif(os.environ.get("SENTINEL_LIVE_MACOS") != "1" or sys.platform != "darwin",
                                 reason="set SENTINEL_LIVE_MACOS=1 in a macOS Aqua session with Accessibility consent")]

FIELDS = ("Project", "Hours", "Notes")


def _evidence(name: str) -> None:
    d = os.environ.get("SENTINEL_LIVE_EVIDENCE_DIR")
    if d:
        Path(d).mkdir(parents=True, exist_ok=True)
        subprocess.run(["screencapture", "-x", str(Path(d) / f"{name}.png")], check=False, timeout=10)


def _fresh(pid: int):
    """Independent read-back: a second helper process with its own key and lease, never used to write."""
    from sentinel_ae.broker import ExecutionLease
    from sentinel_ae.helpers.client import HelperAdapter, new_session_key

    ad = HelperAdapter(new_session_key(), ExecutionLease(), {"pid": pid}, scope_app="")
    try:
        return ad.observe("readback")
    finally:
        ad.close()


def _values(obs) -> dict:
    return {n.name: n.value for n in obs.nodes if n.role == "textbox" and n.name in FIELDS}


def _effects(eff: Path) -> list:
    return json.loads(eff.read_text()) if eff.exists() else []


@pytest.fixture
def live(tmp_path):
    from sentinel_ae.broker import ActionBroker
    from sentinel_ae.coordinator import TaskRunner
    from sentinel_ae.helpers.client import HelperAdapter
    from sentinel_ae.journal import ActionJournal

    eff = tmp_path / "effects.json"
    env = {k: v for k, v in os.environ.items() if k != "QT_QPA_PLATFORM"}  # offscreen windows are not in the AX tree
    app = subprocess.Popen([sys.executable, "-m", "sentinel_ae.fixtures_native.qt_timesheet", "--effects", str(eff)], env=env)
    b = ActionBroker(ActionJournal())
    ad = HelperAdapter(b.key, b.lease, {"pid": app.pid}, scope_app="")  # scope binds to the pid's app identity
    deadline = time.time() + 20
    while time.time() < deadline:
        try:
            if any(n.name == "Submit" for n in ad.observe("probe").nodes):
                break
        except Exception:
            pass
        time.sleep(0.3)
    r = TaskRunner(b, ad)
    def on_event(kind, payload):
        brief = {k: v for k, v in payload.items() if k in ("result", "receipt")}
        if brief:
            print("event", kind, brief, flush=True)
    r.on_event = on_event
    yield r, ad, eff, app.pid
    ad.close()
    app.terminate()
    app.wait(5)


def test_live_macos_capabilities_and_observation(live):
    from sentinel_ae.scene import findings

    _, ad, _, pid = live
    caps = {c.name.value: c.status.value for c in ad.capabilities().capabilities}
    print("capabilities", caps)
    assert caps["structural_read"] == "supported" and caps["semantic_action"] == "supported"
    obs = ad.observe("t-observe")
    print("app", obs.app_identity, "backend", obs.backend, "pid", obs.pid, "records", obs.records)
    for n in obs.nodes:
        if n.container_name == "Friday time entry" or n.role == "label":
            print("node", n.node_id, n.role, repr(n.name), repr(n.value), n.actions, n.sensitivity.value, n.source_ref)
    assert obs.backend == "macos-ax" and obs.os_family == "macos" and obs.pid == pid
    by = {(n.role, n.name): n for n in obs.nodes}
    for f in FIELDS:
        n = by[("textbox", f)]
        assert "set_value" in n.actions and n.value == "" and n.container_name == "Friday time entry"
    assert "invoke" in by[("button", "Submit")].actions and "invoke" in by[("button", "Next")].actions
    pin = by[("password", "Approver PIN")]
    assert pin.sensitivity.value == "protected" and pin.value is None and "set_value" not in pin.actions
    assert ("textbox", "Approver PIN") not in by
    assert obs.records == {"TE-3001": "Draft"}
    unlabeled = [n for n in obs.nodes if n.role == "button" and n.container_name == "Friday time entry" and not n.name]
    assert len(unlabeled) == 1 and ("button", "Friday time entry") not in by
    assert any(f.criterion == "4.1.2" and f.evidence == [unlabeled[0].node_id] for f in findings(obs))


def test_live_macos_workflow_exact_approval_single_submit(live):
    from sentinel_ae.planner import parse_request
    from sentinel_ae.state_machine import TaskState as S

    r, ad, eff, pid = live
    before = _fresh(pid)
    print("read-back before fill", _values(before), before.records)
    assert _values(before) == {"Project": "", "Hours": "", "Notes": ""} and before.records == {"TE-3001": "Draft"}
    _evidence("01-before-fill")

    assert r.start(parse_request("Project=Apollo; Hours=8; submit")) == S.AWAITING_CONFIRMATION, (
        r.message, [(s.step_id, s.status, s.note) for s in r.steps])
    ch = r.challenge
    print("challenge", ch.model_dump(include={"action_summary", "target_summary", "record_summary", "reviewed_values",
                                              "consequence"}))
    assert ch.record_summary == "TE-3001: Draft" and ch.reviewed_values.get("Project") == "Apollo"
    assert ch.reviewed_values.get("Hours") == "8"
    assert _effects(eff) == []
    filled = _fresh(pid)
    print("read-back after fill", _values(filled), filled.records)
    assert _values(filled) == {"Project": "Apollo", "Hours": "8", "Notes": ""} and filled.records == {"TE-3001": "Draft"}
    _evidence("02-after-fill")

    assert r.decide(True) == S.COMPLETED, r.message
    assert _effects(eff) == [{"record": "TE-3001", "payload": {"Project": "Apollo", "Hours": "8", "Notes": ""}}]
    after = _fresh(pid)
    print("read-back after submit", _values(after), after.records, "effects", _effects(eff))
    assert after.records == {"TE-3001": "Submitted"}
    _evidence("03-after-submit")

    assert r.decide(True) == S.COMPLETED  # a repeated approval is a no-op
    time.sleep(0.5)
    assert len(_effects(eff)) == 1


def test_live_macos_stop_revokes_helper_lease_and_pre_stop_ticket(live):
    from sentinel_ae.broker import DispatchRejected, effect_key
    from sentinel_ae.planner import parse_request
    from sentinel_ae.state_machine import TaskState as S

    r, ad, eff, pid = live
    b = r.broker
    assert r.start(parse_request("Project=Apollo; submit")) == S.AWAITING_CONFIRMATION, r.message
    step = next(s for s in r.plan.steps if s.kind.value == "invoke")
    node, why = b.resolve(step, r.obs)
    assert node is not None and node.name == "Submit", why
    ad._sync_lease()  # the helper holds the current lease, as it does right before a dispatch
    now = r.clock.monotonic_ns()
    pre_stop = b._issue(r.task_id, step, node, r.lease_token, False, now, effect_key(r.task_id, step, node))
    epoch_before = b.lease.epoch

    r.stop("live stop test")
    assert b.stop.stopped and b.lease.token is None and b.lease.epoch > epoch_before
    assert ad._pushed_lease[0] is None  # adapter cancelled: revoke sent to the helper
    with pytest.raises(DispatchRejected, match="lease revoked or not current in helper") as exc:
        ad.dispatch(pre_stop, step, node)
    print("pre-stop ticket after stop:", exc.value)
    assert r.decide(True) == S.PAUSED  # late approval after stop
    time.sleep(0.5)
    assert _effects(eff) == []
    assert _fresh(pid).records == {"TE-3001": "Draft"}


def test_live_macos_capture_and_vision_ocr(live):
    _, ad, _, _ = live
    shot = ad.capture_png()
    assert shot["width"] > 0 and shot["height"] > 0
    d = os.environ.get("SENTINEL_LIVE_EVIDENCE_DIR")
    if d:
        Path(d, "04-helper-window-capture.png").write_bytes(base64.b64decode(shot["png_b64"]))
    lines = ad._ensure().request("ocr", png_b64=shot["png_b64"], timeout_s=10)["lines"]
    text = " ".join(line["text"] for line in lines)
    print("capture", shot["width"], shot["height"], "scale", shot["scale"], "ocr:", text)
    assert "Submit" in text and "TE-3001" in text
