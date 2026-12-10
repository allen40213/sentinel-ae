import pytest
from pydantic import ValidationError

from sentinel_ae.core.contracts import approval_digest, canonical_digest

from conftest import make_action


def test_unknown_fields_rejected():
    with pytest.raises(ValidationError):
        make_action(run_shell="rm -rf /")


def test_unknown_action_kind_rejected():
    with pytest.raises(ValidationError):
        make_action(kind="evaluate_javascript")


def test_unbounded_parameters_rejected():
    with pytest.raises(ValidationError):
        make_action(parameters={f"p{i}": i for i in range(33)})
    with pytest.raises(ValidationError):
        make_action(parameters={"v": "x" * 5000})


def test_canonical_digest_ignores_key_order():
    assert canonical_digest({"a": 1, "b": 2}) == canonical_digest({"b": 2, "a": 1})


def test_planner_risk_hint_does_not_change_digest(executor):
    a = make_action()
    b = make_action(proposed_risk_class="read_navigate", proposed_approval_required=False)
    t = executor.target
    assert approval_digest(a, t, "s") == approval_digest(b, t, "s")


@pytest.mark.parametrize(
    "change",
    [
        {"plan_revision": 4},
        {"parameters": {"hours": "9"}},
        {"step_id": "other"},
        {"task_id": "task-002"},
    ],
)
def test_digest_changes_with_material_fields(executor, change):
    t = executor.target
    assert approval_digest(make_action(), t, "s") != approval_digest(make_action(**change), t, "s")
