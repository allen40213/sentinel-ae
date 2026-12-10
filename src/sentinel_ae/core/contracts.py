"""Typed contracts shared by the coordinator, broker, and native adapters.

Every model forbids unknown fields and bounds its collections, as the PRD
requires. Values produced by a model, OCR, or page text are untrusted; these
types validate shape, not truth.
"""

from __future__ import annotations

import hashlib
import json
from enum import Enum
from typing import Any

from pydantic import BaseModel, ConfigDict, Field, field_validator

SCHEMA_VERSION = "1.0"

MAX_PARAMS = 32
MAX_TEXT = 4096


class _Strict(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)


class ActionKind(str, Enum):
    """Allowlisted operations. Anything else is rejected at validation."""

    READ = "read"
    FOCUS = "focus"
    SCROLL = "scroll"
    NAVIGATE = "navigate"
    SET_VALUE = "set_value"
    SELECT = "select"
    INVOKE = "invoke"
    KEY = "key"


class Surface(str, Enum):
    BROWSER = "browser"
    NATIVE = "native"


class Target(_Strict):
    surface: Surface
    role: str = Field(max_length=128)
    name_exact: str | None = Field(default=None, max_length=512)
    container_name: str | None = Field(default=None, max_length=512)
    origin: str | None = Field(default=None, max_length=512)
    app_identity: str | None = Field(default=None, max_length=512)


class Action(_Strict):
    """A proposed step. Proposals may carry a risk hint, but the broker ignores it."""

    schema_version: str = SCHEMA_VERSION
    task_id: str = Field(min_length=1, max_length=128)
    plan_revision: int = Field(ge=0)
    step_id: str = Field(min_length=1, max_length=128)
    kind: ActionKind
    target: Target
    parameters: dict[str, str | int | float | bool] = Field(default_factory=dict)
    expected_effect: str = Field(default="", max_length=MAX_TEXT)
    idempotent: bool = False
    deadline_ms: int = Field(default=15000, gt=0, le=120_000)
    # Untrusted hints from a planner. Recorded for audit, never used for policy.
    proposed_risk_class: str | None = Field(default=None, max_length=64)
    proposed_approval_required: bool | None = None

    @field_validator("parameters")
    @classmethod
    def _bounded(cls, v: dict[str, Any]) -> dict[str, Any]:
        if len(v) > MAX_PARAMS:
            raise ValueError(f"at most {MAX_PARAMS} parameters")
        for key, val in v.items():
            if len(key) > 128 or (isinstance(val, str) and len(val) > MAX_TEXT):
                raise ValueError("parameter too long")
        return v


class ResolvedTarget(_Strict):
    """The control as resolved against a fresh observation."""

    observation_id: str = Field(max_length=128)
    identity: str = Field(max_length=512)  # observation-scoped id; never persisted as permanent
    role: str = Field(max_length=128)
    name: str | None = Field(default=None, max_length=512)
    enabled: bool = True
    visible: bool = True
    unique: bool = True


def canonical_digest(payload: Any) -> str:
    """SHA-256 over canonical JSON. Stable across key order."""
    data = json.dumps(payload, sort_keys=True, separators=(",", ":"), default=str)
    return hashlib.sha256(data.encode("utf-8")).hexdigest()


def approval_digest(action: Action, target: ResolvedTarget, material_state_digest: str) -> str:
    """Bind approval to action, parameters, target identity, material state,
    plan revision, and task. Planner hints are excluded so they cannot be
    used to alter what was approved."""
    return canonical_digest(
        {
            "task_id": action.task_id,
            "plan_revision": action.plan_revision,
            "step_id": action.step_id,
            "kind": action.kind.value,
            "target": action.target.model_dump(mode="json"),
            "parameters": action.parameters,
            "expected_effect": action.expected_effect,
            "resolved_identity": target.identity,
            "resolved_role": target.role,
            "resolved_name": target.name,
            "material_state": material_state_digest,
        }
    )


class ChallengeState(str, Enum):
    PENDING = "pending"
    APPROVED = "approved"
    DECLINED = "declined"
    EXPIRED = "expired"
    INVALIDATED = "invalidated"
    CONSUMED = "consumed"


class ApprovalChallenge(_Strict):
    challenge_id: str
    nonce: str
    task_id: str
    plan_revision: int
    step_id: str
    digest: str
    summary: str = Field(max_length=MAX_TEXT)
    issued_at: float  # monotonic
    expires_at: float  # monotonic
    modality: str = Field(default="unspecified", max_length=64)


class ApprovalDecision(_Strict):
    challenge_id: str
    nonce: str
    approve: bool
    source: str  # must be InputSource.SENTINEL_UI


class EffectStatus(str, Enum):
    NOT_DISPATCHED = "not_dispatched"
    KNOWN_SUCCESS = "known_success"
    KNOWN_FAILURE = "known_failure"
    UNKNOWN = "unknown"


class ActionReceipt(_Strict):
    ticket_id: str
    task_id: str
    step_id: str
    backend: str
    resolved_identity: str
    started_at: float
    ended_at: float
    effect: EffectStatus
    detail: str = Field(default="", max_length=MAX_TEXT)
