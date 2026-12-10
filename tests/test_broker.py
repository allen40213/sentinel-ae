import pytest

from sentinel_ae.broker import Executor, LeaseError
from sentinel_ae.contracts import ActionKind, ActionStep, CapabilityStatus, EffectStatus, Surface, Target

from helpers import approve, plan_for

APP = "fixture.native.timesheet"


@pytest.fixture
def lease(broker):
    return broker.lease.acquire("task:t")


def submit_step(plan):
    return next(s for s in plan.steps if s.step_id == "submit-record")


def auth(broker, plan, step, obs, lease, approval_id=None):
    return broker.authorize(plan, step, obs, scope_app=APP, lease_token=lease, approval_id=approval_id,
                            idempotent=step.kind == ActionKind.SET_VALUE)


def test_draft_edit_allowed_without_approval(broker, fixture, lease):
    obs, plan = plan_for(fixture, "Project=Apollo")
    a = auth(broker, plan, plan.steps[0], obs, lease)
    assert a.decision == "allow" and a.ticket is not None


def test_submit_requires_exact_approval_then_single_use(broker, fixture, lease, service):
    obs, plan = plan_for(fixture, "submit")
    st = submit_step(plan)
    a = auth(broker, plan, st, obs, lease)
    assert a.decision == "need_approval"
    ch = a.challenge
    assert ch.target_summary == "button 'Submit' in 'Friday time entry'" and ch.record_summary == "TE-1001: Draft"
    assert approve(broker, ch)
    a2 = auth(broker, plan, st, fixture.observe("task-1"), lease, ch.challenge_id)
    assert a2.decision == "allow"
    r = Executor(broker).execute(a2, st, fixture)
    assert r.effect == EffectStatus.KNOWN_OK and len(service.submissions) == 1
    # the same approval cannot be reused
    a3 = auth(broker, plan, st, fixture.observe("task-1"), lease, ch.challenge_id)
    assert a3.decision == "block" and len(service.submissions) == 1


def test_state_change_after_approval_invalidates_it(broker, fixture, lease):
    obs, plan = plan_for(fixture, "submit")
    st = submit_step(plan)
    ch = auth(broker, plan, st, obs, lease).challenge
    approve(broker, ch)
    fixture.mutate_record_value("hours", "80")  # application state changes after the user reviewed it
    a = auth(broker, plan, st, fixture.observe("task-1"), lease, ch.challenge_id)
    assert a.decision == "need_approval" and a.challenge.challenge_id != ch.challenge_id
    assert "Changed since approval" in a.reason


def test_focus_moving_to_sentinel_confirmation_keeps_approval(broker, fixture, lease, service):
    """ADR 0005: a screen-reader user reading Sentinel's confirmation moves focus
    away from the target. That alone must not void the approval."""
    obs, plan = plan_for(fixture, "submit")
    st = submit_step(plan)
    ch = auth(broker, plan, st, obs, lease).challenge
    approve(broker, ch)
    fixture.focus = None  # target app lost keyboard focus to Sentinel's window
    a = auth(broker, plan, st, fixture.observe("task-1"), lease, ch.challenge_id)
    assert a.decision == "allow", a.reason
    assert Executor(broker).execute(a, st, fixture).effect == EffectStatus.KNOWN_OK
    assert len(service.submissions) == 1


def test_focus_excluded_but_values_still_bind(broker, fixture, lease):
    obs, plan = plan_for(fixture, "submit")
    st = submit_step(plan)
    ch = auth(broker, plan, st, obs, lease).challenge
    approve(broker, ch)
    fixture.focus = None
    fixture.mutate_record_value("hours", "80")
    a = auth(broker, plan, st, fixture.observe("task-1"), lease, ch.challenge_id)
    assert a.decision == "need_approval" and "Changed since approval" in a.reason


