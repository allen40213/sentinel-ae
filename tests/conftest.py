from __future__ import annotations

import pytest

from sentinel_ae.core import (
    Action,
    ActionBroker,
    ActionJournal,
    ApprovalManager,
    EffectStatus,
    ExecutionLease,
    FakeClock,
    ResolvedTarget,
)
from sentinel_ae.core.contracts import canonical_digest


class FakeExecutor:
    """Fixture backend with an independently known record state."""

    name = "fake"

    def __init__(self) -> None:
        self.target = ResolvedTarget(
            observation_id="obs-1", identity="node-42", role="button", name="Submit"
        )
        self.record_state = {"hours": "8", "status": "Draft"}
        self.dispatched: list[str] = []
        self.raise_timeout = False
        self.raise_error = False

    def resolve(self, action):
        return self.target

    def material_state_digest(self, action, target):
        return canonical_digest(self.record_state)

    def dispatch(self, action, target, ticket_id):
        self.dispatched.append(ticket_id)
        if self.raise_timeout:
            raise TimeoutError("no response in 15s")
        if self.raise_error:
            raise RuntimeError("helper crashed")
        return EffectStatus.KNOWN_SUCCESS


def make_action(**overrides) -> Action:
    base = dict(
        task_id="task-001",
        plan_revision=3,
        step_id="submit-time-entry",
        kind="invoke",
        target={
            "surface": "browser",
            "role": "button",
            "name_exact": "Submit",
            "container_name": "Friday time entry",
            "origin": "https://time.example.invalid",
        },
        expected_effect="Submit the reviewed time entry to the employer",
    )
    base.update(overrides)
    return Action.model_validate(base)


@pytest.fixture
def clock():
    return FakeClock()


@pytest.fixture
def executor():
    return FakeExecutor()


@pytest.fixture
def stack(clock, executor):
    lease = ExecutionLease(clock)
    approvals = ApprovalManager(clock)
    journal = ActionJournal()
    broker = ActionBroker(clock, lease, approvals, journal, executor)
    lease.acquire("task-001")
    return broker, lease, approvals, journal
