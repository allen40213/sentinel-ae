"""Task state machine (PRD 'Orchestration and action policy')."""

from __future__ import annotations

from enum import Enum


class TaskState(str, Enum):
    IDLE = "IDLE"
    OBSERVING = "OBSERVING"
    PLANNING = "PLANNING"
    VALIDATING = "VALIDATING"
    AWAITING_CONFIRMATION = "AWAITING_CONFIRMATION"
    REVALIDATING = "REVALIDATING"
    EXECUTING = "EXECUTING"
    VERIFYING = "VERIFYING"
    RECOVERING = "RECOVERING"
    COMPLETED = "COMPLETED"
    STOPPING = "STOPPING"
    PAUSED = "PAUSED"


S = TaskState
ACTIVE = {
    S.OBSERVING, S.PLANNING, S.VALIDATING, S.AWAITING_CONFIRMATION, S.REVALIDATING,
    S.EXECUTING, S.VERIFYING, S.RECOVERING,
}

_ALLOWED: dict[TaskState, set[TaskState]] = {
    S.IDLE: {S.OBSERVING},
    S.OBSERVING: {S.PLANNING, S.VALIDATING},
    S.PLANNING: {S.VALIDATING},
    S.VALIDATING: {S.AWAITING_CONFIRMATION, S.EXECUTING, S.PAUSED, S.COMPLETED},
    S.AWAITING_CONFIRMATION: {S.REVALIDATING, S.PAUSED},
    S.REVALIDATING: {S.EXECUTING, S.AWAITING_CONFIRMATION, S.PAUSED},
    S.EXECUTING: {S.VERIFYING, S.PAUSED},
    S.VERIFYING: {S.OBSERVING, S.COMPLETED, S.RECOVERING, S.PAUSED},
    S.RECOVERING: {S.OBSERVING, S.PAUSED},
    S.STOPPING: {S.PAUSED},
    S.PAUSED: {S.OBSERVING, S.IDLE},  # resume always re-observes
    S.COMPLETED: {S.IDLE},
}


class IllegalTransition(Exception):
    pass


class TaskStateMachine:
    def __init__(self) -> None:
        self.state = S.IDLE
        self.history: list[tuple[TaskState, TaskState, str]] = []
        self.pause_reason = ""

    def can(self, new: TaskState) -> bool:
        if new == S.STOPPING:
            return self.state in ACTIVE
        if new == S.PAUSED and self.state in ACTIVE:
            return True  # permission loss / unexpected surface from any active state
        return new in _ALLOWED[self.state]

    def to(self, new: TaskState, reason: str = "") -> None:
        if not self.can(new):
            raise IllegalTransition(f"{self.state.value} -> {new.value}")
        self.history.append((self.state, new, reason))
        self.state = new
        if new == S.PAUSED:
            self.pause_reason = reason

    def stop(self, reason: str = "user stop") -> None:
        if self.state in ACTIVE:
            self.to(S.STOPPING, reason)
        if self.state == S.STOPPING:
            self.to(S.PAUSED, reason)
