import pytest

from sentinel_ae.core import PolicyDecision, ResolvedTarget, RiskClass, classify

from conftest import make_action


def test_submit_requires_confirmation_even_if_planner_says_safe():
    action = make_action(proposed_risk_class="read_navigate", proposed_approval_required=False)
    risk, decision = classify(action)
    assert risk == RiskClass.EXTERNAL_COMMIT
    assert decision == PolicyDecision.CONFIRM


@pytest.mark.parametrize("kind", ["read", "focus", "scroll"])
def test_reads_are_allowed(kind):
    assert classify(make_action(kind=kind))[1] == PolicyDecision.ALLOW


def test_unknown_button_pauses():
    action = make_action(target={"surface": "native", "role": "button", "name_exact": "Go"}, expected_effect="")
    assert classify(action) == (RiskClass.UNKNOWN, PolicyDecision.PAUSE)


def test_draft_edit_asks_unless_autosave_understood():
    action = make_action(
        kind="set_value",
        target={"surface": "browser", "role": "textbox", "name_exact": "Hours"},
        parameters={"value": "8"},
        expected_effect="Fill the hours field in the draft",
    )
    assert classify(action)[1] == PolicyDecision.CONFIRM
    assert classify(action, draft_autosave_understood=True)[1] == PolicyDecision.ALLOW


def test_password_field_is_handed_to_user():
    action = make_action(
        kind="set_value",
        target={"surface": "browser", "role": "textbox", "name_exact": "Password"},
        expected_effect="Enter password",
    )
    assert classify(action)[1] == PolicyDecision.HANDOFF


def test_resolved_secure_field_role_is_handed_to_user():
    action = make_action(kind="set_value", target={"surface": "native", "role": "textfield"}, expected_effect="fill")
    secure = ResolvedTarget(observation_id="o", identity="i", role="SecureTextField")
    assert classify(action, secure)[1] == PolicyDecision.HANDOFF


def test_enter_key_counts_as_commit():
    action = make_action(kind="key", parameters={"key": "Enter"}, expected_effect="")
    assert classify(action)[1] == PolicyDecision.CONFIRM


def test_recipe_can_raise_but_not_lower_risk():
    submit = make_action()
    assert classify(submit, recipe_risk=RiskClass.READ_NAVIGATE)[0] == RiskClass.EXTERNAL_COMMIT
    read = make_action(kind="read")
    assert classify(read, recipe_risk=RiskClass.EXTERNAL_COMMIT)[0] == RiskClass.EXTERNAL_COMMIT


def test_recipe_can_resolve_unknown_button():
    action = make_action(target={"surface": "native", "role": "button", "name_exact": "Next"}, expected_effect="")
    assert classify(action, recipe_risk=RiskClass.READ_NAVIGATE)[1] == PolicyDecision.ALLOW
