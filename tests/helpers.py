from sentinel_ae.contracts import ApprovalDecision
from sentinel_ae.planner import TemplatePlanner, parse_request


def plan_for(fixture, request, task_id="task-1", revision=0):
    obs = fixture.observe(task_id)
    return obs, TemplatePlanner().plan(parse_request(request), obs, revision, fixture.surface)


def approve(broker, ch, approved=True):
    return broker.decide(ApprovalDecision(challenge_id=ch.challenge_id, nonce=ch.nonce, approved=approved, modality="test"))
