"""Model-free policy and action broker, execution lease, emergency stop, executor.

Only `ActionBroker.authorize` can produce a DispatchTicket. Tickets are short-lived,
single-use, bound to the current lease epoch, and HMAC-signed so that adapters and
native helpers verify them independently (`TicketVerifier`). Stop revokes the
lease epoch without taking any lock held by a dispatch and without any model.
"""

from __future__ import annotations

import hashlib
import hmac
import secrets
import threading
from dataclasses import dataclass, field
from typing import TYPE_CHECKING, Callable, Literal

from .clock import SYSTEM_CLOCK, Clock
from .contracts import (
    ActionKind,
    ActionPlan,
    ActionReceipt,
    ActionStep,
    ApplicationRecipe,
    ApprovalChallenge,
    ApprovalDecision,
    CapabilityStatus,
    DispatchTicket,
    EffectStatus,
    Observation,
    RiskClass,
    SceneNode,
    Surface,
    canonical_digest,
    new_id,
)
from .journal import DISPATCHED, KNOWN_FAILED, KNOWN_OK, UNKNOWN, ActionJournal
from .policy import ALLOWED_KEYS, classify
from .verifier import EvalContext, evaluate_all, find_targets

if TYPE_CHECKING:  # pragma: no cover
    from .adapters.base import SurfaceAdapter

MS = 1_000_000


@dataclass
class BrokerConfig:
    approval_ttl_ms: int = 60_000
    ticket_ttl_ms: int = 2_000
    max_observation_age_ms: int = 2_000
    max_frame_age_ms: int = 250
    competing_target_radius: float = 24.0
    draft_requires_approval: bool = False


class LeaseError(Exception):
    pass


