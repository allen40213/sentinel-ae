import pytest

from sentinel_ae.core import ApprovalDecision, ApprovalError, ApprovalManager, ChallengeState, InputSource

from conftest import make_action

STATE = "state-digest"


def _issue(clock, executor, **kw):
    mgr = ApprovalManager(clock, **kw)
    action = make_action()
    ch = mgr.issue(action, executor.target, STATE, "Submit Friday time entry, 8 hours, to employer.")
    return mgr, action, ch


def _approve(mgr, ch, source=InputSource.SENTINEL_UI, nonce=None, approve=True):
    return mgr.decide(
        ApprovalDecision(challenge_id=ch.challenge_id, nonce=nonce or ch.nonce, approve=approve, source=source.value)
    )


def test_happy_path_is_single_use(clock, executor):
    mgr, action, ch = _issue(clock, executor)
    _approve(mgr, ch)
    mgr.consume(ch.challenge_id, action, executor.target, STATE)
    with pytest.raises(ApprovalError):
        mgr.consume(ch.challenge_id, action, executor.target, STATE)


def test_no_response_is_not_approval(clock, executor):
    mgr, action, ch = _issue(clock, executor)
    with pytest.raises(ApprovalError):
        mgr.consume(ch.challenge_id, action, executor.target, STATE)


def test_expired_after_60s(clock, executor):
    mgr, action, ch = _issue(clock, executor)
    _approve(mgr, ch)
    clock.advance(60)
    with pytest.raises(ApprovalError):
        mgr.consume(ch.challenge_id, action, executor.target, STATE)
    assert mgr.state(ch.challenge_id) == ChallengeState.EXPIRED


def test_cannot_decide_after_expiry(clock, executor):
    mgr, _, ch = _issue(clock, executor)
    clock.advance(61)
    with pytest.raises(ApprovalError):
        _approve(mgr, ch)


def test_policy_may_shorten_but_not_lengthen_expiry(clock):
    ApprovalManager(clock, expiry_s=10)
    with pytest.raises(ValueError):
        ApprovalManager(clock, expiry_s=600)


@pytest.mark.parametrize("source", [InputSource.TARGET, InputSource.OTHER])
def test_decision_from_outside_sentinel_ui_rejected(clock, executor, source):
    mgr, _, ch = _issue(clock, executor)
    with pytest.raises(ApprovalError):
        _approve(mgr, ch, source=source)


def test_wrong_nonce_rejected(clock, executor):
    mgr, _, ch = _issue(clock, executor)
    with pytest.raises(ApprovalError):
        _approve(mgr, ch, nonce="0" * 32)


def test_changed_record_state_invalidates(clock, executor):
    mgr, action, ch = _issue(clock, executor)
    _approve(mgr, ch)
    with pytest.raises(ApprovalError):
        mgr.consume(ch.challenge_id, action, executor.target, "different-state")
    assert mgr.state(ch.challenge_id) == ChallengeState.INVALIDATED


def test_changed_payload_invalidates(clock, executor):
    mgr, _, ch = _issue(clock, executor)
    _approve(mgr, ch)
    with pytest.raises(ApprovalError):
        mgr.consume(ch.challenge_id, make_action(parameters={"hours": "40"}), executor.target, STATE)


def test_changed_target_invalidates(clock, executor):
    mgr, action, ch = _issue(clock, executor)
    _approve(mgr, ch)
    other = executor.target.model_copy(update={"identity": "node-99"})
    with pytest.raises(ApprovalError):
        mgr.consume(ch.challenge_id, action, other, STATE)


def test_declined_cannot_be_consumed(clock, executor):
    mgr, action, ch = _issue(clock, executor)
    _approve(mgr, ch, approve=False)
    with pytest.raises(ApprovalError):
        mgr.consume(ch.challenge_id, action, executor.target, STATE)


def test_new_challenge_supersedes_old(clock, executor):
    mgr, action, ch1 = _issue(clock, executor)
    _approve(mgr, ch1)
    mgr.issue(action, executor.target, STATE, "again")
    assert mgr.state(ch1.challenge_id) == ChallengeState.INVALIDATED


def test_empty_summary_refused(clock, executor):
    with pytest.raises(ValueError):
        ApprovalManager(clock).issue(make_action(), executor.target, STATE, "  ")
