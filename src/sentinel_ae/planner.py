"""Planners propose; they never authorize.

TemplatePlanner is deterministic and model-free; it covers the declared fixture
workflows. ModelPlanner (inference.py) is optional and reports unavailable when no
reviewed local model is configured.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field

from .contracts import (
    ActionKind,
    ActionPlan,
    ActionStep,
    Observation,
    PDraftMatchesReviewedDigest,
    PFieldValueEquals,
    PRecordIdentityUnchanged,
    PRecordStateEquals,
    PUniqueEnabledTarget,
    Surface,
    Target,
    Trust,
)


@dataclass
class TaskSpec:
    kind: str  # "describe" | "fill_form"
    request: str
    fields: dict[str, str] = field(default_factory=dict)
    submit: bool = False
    submit_label: str = "Submit"


_KV = re.compile(r"([A-Za-z][A-Za-z ]{0,40}?)\s*=\s*([^;]{0,200})")


def parse_request(text: str) -> TaskSpec:
    """Model-free intent parser for the preview: 'describe' or 'Field=value; ...; submit'."""
    t = text.strip()
    low = t.lower()
    if not t or low.startswith(("describe", "what is on", "where am i")):
        return TaskSpec(kind="describe", request=t or "Describe this window")
    fields = {k.strip(): v.strip() for k, v in _KV.findall(t)}
    submit = bool(re.search(r"\bsubmit\b", low)) and not re.search(r"\b(don't|do not|without) submit", low)
    if not fields and not submit:
        return TaskSpec(kind="describe", request=t)
    return TaskSpec(kind="fill_form", request=t, fields=fields, submit=submit)


class PlanningError(Exception):
    pass


class TemplatePlanner:
    name = "template planner (deterministic, model-free)"
    available = True

    def plan(self, spec: TaskSpec, obs: Observation, revision: int, surface: Surface) -> ActionPlan:
        steps: list[ActionStep] = []
        draft: dict[str, str] = {}
        if spec.kind == "fill_form":
            for label, value in spec.fields.items():
                node = next((n for n in obs.nodes if n.name == label and n.role in ("textbox", "combobox", "spinbutton")), None)
                if node is None:
                    raise PlanningError(f"No editable field named {label!r} is visible.")
                steps.append(ActionStep(
                    step_id=f"set-{_slug(label)}", kind=ActionKind.SET_VALUE,
                    target=Target(surface=surface, app_identity=obs.app_identity, role=node.role, name_exact=label,
                                  container_name=node.container_name or None),
                    params={"value": value},
                    preconditions=[PUniqueEnabledTarget(type="unique_enabled_target")],
                    postconditions=[PFieldValueEquals(type="field_value_equals", role=node.role, name_exact=label, value=value)],
                    expected_effect=f"Type into the draft field {label!r}; nothing is sent.",
                    explanation=f"Fill {label!r} because you asked for {label} = {value!r}.",
                ))
                draft[label] = value
            if spec.submit:
                if len(obs.records) != 1:
                    raise PlanningError("Cannot identify exactly one record to submit; pausing for guidance.")
                record_id = next(iter(obs.records))
                draft["record_id"] = record_id
                btn = next((n for n in obs.nodes if n.role == "button" and n.name == spec.submit_label), None)
                if btn is None:
                    raise PlanningError(f"No button named {spec.submit_label!r} is visible.")
                steps.append(ActionStep(
                    step_id="submit-record", kind=ActionKind.INVOKE,
                    target=Target(surface=surface, app_identity=obs.app_identity, role="button",
                                  name_exact=spec.submit_label, container_name=btn.container_name or None),
                    preconditions=[PUniqueEnabledTarget(type="unique_enabled_target"),
                                   PDraftMatchesReviewedDigest(type="draft_matches_reviewed_digest")],
                    postconditions=[PRecordStateEquals(type="record_state_equals", value="Submitted"),
                                    PRecordIdentityUnchanged(type="record_identity_unchanged")],
                    expected_effect=f"Submit record {record_id} with the reviewed values to the external system.",
                    explanation="Submitting sends the draft outside this window, so it needs your confirmation.",
                    retry_policy={"max_dispatches": 1},
                ))
        return ActionPlan(
            task_id=obs.task_id, monotonic_ns=obs.monotonic_ns, producer=self.name, trust=Trust.POLICY,
            plan_revision=revision, goal_objective=spec.request[:500], observation_id=obs.observation_id,
            steps=steps, reviewed_draft=draft,
        )


def _slug(s: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", s.lower()).strip("-")[:40]
