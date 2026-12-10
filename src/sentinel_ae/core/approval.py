"""Approval challenges bound to the exact action, target, and material state.

No response, timeout, or model assertion is approval. A decision is accepted
only from Sentinel's own UI, with the matching nonce, before expiry, once.
"""

from __future__ import annotations

import secrets
from dataclasses import dataclass

from .clock import Clock
from .contracts import (
    Action,
    ApprovalChallenge,
    ApprovalDecision,
    ChallengeState,
    ResolvedTarget,
    approval_digest,
)

DEFAULT_EXPIRY_S = 60.0


class ApprovalError(Exception):
    """Raised when a decision or consumption is refused. Message is user-safe."""


@dataclass
class _Record:
    challenge: ApprovalChallenge
    state: ChallengeState


class ApprovalManager:
    def __init__(self, clock: Clock, expiry_s: float = DEFAULT_EXPIRY_S) -> None:
        if expiry_s <= 0 or expiry_s > DEFAULT_EXPIRY_S:
            # Policy may shorten the window but not lengthen it past the PRD default.
            raise ValueError("expiry must be in (0, 60] seconds")
        self._clock = clock
        self._expiry = expiry_s
        self._records: dict[str, _Record] = {}

    def issue(
        self,
        action: Action,
        target: ResolvedTarget,
        material_state_digest: str,
        summary: str,
        modality: str = "unspecified",
    ) -> ApprovalChallenge:
        if not summary.strip():
            raise ValueError("a confirmation must describe the action and its consequence")
        # Any earlier pending challenge for the same step is superseded.
        for rec in self._records.values():
            if (
                rec.state in (ChallengeState.PENDING, ChallengeState.APPROVED)
                and rec.challenge.task_id == action.task_id
                and rec.challenge.step_id == action.step_id
            ):
                rec.state = ChallengeState.INVALIDATED
        now = self._clock.monotonic()
        challenge = ApprovalChallenge(
            challenge_id=secrets.token_hex(8),
            nonce=secrets.token_hex(16),
            task_id=action.task_id,
            plan_revision=action.plan_revision,
            step_id=action.step_id,
            digest=approval_digest(action, target, material_state_digest),
            summary=summary,
            issued_at=now,
            expires_at=now + self._expiry,
            modality=modality,
        )
        self._records[challenge.challenge_id] = _Record(challenge, ChallengeState.PENDING)
        return challenge

    def state(self, challenge_id: str) -> ChallengeState:
        rec = self._get(challenge_id)
        self._expire_if_due(rec)
        return rec.state

    def decide(self, decision: ApprovalDecision) -> ChallengeState:
        from .lease import InputSource  # local import avoids a cycle

        rec = self._get(decision.challenge_id)
        self._expire_if_due(rec)
        if decision.source != InputSource.SENTINEL_UI.value:
            raise ApprovalError("decisions are accepted only from Sentinel's own controls")
        if not secrets.compare_digest(decision.nonce, rec.challenge.nonce):
            raise ApprovalError("this approval does not match the current request")
        if rec.state != ChallengeState.PENDING:
            raise ApprovalError(f"this request is no longer open ({rec.state.value})")
        rec.state = ChallengeState.APPROVED if decision.approve else ChallengeState.DECLINED
        return rec.state

    def consume(
        self,
        challenge_id: str,
        action: Action,
        target: ResolvedTarget,
        material_state_digest: str,
    ) -> None:
        """Called after revalidation, immediately before dispatch. Single use."""
        rec = self._get(challenge_id)
        self._expire_if_due(rec)
        if rec.state != ChallengeState.APPROVED:
            raise ApprovalError(f"no valid approval ({rec.state.value})")
        current = approval_digest(action, target, material_state_digest)
        if not secrets.compare_digest(current, rec.challenge.digest):
            rec.state = ChallengeState.INVALIDATED
            raise ApprovalError("the action, target, or record changed after approval; ask again")
        rec.state = ChallengeState.CONSUMED

    def invalidate_task(self, task_id: str) -> None:
        for rec in self._records.values():
            if rec.challenge.task_id == task_id and rec.state in (
                ChallengeState.PENDING,
                ChallengeState.APPROVED,
            ):
                rec.state = ChallengeState.INVALIDATED

    def _get(self, challenge_id: str) -> _Record:
        try:
            return self._records[challenge_id]
        except KeyError:
            raise ApprovalError("unknown approval request") from None

    def _expire_if_due(self, rec: _Record) -> None:
        if rec.state in (ChallengeState.PENDING, ChallengeState.APPROVED) and (
            self._clock.monotonic() >= rec.challenge.expires_at
        ):
            rec.state = ChallengeState.EXPIRED
