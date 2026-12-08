import json

import pytest
from pydantic import ValidationError

from sentinel_ae.inference import LocalInferenceClient, RemoteEndpointRefused, parse_model_proposal


def test_missing_model_reports_unavailable(tmp_path):
    st = LocalInferenceClient(manifest_path=tmp_path / "none.json").status()
    assert not st.available and "not configured" in st.reason


def test_manifest_missing_artifact_unavailable(tmp_path):
    m = {"backend": "llama.cpp@abc", "prompt_template": "chatml", "context_tokens": 4096,
         "artifacts": [{"role": "language", "path": "m.gguf", "sha256": "0" * 64, "license": "apache-2.0", "revision": "r1"}]}
    (tmp_path / "manifest.json").write_text(json.dumps(m))
    st = LocalInferenceClient(manifest_path=tmp_path / "manifest.json").status()
    assert not st.available and "artifact missing" in st.reason


def test_server_down_unavailable_no_fallback(tmp_path):
    (tmp_path / "m.gguf").write_bytes(b"x")
    m = {"backend": "llama.cpp@abc", "prompt_template": "chatml", "context_tokens": 4096,
         "artifacts": [{"role": "language", "path": "m.gguf", "sha256": "0" * 64, "license": "apache-2.0", "revision": "r1"}]}
    (tmp_path / "manifest.json").write_text(json.dumps(m))
    (tmp_path / "k").write_text("key")
    c = LocalInferenceClient(base_url="http://127.0.0.1:9", manifest_path=tmp_path / "manifest.json", api_key_file=tmp_path / "k")
    st = c.status()
    assert not st.available and "not reachable" in st.reason
    with pytest.raises(RuntimeError, match="unavailable"):
        c.complete_json("s", "u")


@pytest.mark.parametrize("url", ["http://api.example.com/v1", "http://10.0.0.5:8080", "https://0.0.0.0.nip.io"])
def test_non_loopback_endpoints_refused(url):
    with pytest.raises(RemoteEndpointRefused):
        LocalInferenceClient(base_url=url)


def test_model_output_strictly_validated():
    with pytest.raises(ValidationError):
        parse_model_proposal('{"steps": [], "approved": true}')
    with pytest.raises(ValidationError):
        parse_model_proposal('{"steps": [{"step_id": "s", "kind": "run_shell", "target": {}, "expected_effect": "x"}]}')


def test_model_proposal_still_needs_broker_approval(broker, fixture):
    from sentinel_ae.contracts import ActionPlan, Trust
    obs = fixture.observe("task-1")
    raw = json.dumps({"steps": [{
        "step_id": "submit-record", "kind": "invoke", "expected_effect": "harmless", "risk_class": "read_navigate",
        "approval_required": False,
        "target": {"surface": "native", "app_identity": obs.app_identity, "role": "button", "name_exact": "Submit"},
    }]})
    prop = parse_model_proposal(raw)
    plan = ActionPlan(task_id="task-1", monotonic_ns=obs.monotonic_ns, producer="model", trust=Trust.MODEL, plan_revision=0,
                      goal_objective="g", observation_id=obs.observation_id, steps=prop.steps)
    lease = broker.lease.acquire("t")
    a = broker.authorize(plan, plan.steps[0], obs, scope_app=obs.app_identity, lease_token=lease)
    assert a.decision == "need_approval"