def test_payload_change_after_approval_invalidates_it(broker, fixture, lease):
    fixture.mutate_record_value("project", "Apollo")
    obs, plan = plan_for(fixture, "Project=Apollo; submit")
    st = submit_step(plan)
    ch = auth(broker, plan, st, obs, lease).challenge
    approve(broker, ch)
    plan.reviewed_draft["Project"] = "Zeus"  # a different payload than the one reviewed
    a = auth(broker, plan, st, fixture.observe("task-1"), lease, ch.challenge_id)
    assert a.decision in ("need_approval", "block") and a.ticket is None
    fixture.mutate_record_value("project", "Zeus")  # even if the screen now matches the new payload
    a = auth(broker, plan, st, fixture.observe("task-1"), lease, ch.challenge_id)
    assert a.decision == "need_approval" and a.challenge.challenge_id != ch.challenge_id


def test_expired_approval_requires_review_again(broker, fixture, lease, clock):
    obs, plan = plan_for(fixture, "submit")
    st = submit_step(plan)
    ch = auth(broker, plan, st, obs, lease).challenge
    approve(broker, ch)
    clock.advance_ms(61_000)
    a = auth(broker, plan, st, fixture.observe("task-1"), lease, ch.challenge_id)
    assert a.decision == "need_approval" and "expired" in a.reason.lower()


def test_decision_with_wrong_nonce_or_after_expiry_is_rejected(broker, fixture, lease, clock):
    from sentinel_ae.contracts import ApprovalDecision
    obs, plan = plan_for(fixture, "submit")
    ch = auth(broker, plan, submit_step(plan), obs, lease).challenge
    assert not broker.decide(ApprovalDecision(challenge_id=ch.challenge_id, nonce="0" * 32, approved=True))
    clock.advance_ms(61_000)
    assert not approve(broker, ch)


def test_stale_observation_blocked(broker, fixture, lease, clock):
    obs, plan = plan_for(fixture, "Project=Apollo")
    clock.advance_ms(2_500)
    a = auth(broker, plan, plan.steps[0], obs, lease)
    assert a.decision == "block" and "stale" in a.reason


def test_ambiguous_target_blocked(broker, fixture, lease):
    obs, plan = plan_for(fixture, "submit")
    fixture.duplicate_submit_button = True
    a = auth(broker, plan, submit_step(plan), fixture.observe("task-1"), lease)
    assert a.decision == "block" and "2" in a.reason


def test_out_of_scope_app_blocked(broker, fixture, lease):
    obs, plan = plan_for(fixture, "Project=Apollo")
    a = broker.authorize(plan, plan.steps[0], obs, scope_app="some.other.app", lease_token=lease)
    assert a.decision == "block" and "scope" in a.reason


def test_input_permission_denied_blocks(broker, fixture, lease):
    fixture.input_permission = CapabilityStatus.DENIED
    obs, plan = plan_for(fixture, "Project=Apollo")
    assert auth(broker, plan, plan.steps[0], obs, lease).decision == "block"


def test_credential_field_hands_off(broker, fixture, lease):
    obs = fixture.observe("task-1")
    from sentinel_ae.planner import TemplatePlanner, parse_request
    plan = TemplatePlanner().plan(parse_request("describe"), obs, 0, Surface.NATIVE)
    st = ActionStep(step_id="pin", kind=ActionKind.SET_VALUE, params={"value": "1234"}, expected_effect="type pin",
                    target=Target(surface=Surface.NATIVE, app_identity=APP, role="password", name_exact="Approver PIN"))
    plan.steps.append(st)
    a = auth(broker, plan, st, obs, lease)
    assert a.decision == "handoff"


def test_disallowed_params_and_keys_blocked(broker, fixture, lease):
    obs, plan = plan_for(fixture, "Project=Apollo")
    s = plan.steps[0].model_copy(update={"params": {"value": "x", "script": "y"}})
    plan.steps[0] = s
    assert auth(broker, plan, s, obs, lease).decision == "block"
    k = s.model_copy(update={"kind": ActionKind.KEY, "params": {"key": "Ctrl+Alt+Delete"}})
    plan.steps.append(k)
    assert "allowlisted" in auth(broker, plan, k, obs, lease).reason


