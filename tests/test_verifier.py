from sentinel_ae.contracts import NodeSource, PFieldValueEquals, SceneNode
from sentinel_ae.verifier import EvalContext, VerificationOutcome as V, evaluate


def _with_label(obs, text):
    label = SceneNode(node_id="lbl-dup", role="label", name=text, value=text, source=NodeSource.FIXTURE, parent="win")
    return obs.model_copy(update={"nodes": [*obs.nodes, label]})


def _project_field(obs):
    return next(n for n in obs.nodes if n.name == "Project" and n.value is not None)


def test_label_text_does_not_count_as_field_value(fixture):
    obs = _with_label(fixture.observe("t"), "Project")
    field = _project_field(fixture.observe("t"))
    p = PFieldValueEquals(type="field_value_equals", role=field.role, name_exact="Project", value=field.value)
    assert evaluate(p, obs, EvalContext()).outcome == V.PASS


def test_duplicate_editable_fields_stay_unknown(fixture):
    base = fixture.observe("t")
    field = _project_field(base)
    dup = field.model_copy(update={"node_id": "dup"})
    obs = base.model_copy(update={"nodes": [*base.nodes, dup]})
    p = PFieldValueEquals(type="field_value_equals", role=field.role, name_exact="Project", value=field.value)
    assert evaluate(p, obs, EvalContext()).outcome == V.UNKNOWN