class ExecutionLease:
    """One serialized writer across browser and native surfaces."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self.holder: str | None = None
        self.token: str | None = None
        self.epoch = 0

    def acquire(self, holder: str) -> str:
        with self._lock:
            if self.holder is not None and self.holder != holder:
                raise LeaseError(f"lease held by {self.holder}")
            if self.holder == holder and self.token:
                return self.token
            self.holder, self.token = holder, secrets.token_hex(16)
            self.epoch += 1
            return self.token

    def release(self, token: str) -> None:
        with self._lock:
            if token == self.token:
                self.holder = self.token = None
                self.epoch += 1

    def revoke(self) -> None:
        """Stop path: invalidates every outstanding ticket immediately."""
        with self._lock:
            self.holder = self.token = None
            self.epoch += 1

    def is_current(self, token: str, epoch: int) -> bool:
        with self._lock:
            return token is not None and token == self.token and epoch == self.epoch


def ticket_mac_input(t: DispatchTicket | dict) -> str:
    """Language-neutral MAC input shared with the Swift/C++/Python helpers."""
    d = t.model_dump() if isinstance(t, DispatchTicket) else dict(t)
    return "|".join(str(x) for x in (
        d["ticket_id"], d["task_id"], d["step_id"], d["digest"], d["lease_token"],
        d["lease_epoch"], d["issued_ns"], d["expires_ns"], int(bool(d["idempotent"])),
    ))


def ticket_mac(key: bytes, t: DispatchTicket | dict) -> str:
    return hmac.new(key, ticket_mac_input(t).encode(), hashlib.sha256).hexdigest()


class TicketVerifier:
    """Independent check used by adapters/helpers: MAC, expiry, lease, single use."""

    def __init__(self, key: bytes, lease: ExecutionLease | None, clock: Clock = SYSTEM_CLOCK) -> None:
        self._key = key
        self._lease = lease
        self._clock = clock
        self._used: set[str] = set()
        self._lock = threading.Lock()

    def verify_and_consume(self, t: DispatchTicket) -> None:
        if not hmac.compare_digest(ticket_mac(self._key, t), t.mac):
            raise PermissionError("ticket MAC invalid")
        if self._clock.monotonic_ns() > t.expires_ns:
            raise PermissionError("ticket expired")
        if self._lease is not None and not self._lease.is_current(t.lease_token, t.lease_epoch):
            raise PermissionError("lease revoked or superseded")
        with self._lock:
            if t.ticket_id in self._used:
                raise PermissionError("ticket already used")
            self._used.add(t.ticket_id)


@dataclass
class Authorization:
    decision: Literal["allow", "need_approval", "block", "handoff"]
    reason: str
    risk: RiskClass | None = None
    ticket: DispatchTicket | None = None
    challenge: ApprovalChallenge | None = None
    node: SceneNode | None = None


@dataclass
class _Approval:
    challenge: ApprovalChallenge
    approved: bool = False
    used: bool = False


def effect_key(task_id: str, step: ActionStep, node: SceneNode | None) -> str:
    return canonical_digest({
        "task": task_id, "kind": step.kind.value, "params": step.params,
        "target": [step.target.app_identity, step.target.role, step.target.name_exact, step.target.container_name],
        "node": [node.role, node.name, node.container_name] if node else None,
    })


class StopController:
    """Emergency stop. Never calls a model; never waits on the dispatch mutex."""

    def __init__(self, lease: ExecutionLease, clock: Clock = SYSTEM_CLOCK) -> None:
        self.lease = lease
        self.clock = clock
        self._stopped = threading.Event()
        self.adapters: list["SurfaceAdapter"] = []
        self.listeners: list[Callable[[str], None]] = []
        self.last_latency_ns: int | None = None
        self.release_errors: list[str] = []
        self.reason = ""

    @property
    def stopped(self) -> bool:
        return self._stopped.is_set()

    def stop(self, reason: str = "user stop") -> int:
        t0 = self.clock.monotonic_ns()
        self._stopped.set()
        self.reason = reason
        self.lease.revoke()  # new input blocked from here
        blocked_ns = self.clock.monotonic_ns() - t0
        self.release_errors = []
        for a in list(self.adapters):
            try:
                a.cancel()
                a.release_all_input()
            except Exception as e:  # report, keep going
                self.release_errors.append(f"{a.name}: {e}")
        self.last_latency_ns = blocked_ns
        for fn in list(self.listeners):
            try:
                fn(reason)
            except Exception:
                pass
        return blocked_ns

    def clear_for_resume(self) -> None:
        self._stopped.clear()
        self.reason = ""


class ActionBroker:
    def __init__(
        self,
        journal: ActionJournal,
        clock: Clock = SYSTEM_CLOCK,
        config: BrokerConfig | None = None,
        key: bytes | None = None,
    ) -> None:
        self.journal = journal
        self.clock = clock
        self.config = config or BrokerConfig()
        self.lease = ExecutionLease()
        self.stop = StopController(self.lease, clock)
        self.key = key or secrets.token_bytes(32)
        self._approvals: dict[str, _Approval] = {}
        self._issued: dict[str, DispatchTicket] = {}
        self._redeemed: set[str] = set()
        self._lock = threading.Lock()
        self._dispatch_mutex = threading.Lock()
        self.stop.listeners.append(lambda _r: self.cancel_all_challenges())
        self.recipes: dict[str, ApplicationRecipe] = {}

    def verifier(self) -> TicketVerifier:
        return TicketVerifier(self.key, self.lease, self.clock)

    def cancel_all_challenges(self) -> None:
        with self._lock:
            self._approvals.clear()
            self._issued.clear()

    # ------------------------------------------------------------ resolution
    def resolve(self, step: ActionStep, obs: Observation) -> tuple[SceneNode | None, str]:
        if step.kind == ActionKind.COORDINATE_CLICK:
            if step.target.point is None:
                return None, "Coordinate action without a point."
            if not obs.transform_known:
                return None, "Coordinate mapping for this surface is unknown; use a semantic action or guide me."
            px, py = step.target.point
            hits = [n for n in obs.nodes if n.bounds and n.visible and n.bounds.contains(px, py) and n.actions]
            if len(hits) != 1:
                return None, f"{len(hits)} actionable elements at that point; refusing an ambiguous click."
            hit = hits[0]
            r = self.config.competing_target_radius
            near = [
                n for n in obs.nodes
                if n is not hit and n.bounds and n.actions and n.visible
                and abs(n.bounds.cx - px) < r + n.bounds.w / 2 and abs(n.bounds.cy - py) < r + n.bounds.h / 2
            ]
            if near:
                return None, "A competing control is too close to the click point."
            if step.target.name_exact is not None and hit.name != step.target.name_exact:
                return None, "The element at the point no longer matches the grounded target."
            return hit, ""
        matches = find_targets(obs, step.target)
        if not matches:
            return None, f"No visible {step.target.role} named {step.target.name_exact!r} was found."
        if len(matches) > 1:
            return None, f"{len(matches)} controls match; the target is ambiguous."
        if not matches[0].enabled:
            return None, f"{step.target.name_exact!r} is disabled."
        return matches[0], ""

    def approval_digest(self, plan: ActionPlan, step: ActionStep, node: SceneNode, obs: Observation) -> str:
        return canonical_digest({
            "task": plan.task_id, "plan_revision": plan.plan_revision, "step": step.model_dump(mode="json"),
            "target": [node.role, node.name, node.container_name, obs.app_identity],
            "material": obs.material_digest(), "draft": plan.reviewed_draft,
        })

    # ------------------------------------------------------------ authorize
    def authorize(
        self,
        plan: ActionPlan,
        step: ActionStep,
        obs: Observation,
        *,
        scope_app: str,
        lease_token: str | None,
        approval_id: str | None = None,
        idempotent: bool = False,
    ) -> Authorization:
        now = self.clock.monotonic_ns()
        cfg = self.config
        if self.stop.stopped:
            return Authorization("block", "Stopped. Resume to re-inspect before any action.")
        if lease_token is None or not self.lease.is_current(lease_token, self.lease.epoch):
            return Authorization("block", "No current execution lease.")
        if obs.task_id != plan.task_id:
            return Authorization("block", "Observation belongs to another task.")
        if step not in plan.steps:
            return Authorization("block", "Step is not part of the current plan revision.")
        if step.target.app_identity != obs.app_identity or obs.app_identity != scope_app:
            return Authorization("block", f"Target app {step.target.app_identity!r} is outside the authorized scope {scope_app!r}.")
        if now - obs.monotonic_ns > cfg.max_observation_age_ms * MS:
            return Authorization("block", "Observation is stale; re-inspecting is required.")
        if obs.permission.input != CapabilityStatus.SUPPORTED and step.kind != ActionKind.READ:
            return Authorization("block", f"Input permission is {obs.permission.input.value}.")
        if step.kind == ActionKind.COORDINATE_CLICK:
            if obs.frame_monotonic_ns is None or now - obs.frame_monotonic_ns > cfg.max_frame_age_ms * MS:
                return Authorization("block", "Coordinate actions need a frame captured within 250 ms.")
        err = self._validate_params(step)
        if err:
            return Authorization("block", err)
        node, why = self.resolve(step, obs)
        if node is None:
            return Authorization("block", why)
        if (
            step.kind == ActionKind.KEY
            and step.target.surface == Surface.NATIVE
            and obs.focused_node != node.node_id
        ):
            # Native key events go to whatever has OS focus. After the user reads
            # Sentinel's confirmation, that may be Sentinel itself (ADR 0005), so a
            # key is only sent once a fresh observation shows the target focused.
            return Authorization("block", "Keyboard focus is not on the target; focus it first, then re-inspect.", node=node)
        ctx = EvalContext(target=step.target, record_id=plan.reviewed_draft.get("record_id"), reviewed_draft=plan.reviewed_draft)
        outcome, results = evaluate_all(step.preconditions, obs, ctx)
        if outcome.value != "pass":
            detail = "; ".join(f"{r.predicate}: {r.observed}" for r in results if r.outcome.value != "pass")
            return Authorization("block", f"Precondition not met ({detail}).", node=node)

        recipe = self.recipes.get(obs.app_identity)
        risk, risk_reason = classify(step, node, recipe)
        if risk == RiskClass.CREDENTIAL:
            return Authorization("handoff", risk_reason + " Complete it yourself, then resume.", risk, node=node)
        if risk == RiskClass.UNKNOWN:
            return Authorization("block", risk_reason + " Paused for guidance.", risk, node=node)
        ekey = effect_key(plan.task_id, step, node)
        dup = self.journal.duplicate_block_reason(ekey, idempotent, step.retry_policy.max_dispatches)
        if dup:
            return Authorization("block", dup, risk, node=node)

        needs_approval = risk == RiskClass.EXTERNAL_COMMIT or (
            risk == RiskClass.REVERSIBLE_DRAFT and cfg.draft_requires_approval
        )
        if needs_approval:
            digest = self.approval_digest(plan, step, node, obs)
            with self._lock:
                appr = self._approvals.get(approval_id or "")
                if appr is None or not appr.approved:
                    if appr is not None and not appr.approved:
                        return Authorization("need_approval", "Waiting for your decision.", risk, challenge=appr.challenge, node=node)
                    ch = self._new_challenge(plan, step, node, obs, digest, risk_reason, now)
                    return Authorization("need_approval", risk_reason, risk, challenge=ch, node=node)
                if appr.used:
                    return Authorization("block", "That approval was already used.", risk, node=node)
                if now > appr.challenge.expires_ns:
                    del self._approvals[appr.challenge.challenge_id]
                    ch = self._new_challenge(plan, step, node, obs, digest, "Approval expired. " + risk_reason, now)
                    return Authorization("need_approval", "Approval expired; please review again.", risk, challenge=ch, node=node)
                if not hmac.compare_digest(appr.challenge.digest, digest):
                    del self._approvals[appr.challenge.challenge_id]
                    ch = self._new_challenge(plan, step, node, obs, digest, "The action, target, values or record changed after approval.", now)
                    return Authorization("need_approval", "Changed since approval; please review the new details.", risk, challenge=ch, node=node)
                appr.used = True
        ticket = self._issue(plan.task_id, step, node, lease_token, idempotent, now, ekey)
        return Authorization("allow", risk_reason, risk, ticket=ticket, node=node)

    def _validate_params(self, step: ActionStep) -> str | None:
        allowed = {
            ActionKind.READ: set(), ActionKind.FOCUS: set(), ActionKind.INVOKE: set(),
            ActionKind.COORDINATE_CLICK: set(), ActionKind.SET_VALUE: {"value"}, ActionKind.KEY: {"key"},
        }[step.kind]
        extra = set(step.params) - allowed
        if extra:
            return f"Unexpected parameters {sorted(extra)} for {step.kind.value}."
        if step.kind == ActionKind.SET_VALUE and "value" not in step.params:
            return "set_value requires a value."
        if step.kind == ActionKind.KEY and step.params.get("key") not in ALLOWED_KEYS:
            return f"Key {step.params.get('key')!r} is not allowlisted."
        return None

    def _new_challenge(self, plan, step, node, obs, digest, reason, now) -> ApprovalChallenge:
        ch = ApprovalChallenge(
            challenge_id=new_id("appr"), task_id=plan.task_id, plan_revision=plan.plan_revision,
            step_id=step.step_id, digest=digest, nonce=secrets.token_hex(16), issued_ns=now,
            expires_ns=now + self.config.approval_ttl_ms * MS,
            action_summary=f"{step.kind.value.replace('_', ' ')} '{node.name}'",
            target_summary=f"{node.role} '{node.name}' in '{node.container_name or obs.app_identity}'",
            record_summary=", ".join(f"{k}: {v}" for k, v in sorted(obs.records.items()))[:500] or "no record observed",
            reviewed_values={k: v for k, v in plan.reviewed_draft.items()},
            consequence=(step.expected_effect or reason)[:500],
        )
        self._approvals[ch.challenge_id] = _Approval(ch)
        self.journal.audit("approval_requested", {"challenge": ch.challenge_id, "step": step.step_id, "digest": digest})
        return ch

    def decide(self, d: ApprovalDecision) -> bool:
        """Record an explicit user decision. No response or timeout is ever approval."""
        now = self.clock.monotonic_ns()
        with self._lock:
            appr = self._approvals.get(d.challenge_id)
            if appr is None or not hmac.compare_digest(appr.challenge.nonce, d.nonce):
                return False
            if now > appr.challenge.expires_ns or appr.used:
                self._approvals.pop(d.challenge_id, None)
                return False
            if not d.approved:
                self._approvals.pop(d.challenge_id, None)
                self.journal.audit("approval_declined", {"challenge": d.challenge_id})
                return True
            appr.approved = True
        self.journal.audit("approval_granted", {"challenge": d.challenge_id, "modality": d.modality})
        return True

    def _issue(self, task_id, step, node, lease_token, idempotent, now, ekey) -> DispatchTicket:
        t = DispatchTicket(
            ticket_id=new_id("tkt"), task_id=task_id, step_id=step.step_id, digest=ekey,
            lease_token=lease_token, lease_epoch=self.lease.epoch, issued_ns=now,
            expires_ns=now + self.config.ticket_ttl_ms * MS, idempotent=idempotent, mac="0" * 64,
        )
        t.mac = ticket_mac(self.key, t)
        with self._lock:
            self._issued[t.ticket_id] = t
        return t

    def redeem(self, t: DispatchTicket) -> None:
        now = self.clock.monotonic_ns()
        if self.stop.stopped:
            raise PermissionError("stopped")
        with self._lock:
            if self._issued.get(t.ticket_id) != t:
                raise PermissionError("unknown or revoked ticket")
            if t.ticket_id in self._redeemed:
                raise PermissionError("ticket already redeemed")
            if now > t.expires_ns:
                raise PermissionError("ticket expired")
            if not self.lease.is_current(t.lease_token, t.lease_epoch):
                raise PermissionError("lease no longer current")
            self._redeemed.add(t.ticket_id)
            del self._issued[t.ticket_id]


class DispatchRejected(Exception):
    """Adapter refused before any effect occurred (known not applied)."""


class DispatchTimeout(Exception):
    """Adapter could not confirm completion: effect unknown."""


@dataclass
class Executor:
    broker: ActionBroker
    on_receipt: list[Callable[[ActionReceipt], None]] = field(default_factory=list)

    def execute(self, auth: Authorization, step: ActionStep, adapter: "SurfaceAdapter") -> ActionReceipt:
        assert auth.decision == "allow" and auth.ticket is not None and auth.node is not None
        t = auth.ticket
        b = self.broker
        with b._dispatch_mutex:
            b.journal.record_intent(t.ticket_id, t.task_id, t.step_id, t.digest, t.idempotent)
            start = b.clock.monotonic_ns()
            try:
                b.redeem(t)
            except PermissionError as e:
                b.journal.set_status(t.ticket_id, "abandoned", str(e))
                return ActionReceipt(ticket_id=t.ticket_id, backend=adapter.name, resolved_target=auth.node.node_id,
                                     start_ns=start, end_ns=b.clock.monotonic_ns(), result="rejected",
                                     effect=EffectStatus.KNOWN_FAILED, detail=str(e))
            b.journal.set_status(t.ticket_id, DISPATCHED)
            try:
                receipt = adapter.dispatch(t, step, auth.node)
            except DispatchRejected as e:
                receipt = ActionReceipt(ticket_id=t.ticket_id, backend=adapter.name, resolved_target=auth.node.node_id,
                                        start_ns=start, end_ns=b.clock.monotonic_ns(), result="rejected",
                                        effect=EffectStatus.KNOWN_FAILED, detail=str(e)[:500])
            except DispatchTimeout as e:
                receipt = ActionReceipt(ticket_id=t.ticket_id, backend=adapter.name, resolved_target=auth.node.node_id,
                                        start_ns=start, end_ns=b.clock.monotonic_ns(), result="timeout",
                                        effect=EffectStatus.UNKNOWN, detail=str(e)[:500])
            except Exception as e:  # transport failure mid-dispatch: outcome unknown
                receipt = ActionReceipt(ticket_id=t.ticket_id, backend=adapter.name, resolved_target=auth.node.node_id,
                                        start_ns=start, end_ns=b.clock.monotonic_ns(), result="transport_failure",
                                        effect=EffectStatus.UNKNOWN if not t.idempotent else EffectStatus.KNOWN_FAILED,
                                        detail=f"{type(e).__name__}: {e}"[:500])
            status = {EffectStatus.KNOWN_OK: KNOWN_OK, EffectStatus.KNOWN_FAILED: KNOWN_FAILED, EffectStatus.UNKNOWN: UNKNOWN}[receipt.effect]
            b.journal.set_status(t.ticket_id, status, receipt.detail)
            b.journal.audit("dispatch", {"ticket": t.ticket_id, "step": t.step_id, "result": receipt.result, "effect": receipt.effect.value})
        for fn in self.on_receipt:
            fn(receipt)
        return receipt
