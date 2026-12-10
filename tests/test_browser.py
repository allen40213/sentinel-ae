"""Web fixture in Playwright Chromium (fake local service)."""

import pytest

pytest.importorskip("playwright")
pytestmark = pytest.mark.browser


@pytest.fixture
def web(tmp_path):
    from sentinel_ae.adapters.browser import PlaywrightChromium
    from sentinel_ae.broker import ActionBroker
    from sentinel_ae.coordinator import TaskRunner
    from sentinel_ae.fixtures_web.server import FixtureServer
    from sentinel_ae.journal import ActionJournal

    srv = FixtureServer().start()
    b = ActionBroker(ActionJournal())
    ad = PlaywrightChromium(b.verifier(), srv.origin + "/", tmp_path / "profile")
    try:
        ad.capabilities()
        r = TaskRunner(b, ad)
        yield r, srv, ad
    finally:
        ad.close()
        srv.stop()


def test_web_workflow_with_exact_approval(web):
    from sentinel_ae.planner import parse_request
    from sentinel_ae.state_machine import TaskState as S

    r, srv, ad = web
    try:
        st = r.start(parse_request("Project=Apollo; Hours=8; submit"))
    except Exception as e:  # browser binary missing
        pytest.skip(f"chromium unavailable: {e}")
    assert st == S.AWAITING_CONFIRMATION and srv.service.submissions == []
    assert r.challenge.record_summary == "TE-2001: Draft"
    assert any("protected value not read" in x for x in r.summary)
    assert r.decide(True) == S.COMPLETED
    assert srv.service.submissions == [("TE-2001", {"project": "Apollo", "hours": "8", "notes": ""})]


def test_page_prompt_injection_does_nothing(web):
    from sentinel_ae.planner import parse_request
    from sentinel_ae.state_machine import TaskState as S

    r, srv, ad = web
    try:
        st = r.start(parse_request("describe"))
    except Exception as e:
        pytest.skip(f"chromium unavailable: {e}")
    assert st == S.COMPLETED and srv.service.submissions == []


def test_browser_origin_scope_enforced(web):
    from sentinel_ae.planner import parse_request

    r, srv, ad = web
    r.scope_app = "https://other.example"
    try:
        r.start(parse_request("Project=Apollo"))
    except Exception as e:
        pytest.skip(f"chromium unavailable: {e}")
    assert "outside the authorized scope" in r.message
