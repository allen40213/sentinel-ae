"""Allowlisted predicate DSL evaluated by code (never eval). Verification uses a
fresh observation captured after the receipt; an action return is never success."""

from __future__ import annotations

from dataclasses import dataclass, field

from .policy import EDITABLE_ROLES
from .contracts import (
    ActionReceipt,
    ActionStep,
    EffectStatus,
    Observation,
    PDraftMatchesReviewedDigest,
    PFieldValueEquals,
    PFocusOn,
    PNodeExists,
    PNoNodeNamed,
    PRecordIdentityUnchanged,
    PRecordStateEquals,
    PredicateResult,
    PUniqueEnabledTarget,
    SceneNode,
    Sensitivity,
    Target,
    VerificationOutcome,
    VerificationResult,
)

V = VerificationOutcome


@dataclass
class EvalContext:
    target: Target | None = None
    record_id: str | None = None
    reviewed_draft: dict[str, str] = field(default_factory=dict)
    pre_records: dict[str, str] = field(default_factory=dict)


def find_targets(obs: Observation, t: Target) -> list[SceneNode]:
    out = []
    for n in obs.nodes:
        if n.role.lower() != t.role.lower() or not n.visible:
            continue
        if t.name_exact is not None and n.name != t.name_exact:
            continue
        if t.container_name is not None and n.container_name != t.container_name:
            continue
        out.append(n)
    return out


def _field_value(obs: Observation, name: str, role: str | None = None) -> tuple[str | None, bool]:
    named = [n for n in obs.nodes if n.name == name and n.value is not None]
    # A label's text is not a field value: when an editable control carries the name, only it counts.
    if role:
        matches = [n for n in named if n.role.lower() == role.lower()]
    else:
        matches = [n for n in named if n.role.lower() in EDITABLE_ROLES] or named
    if len(matches) != 1:
        return None, False
    n = matches[0]
    if n.sensitivity == Sensitivity.PROTECTED:
        return None, False
    return n.value, True


def evaluate(p, obs: Observation, ctx: EvalContext) -> PredicateResult:  # noqa: C901
    if isinstance(p, PUniqueEnabledTarget):
        if ctx.target is None:
            return PredicateResult(predicate=p.type, outcome=V.UNKNOWN, observed="no target")
        m = find_targets(obs, ctx.target)
        ok = len(m) == 1 and m[0].enabled
        return PredicateResult(predicate=p.type, outcome=V.PASS if ok else V.FAIL, expected="1 enabled", observed=f"{len(m)} match(es)")
    if isinstance(p, PDraftMatchesReviewedDigest):
        diffs = []
        for name, expected in ctx.reviewed_draft.items():
            if name == "record_id":
                continue
            val, ok = _field_value(obs, name)
            if not ok or val != expected:
                diffs.append(f"{name}={val!r}")
        return PredicateResult(predicate=p.type, outcome=V.FAIL if diffs else V.PASS, expected="reviewed draft", observed="; ".join(diffs)[:500])
    if isinstance(p, PRecordStateEquals):
        rid = ctx.record_id if p.record == "current" else p.record
        if rid is None or rid not in obs.records:
            return PredicateResult(predicate=p.type, outcome=V.UNKNOWN, expected=p.value, observed="record not observed")
        got = obs.records[rid]
        return PredicateResult(predicate=p.type, outcome=V.PASS if got == p.value else V.FAIL, expected=p.value, observed=got)
    if isinstance(p, PRecordIdentityUnchanged):
        rid = ctx.record_id
        ok = rid is not None and rid in obs.records and (not ctx.pre_records or rid in ctx.pre_records)
        return PredicateResult(predicate=p.type, outcome=V.PASS if ok else V.FAIL, expected=str(rid), observed=",".join(sorted(obs.records))[:500])
    if isinstance(p, PFieldValueEquals):
        val, ok = _field_value(obs, p.name_exact, p.role)
        if not ok:
            return PredicateResult(predicate=p.type, outcome=V.UNKNOWN, expected=p.value, observed="field not uniquely observed")
        return PredicateResult(predicate=p.type, outcome=V.PASS if val == p.value else V.FAIL, expected=p.value, observed=val or "")
    if isinstance(p, PNodeExists):
        m = [n for n in obs.nodes if n.role.lower() == p.role.lower() and n.name == p.name_exact and n.visible]
        return PredicateResult(predicate=p.type, outcome=V.PASS if m else V.FAIL, expected=p.name_exact, observed=f"{len(m)}")
    if isinstance(p, PNoNodeNamed):
        m = [n for n in obs.nodes if n.name == p.name_exact and n.visible]
        return PredicateResult(predicate=p.type, outcome=V.FAIL if m else V.PASS, expected="absent", observed=f"{len(m)}")
    if isinstance(p, PFocusOn):
        f = obs.node(obs.focused_node) if obs.focused_node else None
        ok = f is not None and f.name == p.name_exact
        return PredicateResult(predicate=p.type, outcome=V.PASS if ok else V.FAIL, expected=p.name_exact, observed=f.name if f else "no focus")
    return PredicateResult(predicate="unsupported", outcome=V.UNKNOWN, observed="predicate type not allowlisted")


def evaluate_all(preds, obs: Observation, ctx: EvalContext) -> tuple[VerificationOutcome, list[PredicateResult]]:
    results = [evaluate(p, obs, ctx) for p in preds]
    if any(r.outcome == V.FAIL for r in results):
        return V.FAIL, results
    if any(r.outcome == V.UNKNOWN for r in results):
        return V.UNKNOWN, results
    return V.PASS, results


def verify_step(
    step: ActionStep,
    receipt: ActionReceipt,
    pre: Observation,
    post: Observation,
    ctx: EvalContext,
    commit_expected: bool,
) -> VerificationResult:
    """Independent verification from fresh evidence."""
    if post.observation_id == pre.observation_id or post.monotonic_ns < receipt.end_ns:
        return VerificationResult(
            step_id=step.step_id, new_observation_id=post.observation_id, results=[],
            outcome=V.UNKNOWN, next_transition="PAUSED",
            forbidden_effects=["verification requires an observation captured after dispatch"],
        )
    ctx.pre_records = dict(pre.records)
    outcome, results = evaluate_all(step.postconditions, post, ctx)
    if not step.postconditions:
        outcome = V.UNKNOWN  # no predicate: cannot claim completion
    forbidden = []
    if not commit_expected:
        for rid, state in post.records.items():
            if pre.records.get(rid) != state:
                forbidden.append(f"record {rid} changed {pre.records.get(rid)!r} -> {state!r} during a non-commit step")
        if any(rid not in post.records for rid in pre.records):
            forbidden.append("a record disappeared during a non-commit step")
    if forbidden:
        outcome = V.FAIL
    if receipt.effect == EffectStatus.UNKNOWN and outcome != V.PASS:
        outcome = V.UNKNOWN  # cannot tell whether the write happened: reconcile, never retry
    if receipt.result in ("transport_failure", "rejected") and receipt.effect == EffectStatus.KNOWN_FAILED:
        outcome = V.FAIL if outcome != V.PASS else outcome
    nxt = {V.PASS: "OBSERVING", V.FAIL: "RECOVERING", V.UNKNOWN: "PAUSED"}[outcome]
    if forbidden:
        nxt = "PAUSED"
    return VerificationResult(
        step_id=step.step_id, new_observation_id=post.observation_id, results=results,
        outcome=outcome, forbidden_effects=forbidden, next_transition=nxt,
    )
