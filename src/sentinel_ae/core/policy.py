"""Risk classification in code. A planner's risk_class is never trusted.

Classification is deliberately conservative: anything not clearly a read,
navigation, or reversible draft edit requires confirmation, and anything the
classifier cannot place pauses.
"""

from __future__ import annotations

import re
from enum import Enum

from .contracts import Action, ActionKind, ResolvedTarget


class RiskClass(str, Enum):
    READ_NAVIGATE = "read_navigate"
    REVERSIBLE_DRAFT = "reversible_draft"
    EXTERNAL_COMMIT = "external_commit"
    CREDENTIAL = "credential"
    UNKNOWN = "unknown"


class PolicyDecision(str, Enum):
    ALLOW = "allow"
    CONFIRM = "confirm"
    PAUSE = "pause"
    HANDOFF = "handoff"  # transfer control to the user (credentials, MFA, secure prompts)


_COMMIT_WORDS = re.compile(
    r"\b(submit|send|post|publish|purchase|buy|pay|order|checkout|delete|remove|"
    r"erase|overwrite|replace|transfer|approve|sign|confirm|commit|save|apply|"
    r"share|invite|grant|revoke|unsubscribe|cancel|close account|place)\b",
    re.IGNORECASE,
)
_CREDENTIAL_ROLES = {"password", "passwordfield", "securetextfield", "password_text"}
_CREDENTIAL_WORDS = re.compile(
    r"\b(password|passcode|pin|one[- ]time|otp|mfa|2fa|verification code|security code|"
    r"sign in|log ?in)\b",
    re.IGNORECASE,
)

_READ_KINDS = {ActionKind.READ, ActionKind.FOCUS, ActionKind.SCROLL}


def _text(action: Action, target: ResolvedTarget | None) -> str:
    parts = [
        action.expected_effect,
        action.target.name_exact or "",
        action.target.container_name or "",
        target.name if target and target.name else "",
    ]
    return " ".join(parts)


def classify(
    action: Action,
    target: ResolvedTarget | None = None,
    *,
    draft_autosave_understood: bool = False,
    recipe_risk: RiskClass | None = None,
) -> tuple[RiskClass, PolicyDecision]:
    """Return the risk class and the policy decision for one step.

    ``recipe_risk`` comes from a verified application recipe; it may raise the
    class but never lower it below what the action's own semantics imply.
    """
    text = _text(action, target)
    role = (target.role if target else action.target.role).lower()

    if role in _CREDENTIAL_ROLES or _CREDENTIAL_WORDS.search(text):
        return RiskClass.CREDENTIAL, PolicyDecision.HANDOFF

    if action.kind in _READ_KINDS:
        risk = RiskClass.READ_NAVIGATE
    elif action.kind == ActionKind.NAVIGATE:
        # Navigation can discard unsaved work or trigger GET side effects.
        risk = RiskClass.READ_NAVIGATE if not _COMMIT_WORDS.search(text) else RiskClass.EXTERNAL_COMMIT
    elif action.kind in (ActionKind.SET_VALUE, ActionKind.SELECT):
        risk = RiskClass.EXTERNAL_COMMIT if _COMMIT_WORDS.search(text) else RiskClass.REVERSIBLE_DRAFT
    elif action.kind == ActionKind.INVOKE:
        # A button whose effect is not clearly a commit stays unknown until a
        # verified recipe vouches for it.
        risk = RiskClass.EXTERNAL_COMMIT if _COMMIT_WORDS.search(text) else RiskClass.UNKNOWN
    elif action.kind == ActionKind.KEY:
        key = str(action.parameters.get("key", "")).lower()
        risk = RiskClass.EXTERNAL_COMMIT if key in {"enter", "return", "ctrl+enter", "cmd+enter", "delete"} else RiskClass.UNKNOWN
    else:  # pragma: no cover - ActionKind is exhaustive
        risk = RiskClass.UNKNOWN

    if recipe_risk is not None and recipe_risk != RiskClass.UNKNOWN:
        if risk == RiskClass.UNKNOWN:
            # A verified recipe may resolve an unknown effect into a known class.
            risk = recipe_risk
        else:
            # Otherwise it may only raise the class, never lower it.
            risk = max(risk, recipe_risk, key=_ORDER.index)

    return risk, _decision_for(risk, draft_autosave_understood)


_ORDER = [
    RiskClass.READ_NAVIGATE,
    RiskClass.REVERSIBLE_DRAFT,
    RiskClass.EXTERNAL_COMMIT,
    RiskClass.CREDENTIAL,
]


def _decision_for(risk: RiskClass, draft_autosave_understood: bool) -> PolicyDecision:
    if risk == RiskClass.READ_NAVIGATE:
        return PolicyDecision.ALLOW
    if risk == RiskClass.REVERSIBLE_DRAFT:
        return PolicyDecision.ALLOW if draft_autosave_understood else PolicyDecision.CONFIRM
    if risk == RiskClass.EXTERNAL_COMMIT:
        return PolicyDecision.CONFIRM
    if risk == RiskClass.CREDENTIAL:
        return PolicyDecision.HANDOFF
    return PolicyDecision.PAUSE
