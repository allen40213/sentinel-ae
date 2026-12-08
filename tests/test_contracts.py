import pytest
from pydantic import ValidationError

from sentinel_ae.contracts import (
    MAX_STEPS, ActionKind, ActionStep, CapabilityReport, Rect, Surface, Target, canonical_digest,
)
from sentinel_ae.adapters.base import all_unavailable


def _target():
    return Target(surface=Surface.NATIVE, app_identity="a", role="button", name_exact="OK")


def test_unknown_fields_rejected():
    with pytest.raises(ValidationError):
        ActionStep(step_id="s", kind=ActionKind.INVOKE, target=_target(), expected_effect="x", shell="rm -rf /")


def test_step_limits_enforced():
    from sentinel_ae.contracts import ActionPlan, Trust
    step = ActionStep(step_id="s", kind=ActionKind.INVOKE, target=_target(), expected_effect="x")
    with pytest.raises(ValidationError):
        ActionPlan(task_id="t", monotonic_ns=0, producer="p", trust=Trust.MODEL, plan_revision=0, goal_objective="g",
                   observation_id="o", steps=[step] * (MAX_STEPS + 1))


def test_capability_report_must_cover_every_capability():
    caps = all_unavailable("x")
    CapabilityReport(backend="b", os_family="linux", capabilities=caps)
    with pytest.raises(ValidationError):
        CapabilityReport(backend="b", os_family="linux", capabilities=caps[:-1])


def test_rect_rejects_negative_size():
    with pytest.raises(ValidationError):
        Rect(x=0, y=0, w=-1, h=2)


def test_canonical_digest_is_order_independent():
    assert canonical_digest({"a": 1, "b": [1, 2]}) == canonical_digest({"b": [1, 2], "a": 1})
    assert canonical_digest({"a": 1}) != canonical_digest({"a": 2})
