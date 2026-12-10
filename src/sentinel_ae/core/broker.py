"""The policy and action broker: the only component that may authorize input.

Implements the PRD dispatch algorithm up to and including the receipt.
A receipt reports transport-level effect only; task completion is decided by
the verifier against fresh observations, never by the receipt.
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import Enum
from typing import Protocol

from .approval import ApprovalError, ApprovalManager
from .clock import Clock
from .contracts import (
    Action,
    ActionReceipt,
    ApprovalChallenge,
    EffectStatus,
    ResolvedTarget,
    approval_digest,
)
from .journal import ActionJournal
from .lease import ExecutionLease, LeaseError
from .policy import PolicyDecision, RiskClass, classify


class Executor(Protocol):
    """Implemented by native and browser adapters."""

    name: str

    def resolve(self, action: Action) -> ResolvedTarget | None:
        """Resolve the target against a fresh observation."""

    def material_state_digest(self, action: Action, target: ResolvedTarget) -> str:
        """Digest of the record state the approval depends on (e.g. reviewed draft)."""

    def dispatch(self, action: Action, target: ResolvedTarget, ticket_id: str) -> EffectStatus:
        """Perform one operation. Raise TimeoutError if the outcome is unknown."""


class Status(str, Enum):
    DISPATCHED = "dispatched"
    NEEDS_CONFIRMATION = "needs_confirmation"
    PAUSED = "paused"
    HANDOFF = "handoff"
    REFUSED = "refused"


@dataclass(frozen=True)
class BrokerOutcome:
    status: Status
    reason: str = ""
    risk: RiskClass | None = None
    challenge: ApprovalChallenge | None = None
    receipt: ActionReceipt | None = None


class ActionBroker:
    def __init__(
        self,
        clock: Clock,
        lease: ExecutionLease,
        approvals: ApprovalManager,
        journal: ActionJournal,
        executor: Executor,
    ) -> None:
        self._clock = clock
        self._lease = lease
        self._approvals = approvals
        self._journal = journal
        self._exec = executor

    def propose(
        self,
        action: Action,
        *,
        draft_autosave_understood: bool = False,
        recipe_risk: RiskClass | None = None,
        summary: str = "",
    ) -> BrokerOutcome:
        if self._lease.stopped:
            return BrokerOutcome(Status.REFUSED, "stopped")
        target = self._resolve(action)
        if isinstance(target, BrokerOutcome):
            return target
        risk, decision = classify(
            action, target, draft_autosave_understood=draft_autosave_understood, recipe_risk=recipe_risk
        )
        if decision == PolicyDecision.HANDOFF:
            self._lease.pause("credentials or security prompt: handed to the user")
            return BrokerOutcome(Status.HANDOFF, "this step needs you to act directly", risk)
        if decision == PolicyDecision.PAUSE:
            self._lease.pause("unknown effect")
            return BrokerOutcome(Status.PAUSED, "the effect of this step is unclear", risk)
        if decision == PolicyDecision.CONFIRM:
            challenge = self._approvals.issue(
                action,
                target,
                self._exec.material_state_digest(action, target),
                summary or _default_summary(action),
            )
            return BrokerOutcome(Status.NEEDS_CONFIRMATION, "", risk, challenge=challenge)
        return self._dispatch(action, target, risk)

    def execute_approved(self, action: Action, challenge_id: str) -> BrokerOutcome:
        """Revalidate against fresh state, consume the approval, dispatch once."""
        if self._lease.stopped:
            return BrokerOutcome(Status.REFUSED, "stopped")
        if self._lease.paused_reason:
            # Do not spend the approval while paused; resume reacquires first.
            return BrokerOutcome(Status.REFUSED, f"paused: {self._lease.paused_reason}")
        target = self._resolve(action)
        if isinstance(target, BrokerOutcome):
            self._approvals.invalidate_task(action.task_id)
            return target
        risk, _ = classify(action, target)
        try:
            self._approvals.consume(
                challenge_id, action, target, self._exec.material_state_digest(action, target)
            )
        except ApprovalError as exc:
            return BrokerOutcome(Status.REFUSED, str(exc), risk)
        return self._dispatch(action, target, risk)

    # ------------------------------------------------------------------
    def _resolve(self, action: Action) -> ResolvedTarget | BrokerOutcome:
        if self._lease.holder != action.task_id:
            return BrokerOutcome(Status.REFUSED, "task does not hold the input lease")
        target = self._exec.resolve(action)
        if target is None:
            self._lease.pause("target not found")
            return BrokerOutcome(Status.PAUSED, "could not find that control")
        if not target.unique:
            self._lease.pause("ambiguous target")
            return BrokerOutcome(Status.PAUSED, "more than one control matches")
        if not (target.enabled and target.visible):
            self._lease.pause("target not actionable")
            return BrokerOutcome(Status.PAUSED, "that control is disabled or hidden")
        return target

    def _dispatch(self, action: Action, target: ResolvedTarget, risk: RiskClass) -> BrokerOutcome:
        state = self._exec.material_state_digest(action, target)
        digest = approval_digest(action, target, state)

        prior = self._journal.prior_dispatch(action.task_id, action.step_id, digest)
        if prior and not action.idempotent:
            if prior.effect == EffectStatus.UNKNOWN:
                self._lease.pause("earlier attempt has unknown outcome")
                return BrokerOutcome(
                    Status.PAUSED, "an earlier attempt may have gone through; check before retrying", risk
                )
            if prior.effect == EffectStatus.KNOWN_SUCCESS:
                return BrokerOutcome(Status.REFUSED, "this exact step already succeeded", risk)

        try:
            ticket = self._lease.issue_ticket(action.task_id, action.step_id)
        except LeaseError as exc:
            return BrokerOutcome(Status.REFUSED, str(exc), risk)

        self._journal.record_intent(
            ticket.ticket_id, action.task_id, action.step_id, digest, action.idempotent, self._clock.wall()
        )
        started = self._clock.monotonic()
        try:
            self._lease.redeem(ticket.ticket_id, action.task_id)
        except LeaseError as exc:
            self._journal.record_outcome(ticket.ticket_id, EffectStatus.NOT_DISPATCHED, self._clock.wall(), str(exc))
            return BrokerOutcome(Status.REFUSED, str(exc), risk)

        detail = ""
        try:
            effect = self._exec.dispatch(action, target, ticket.ticket_id)
        except TimeoutError as exc:
            effect, detail = EffectStatus.UNKNOWN, f"timeout: {exc}"
        except Exception as exc:  # noqa: BLE001 - any backend failure is an unknown effect
            effect, detail = EffectStatus.UNKNOWN, f"backend error: {exc}"

        if effect != EffectStatus.UNKNOWN:
            self._journal.record_outcome(ticket.ticket_id, effect, self._clock.wall(), detail)
        receipt = ActionReceipt(
            ticket_id=ticket.ticket_id,
            task_id=action.task_id,
            step_id=action.step_id,
            backend=self._exec.name,
            resolved_identity=target.identity,
            started_at=started,
            ended_at=self._clock.monotonic(),
            effect=effect,
            detail=detail,
        )
        if effect == EffectStatus.UNKNOWN:
            self._lease.pause("dispatch outcome unknown")
            return BrokerOutcome(Status.PAUSED, "not sure whether that went through; checking first", risk, receipt=receipt)
        return BrokerOutcome(Status.DISPATCHED, "", risk, receipt=receipt)


def _default_summary(action: Action) -> str:
    name = action.target.name_exact or action.target.role
    where = f" in {action.target.container_name}" if action.target.container_name else ""
    effect = action.expected_effect or "an effect that cannot be undone automatically"
    return f"{action.kind.value.replace('_', ' ').title()} '{name}'{where}. This will: {effect}."
