"""Deterministic risk classification. No model participates.

Labels from the target application are untrusted: vocabulary can only *raise*
risk, and only an exact allowlisted navigation label (or a verified recipe) can
classify an invoke as read/navigate. Plan hints (risk_class/approval_required)
are advisory and can raise but never lower the computed class.
"""

from __future__ import annotations

import re

from .contracts import ActionKind, ActionStep, ApplicationRecipe, RiskClass, SceneNode, Sensitivity

_ORDER = [
    RiskClass.READ_NAVIGATE,
    RiskClass.REVERSIBLE_DRAFT,
    RiskClass.EXTERNAL_COMMIT,
    RiskClass.UNKNOWN,
    RiskClass.CREDENTIAL,
]

CONSEQUENTIAL = re.compile(
    r"\b(submit|send|purchase|buy|pay|order|checkout|publish|post|delete|remove|erase|destroy|"
    r"overwrite|replace|approve|grant|revoke|share|transfer|commit|sign|confirm|book|"
    r"unsubscribe|deploy|merge|release|wire|invite)\b",
    re.IGNORECASE,
)
NAVIGATION_EXACT = {"next", "back", "previous", "open details", "expand", "collapse", "show more", "tab"}
EDITABLE_ROLES = {"textbox", "text", "entry", "edit", "combobox", "spinbutton", "searchbox", "textarea", "date"}
TOGGLE_ROLES = {"checkbox", "radio", "switch", "radiobutton", "check box", "toggle"}
CREDENTIAL_ROLES = {"password", "password text", "secure_text_field"}
NAV_KEYS = {"Tab", "Shift+Tab", "Up", "Down", "Left", "Right", "Home", "End", "PageUp", "PageDown", "Escape"}
ACTIVATE_KEYS = {"Enter", "Return", "Space"}
ALLOWED_KEYS = NAV_KEYS | ACTIVATE_KEYS
CREDENTIAL_WORDS = re.compile(r"\b(password|passcode|one[- ]time code|mfa|2fa|otp|pin)\b", re.IGNORECASE)


def max_risk(*classes: RiskClass | None) -> RiskClass:
    present = [c for c in classes if c is not None]
    return max(present, key=_ORDER.index) if present else RiskClass.UNKNOWN


def classify(
    step: ActionStep,
    node: SceneNode | None,
    recipe: ApplicationRecipe | None = None,
) -> tuple[RiskClass, str]:
    """Return (risk class, human-readable reason)."""
    name = (node.name if node else step.target.name_exact or "").strip()
    role = (node.role if node else step.target.role).lower()

    if node is not None and (node.sensitivity == Sensitivity.PROTECTED or role in CREDENTIAL_ROLES):
        return RiskClass.CREDENTIAL, "Protected or credential field: control is handed to you."
    if CREDENTIAL_WORDS.search(name) and step.kind in (ActionKind.SET_VALUE, ActionKind.KEY):
        return RiskClass.CREDENTIAL, "Credential entry is never automated."

    reason = ""
    if step.kind in (ActionKind.READ, ActionKind.FOCUS):
        base, reason = RiskClass.READ_NAVIGATE, "Reading or moving focus has no external effect."
    elif step.kind == ActionKind.SET_VALUE:
        if role in EDITABLE_ROLES or role in TOGGLE_ROLES:
            base, reason = RiskClass.REVERSIBLE_DRAFT, "Edits a draft field; nothing is sent."
        else:
            base, reason = RiskClass.UNKNOWN, f"Setting a value on a '{role}' has an unknown effect."
    elif step.kind == ActionKind.KEY:
        key = step.params.get("key", "")
        if key in NAV_KEYS:
            base, reason = RiskClass.READ_NAVIGATE, "Navigation key."
        elif key in ACTIVATE_KEYS:
            base, reason = _invoke_class(name, role)
        else:
            base, reason = RiskClass.UNKNOWN, f"Key '{key}' is not allowlisted."
    elif step.kind in (ActionKind.INVOKE, ActionKind.COORDINATE_CLICK):
        if node is None:
            base, reason = RiskClass.UNKNOWN, "No grounded target at dispatch."
        elif step.kind == ActionKind.COORDINATE_CLICK and role in EDITABLE_ROLES:
            base, reason = RiskClass.READ_NAVIGATE, "Click focuses an editable field."
        else:
            base, reason = _invoke_class(name, role)
    else:  # pragma: no cover - enum exhaustive
        base, reason = RiskClass.UNKNOWN, "Unsupported action."

    if CONSEQUENTIAL.search(step.expected_effect or ""):
        if _ORDER.index(base) < _ORDER.index(RiskClass.EXTERNAL_COMMIT):
            base, reason = RiskClass.EXTERNAL_COMMIT, "The stated expected effect is consequential."

    recipe_class = None
    if recipe is not None and step.step_id in recipe.risk_overrides:
        recipe_class = recipe.risk_overrides[step.step_id]
        # A verified recipe may resolve UNKNOWN, but never below a consequential label.
        if base == RiskClass.UNKNOWN and not CONSEQUENTIAL.search(name):
            base, reason = recipe_class, f"Classified by verified recipe {recipe.recipe_id}."
    hinted = step.risk_class
    if step.approval_required and _ORDER.index(base) < _ORDER.index(RiskClass.EXTERNAL_COMMIT):
        hinted = max_risk(hinted, RiskClass.EXTERNAL_COMMIT)
    final = max_risk(base, hinted)
    if final != base:
        reason = f"Plan requested stricter handling ({final.value})."
    return final, reason


def _invoke_class(name: str, role: str) -> tuple[RiskClass, str]:
    if not name:
        return RiskClass.UNKNOWN, "The control has no accessible name; its effect is unknown."
    if CONSEQUENTIAL.search(name):
        return RiskClass.EXTERNAL_COMMIT, f"'{name}' may change data outside this draft."
    if name.strip().lower() in NAVIGATION_EXACT:
        return RiskClass.READ_NAVIGATE, f"'{name}' is an allowlisted navigation control."
    if role in TOGGLE_ROLES:
        return RiskClass.REVERSIBLE_DRAFT, "Toggles a draft option."
    return RiskClass.UNKNOWN, f"The effect of '{name}' is not known."
