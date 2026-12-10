"""Live Linux AT-SPI2 + X11 validation against the Qt native fixture app.

Requires a display and an AT-SPI bus. Run with:
    SENTINEL_LIVE_ATSPI=1 scripts/linux-atspi-session.sh .venv/bin/python -m pytest -m atspi
"""

import json
import os
import subprocess
import sys
import time

import pytest

pytestmark = [pytest.mark.atspi,
              pytest.mark.skipif(os.environ.get("SENTINEL_LIVE_ATSPI") != "1" or sys.platform != "linux",
                                 reason="set SENTINEL_LIVE_ATSPI=1 inside an AT-SPI session on Linux")]

APP = "Sentinel Native Fixture"


def _brief(payload: dict) -> str:
    out = []
    for k, v in payload.items():
        if k in ("receipt", "result"):
            out.append(f"{k}={v.model_dump(exclude={'start_ns', 'end_ns'}) if hasattr(v, 'model_dump') else v}")
    return "; ".join(out)


@pytest.fixture
def live(tmp_path):
    from sentinel_ae.broker import ActionBroker
    from sentinel_ae.coordinator import TaskRunner
    from sentinel_ae.helpers.client import HelperAdapter
    from sentinel_ae.journal import ActionJournal

    eff = tmp_path / "effects.json"
    env = {k: v for k, v in os.environ.items() if k != "QT_QPA_PLATFORM"}  # offscreen apps are not on the a11y bus
    app = subprocess.Popen([sys.executable, "-m", "sentinel_ae.fixtures_native.qt_timesheet", "--effects", str(eff)], env=env)
    b = ActionBroker(ActionJournal())
    ad = HelperAdapter(b.key, b.lease, {"app_name": APP, "pid": app.pid}, scope_app=APP)
    deadline = time.time() + 15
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
            print(kind, r.events[-1][1], flush=True)  # shown in full by pytest on failure
        if kind == "verification" and r.obs is not None:
            print("nodes", [(n.node_id, n.role, n.name, n.value, n.source_ref) for n in r.obs.nodes], flush=True)
    r.on_event = on_event
    yield r, ad, eff
    ad.close()
    app.terminate()
    app.wait(5)


def test_live_atspi_capabilities(live):
    _, ad, _ = live
    caps = {c.name.value: c.status.value for c in ad.capabilities().capabilities}
    assert caps["structural_read"] == "supported" and caps["semantic_action"] == "supported"


def test_live_atspi_workflow_exact_approval_single_submit(live):
    from sentinel_ae.planner import parse_request
    from sentinel_ae.state_machine import TaskState as S

    r, ad, eff = live
    assert r.start(parse_request("Project=Apollo; Hours=8; submit")) == S.AWAITING_CONFIRMATION, (
        r.message, [(s.step_id, s.status) for s in r.steps], [e for e in r.events if e[1]])
    assert not eff.exists()
    assert r.challenge.record_summary == "TE-3001: Draft"
    assert r.decide(True) == S.COMPLETED
    data = json.loads(eff.read_text())
    assert data == [{"record": "TE-3001", "payload": {"Project": "Apollo", "Hours": "8", "Notes": ""}}]


def test_live_stop_revokes_helper_lease(live):
    from sentinel_ae.planner import parse_request

    r, ad, eff = live
    r.start(parse_request("Project=Apollo; submit"))
    r.stop("test stop")
    assert r.decide(True).value == "PAUSED"
    assert not eff.exists()
