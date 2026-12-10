import pytest

from sentinel_ae.core import InvalidTransition, TaskState as S, TaskStateMachine


def _walk(sm, *states):
    for s in states:
        sm.to(s)


def test_happy_path_with_confirmation():
    sm = TaskStateMachine()
    _walk(sm, S.OBSERVING, S.PLANNING, S.VALIDATING, S.AWAITING_CONFIRMATION,
          S.REVALIDATING, S.EXECUTING, S.VERIFYING, S.COMPLETED)
    assert sm.state == S.COMPLETED


def test_confirmation_cannot_skip_revalidation():
    sm = TaskStateMachine()
    _walk(sm, S.OBSERVING, S.PLANNING, S.VALIDATING, S.AWAITING_CONFIRMATION)
    with pytest.raises(InvalidTransition):
        sm.to(S.EXECUTING)


def test_execution_must_be_verified():
    sm = TaskStateMachine()
    _walk(sm, S.OBSERVING, S.PLANNING, S.VALIDATING, S.EXECUTING)
    with pytest.raises(InvalidTransition):
        sm.to(S.COMPLETED)


def test_stop_from_any_active_state():
    for target in [S.OBSERVING, S.PLANNING, S.VALIDATING, S.EXECUTING]:
        sm = TaskStateMachine()
        path = [S.OBSERVING, S.PLANNING, S.VALIDATING, S.EXECUTING]
        _walk(sm, *path[: path.index(target) + 1])
        sm.stop()
        assert sm.state == S.PAUSED
        assert S.STOPPING in sm.history


def test_resume_goes_through_fresh_observation():
    sm = TaskStateMachine()
    _walk(sm, S.OBSERVING, S.PLANNING)
    sm.stop()
    with pytest.raises(InvalidTransition):
        sm.to(S.EXECUTING)
    sm.to(S.OBSERVING)


def test_completed_is_terminal():
    sm = TaskStateMachine()
    _walk(sm, S.OBSERVING, S.PLANNING, S.VALIDATING, S.EXECUTING, S.VERIFYING, S.COMPLETED)
    assert sm.allowed() == set()
