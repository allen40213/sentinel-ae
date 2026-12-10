"""Platform-independent safety core: contracts, policy, approval, lease, stop,
state machine, and journal. Nothing in this package calls a model."""

from .approval import ApprovalError, ApprovalManager
from .broker import ActionBroker, BrokerOutcome, Executor
from .clock import Clock, FakeClock, SystemClock
from .contracts import (
    Action,
    ActionKind,
    ActionReceipt,
    ApprovalChallenge,
    ApprovalDecision,
    ChallengeState,
    EffectStatus,
    ResolvedTarget,
    Target,
)
from .journal import ActionJournal, JournalEntry
from .lease import ExecutionLease, InputSource, LeaseError
from .policy import PolicyDecision, RiskClass, classify
from .state_machine import InvalidTransition, TaskState, TaskStateMachine

__all__ = [
    "Action",
    "ActionBroker",
    "ActionJournal",
    "ActionKind",
    "ActionReceipt",
    "ApprovalChallenge",
    "ApprovalDecision",
    "ApprovalError",
    "ApprovalManager",
    "BrokerOutcome",
    "ChallengeState",
    "Clock",
    "EffectStatus",
    "ExecutionLease",
    "Executor",
    "FakeClock",
    "InputSource",
    "InvalidTransition",
    "JournalEntry",
    "LeaseError",
    "PolicyDecision",
    "ResolvedTarget",
    "RiskClass",
    "SystemClock",
    "Target",
    "TaskState",
    "TaskStateMachine",
    "classify",
]