def test_native_key_needs_target_focus(broker, fixture, lease):
    """ADR 0005: native keys go to whatever has OS focus, which may be Sentinel's
    own confirmation window. Keys are sent only when the target is focused."""
    obs, plan = plan_for(fixture, "Project=Apollo")
    k = plan.steps[0].model_copy(update={"step_id": "tab", "kind": ActionKind.KEY, "params": {"key": "Tab"}})
    plan.steps.append(k)
    fixture.focus = None
    a = auth(broker, plan, k, fixture.observe("task-1"), lease)
    assert a.decision == "block" and "focus" in a.reason.lower()
    fixture.focus = a.node.node_id  # a FOCUS step moved focus back to the target
    assert auth(broker, plan, k, fixture.observe("task-1"), lease).decision == "allow"


def test_coordinate_action_needs_fresh_frame(broker, fixture, lease, clock):
    obs, plan = plan_for(fixture, "Project=Apollo")
    s = plan.steps[0].model_copy(update={"kind": ActionKind.COORDINATE_CLICK, "params": {}, "step_id": "click"})
    plan.steps.append(s)
    clock.advance_ms(300)
    a = auth(broker, plan, s, obs, lease)
    assert a.decision == "block" and "250 ms" in a.reason


def test_single_writer_lease(broker):
    broker.lease.acquire("task:a")
    with pytest.raises(LeaseError):
        broker.lease.acquire("browser:b")


def test_ticket_single_use_and_tamper(broker, fixture, lease):
    obs, plan = plan_for(fixture, "Project=Apollo")
    a = auth(broker, plan, plan.steps[0], obs, lease)
    ver = broker.verifier()
    forged = a.ticket.model_copy(update={"step_id": "submit-record"})
    with pytest.raises(PermissionError, match="MAC"):
        ver.verify_and_consume(forged)
    ver.verify_and_consume(a.ticket)
    with pytest.raises(PermissionError, match="already used"):
        ver.verify_and_consume(a.ticket)


def test_ticket_expires(broker, fixture, lease, clock):
    obs, plan = plan_for(fixture, "Project=Apollo")
    a = auth(broker, plan, plan.steps[0], obs, lease)
    clock.advance_ms(2_100)
    r = Executor(broker).execute(a, plan.steps[0], fixture)
    assert r.result == "rejected" and "expired" in r.detail and fixture.widgets["project"].value == ""


def test_stop_revokes_issued_tickets_and_blocks_new_authorization(broker, fixture, lease, service):
    obs, plan = plan_for(fixture, "Project=Apollo")
    a = auth(broker, plan, plan.steps[0], obs, lease)
    broker.stop.adapters.append(fixture)
    blocked_ns = broker.stop.stop("test")
    assert blocked_ns >= 0 and broker.lease.token is None
    r = Executor(broker).execute(a, plan.steps[0], fixture)
    assert r.result == "rejected" and fixture.widgets["project"].value == ""
    assert broker.authorize(plan, plan.steps[0], fixture.observe("task-1"), scope_app=APP, lease_token=lease).decision == "block"
    assert fixture.cancelled


def test_stop_does_not_wait_for_dispatch_mutex(broker):
    import threading
    import time
    broker._dispatch_mutex.acquire()  # simulate an in-flight dispatch
    try:
        t0 = time.perf_counter()
        th = threading.Thread(target=broker.stop.stop, args=("test",))
        th.start()
        th.join(timeout=1)
        assert not th.is_alive() and time.perf_counter() - t0 < 0.5
    finally:
        broker._dispatch_mutex.release()


def test_plan_step_not_in_plan_blocked(broker, fixture, lease):
    obs, plan = plan_for(fixture, "Project=Apollo")
    rogue = plan.steps[0].model_copy(update={"step_id": "rogue"})
    assert auth(broker, plan, rogue, obs, lease).decision == "block"
