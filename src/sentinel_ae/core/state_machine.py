"""Task state machine from the PRD."""

from __future__ import annotations

from enum import Enum


class TaskState(str, Enum):
    IDLE = "idle"
    OBSERVING = "observing"
    PLANNING = "planning"
    VALIDATING = "validating"
    AWAITING_CONFIRMATION = "awaiting_confirmation"
    REVALIDATING = "revalidating"
    EXECUTING = "executing"
    VERIFYING = "verifying"
    RECOVERING = "recovering"
    STOPPING = "stopping"
    PAUSED = "paused"
    COMPLETED = "completed"


S = TaskState

_ALLOWED: dict[TaskState, set[TaskState]] = {
    S.IDLE: {S.OBSERVING},
    S.OBSERVING: {S.PLANNING},
    S.PLANNING: {S.VALIDATING},
    S.VALIDATING: {S.AWAITING_CONFIRMATION, S.EXECUTING, S.PAUSED},
    S.AWAITING_CONFIRMATION: {S.REVALIDATING},
    S.REVALIDATING: {S.EXECUTING, S.PAUSED},
    S.EXECUTING: {S.VERIFYING},
    S.VERIFYING: {S.OBSERVING, S.COMPLETED, S.RECOVERING, S.PAUSED},
    S.RECOVERING: {S.OBSERVING, S.PAUSED},
    S.STOPPING: {S.PAUSED},
    # Resume always goes back through fresh observation.
    S.PAUSED: {S.OBSERVING},
    S.COMPLETED: set(),
}

ACTIVE = {s for s in TaskState if s not in (S.IDLE, S.PAUSED, S.COMPLETED, S.STOPPING)}


class InvalidTransition(Exception):
    pass


class TaskStateMachine:
    def __init__(self) -> None:
        self.state = S.IDLE
        self.history: list[TaskState] = [S.IDLE]

    def to(self, new: TaskState) -> None:
        if new not in self.allowed():
            raise InvalidTransition(f"{self.state.value} -> {new.value}")
        self.state = new
        self.history.append(new)

    def allowed(self) -> set[TaskState]:
        allowed = set(_ALLOWED[self.state])
        if self.state in ACTIVE:
            allowed.add(S.STOPPING)
            # Permission loss or an unexpected surface pauses from any active state.
            allowed.add(S.PAUSED)
        return allowed

    def stop(self) -> None:
        if self.state in ACTIVE:
            self.to(S.STOPPING)
        if self.state == S.STOPPING:
            self.to(S.PAUSED)
