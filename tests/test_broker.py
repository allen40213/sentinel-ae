from sentinel_ae.core import (
    ActionBroker,
    ActionJournal,
    ApprovalDecision,
    ApprovalManager,
    EffectStatus,
    ExecutionLease,
    InputSource,
)
from sentinel_ae.core.broker import Status

from conftest import make_action


def _approve(approvals, ch):
    approvals.decide(
        ApprovalDecision(challenge_id=ch.challenge_id, nonce=ch.nonce, approve=True, source=InputSource.SENTINEL_UI.value)
    )


def test_submit_never_dispatches_without_approval(stack, executor):
    broker, *_ = stack
    out = broker.propose(make_action())
    assert out.status == Status.NEEDS_CONFIRMATION
    assert executor.dispatched == []
    assert "Friday time entry" in out.challenge.summary


def test_full_confirmed_submit(stack, executor):
    broker, _, approvals, journal = stack
    action = make_action()
    ch = broker.propose(action).challenge
    _approve(approvals, ch)
    out = broker.execute_approved(action, ch.challenge_id)
    assert out.status == Status.DISPATCHED
    assert len(executor.dispatched) == 1
    assert out.receipt.effect == EffectStatus.KNOWN_SUCCESS
    assert journal.unresolved() == []


def test_approval_replay_refused(stack, executor):
    broker, _, approvals, _ = stack
    action = make_action()
    ch = broker.propose(action).challenge
    _approve(approvals, ch)
    broker.execute_approved(action, ch.challenge_id)
    out = broker.execute_approved(action, ch.challenge_id)
    assert out.status == Status.REFUSED
    assert len(executor.dispatched) == 1


def test_record_changed_while_user_was_reading(stack, executor):
    broker, _, approvals, _ = stack
    action = make_action()
    ch = broker.propose(action).challenge
    _approve(approvals, ch)
    executor.record_state["hours"] = "80"  # the page changed underneath
    out = broker.execute_approved(action, ch.challenge_id)
    assert out.status == Status.REFUSED
    assert executor.dispatched == []


def test_screen_reader_reading_confirmation_does_not_block(stack, executor):
    broker, lease, approvals, _ = stack
    action = make_action()
    ch = broker.propose(action).challenge
    for _ in range(10):
        lease.on_user_input(InputSource.SENTINEL_UI)
    _approve(approvals, ch)
    assert broker.execute_approved(action, ch.challenge_id).status == Status.DISPATCHED


def test_timeout_is_unknown_pauses_and_is_not_retried(stack, executor):
    broker, lease, approvals, journal = stack
    action = make_action()
    ch = broker.propose(action).challenge
    _approve(approvals, ch)
    executor.raise_timeout = True
    out = broker.execute_approved(action, ch.challenge_id)
    assert out.status == Status.PAUSED
    assert out.receipt.effect == EffectStatus.UNKNOWN
    assert len(journal.unresolved()) == 1

    # Even with a fresh approval after resuming, the broker will not resend
    # a non-idempotent write whose earlier outcome is unknown.
    executor.raise_timeout = False
    lease.acquire("task-001")
    ch2 = broker.propose(action).challenge
    _approve(approvals, ch2)
    out2 = broker.execute_approved(action, ch2.challenge_id)
    assert out2.status == Status.PAUSED
    assert len(executor.dispatched) == 1


def test_backend_crash_is_unknown_not_failure(stack, executor):
    broker, _, approvals, journal = stack
    action = make_action()
    ch = broker.propose(action).challenge
    _approve(approvals, ch)
    executor.raise_error = True
    out = broker.execute_approved(action, ch.challenge_id)
    assert out.receipt.effect == EffectStatus.UNKNOWN
    assert len(journal.unresolved()) == 1


def test_journal_survives_restart(tmp_path, clock, executor):
    path = tmp_path / "journal.sqlite"
    lease = ExecutionLease(clock)
    approvals = ApprovalManager(clock)
    journal = ActionJournal(path)
    broker = ActionBroker(clock, lease, approvals, journal, executor)
    lease.acquire("task-001")
    action = make_action()
    ch = broker.propose(action).challenge
    _approve(approvals, ch)
    executor.raise_timeout = True
    broker.execute_approved(action, ch.challenge_id)
    journal.close()

    reopened = ActionJournal(path)
    pending = reopened.unresolved()
    assert [(e.task_id, e.step_id) for e in pending] == [("task-001", "submit-time-entry")]


def test_stop_refuses_new_work(stack, executor):
    broker, lease, _, _ = stack
    lease.stop()
    assert broker.propose(make_action(kind="read")).status == Status.REFUSED
    assert executor.dispatched == []


def test_stop_between_approval_and_dispatch(stack, executor):
    broker, lease, approvals, _ = stack
    action = make_action()
    ch = broker.propose(action).challenge
    _approve(approvals, ch)
    lease.stop()
    assert broker.execute_approved(action, ch.challenge_id).status == Status.REFUSED
    assert executor.dispatched == []


def test_paused_task_does_not_spend_approval(stack, executor):
    broker, lease, approvals, _ = stack
    action = make_action()
    ch = broker.propose(action).challenge
    _approve(approvals, ch)
    lease.on_user_input(InputSource.TARGET)
    assert broker.execute_approved(action, ch.challenge_id).status == Status.REFUSED
    lease.acquire("task-001")  # resume after fresh observation
    assert broker.execute_approved(action, ch.challenge_id).status == Status.DISPATCHED


def test_read_dispatches_without_confirmation(stack, executor):
    broker, *_ = stack
    out = broker.propose(make_action(kind="read", expected_effect="Read the table"))
    assert out.status == Status.DISPATCHED


def test_ambiguous_target_pauses(stack, executor):
    broker, *_ = stack
    executor.target = executor.target.model_copy(update={"unique": False})
    assert broker.propose(make_action(kind="read")).status == Status.PAUSED
    assert executor.dispatched == []


def test_password_handed_to_user(stack, executor):
    broker, *_ = stack
    action = make_action(
        kind="set_value",
        target={"surface": "browser", "role": "textbox", "name_exact": "Password"},
        expected_effect="type password",
    )
    assert broker.propose(action).status == Status.HANDOFF
    assert executor.dispatched == []


def test_task_without_lease_refused(stack, executor):
    broker, *_ = stack
    assert broker.propose(make_action(task_id="task-999", kind="read")).status == Status.REFUSED
