"""Coordinator: observe -> plan -> validate -> execute one step -> verify.

Synchronous and step-wise so the UI worker thread, the CLI and tests drive it the
same way. Stop/pause go straight to the broker's StopController from any thread.
"""

from __future__ import annotations

import threading
import time
from dataclasses import dataclass, field
from typing import Any, Callable

from .adapters.base import SurfaceAdapter
from .broker import ActionBroker, Authorization, Executor
from .clock import SYSTEM_CLOCK, Clock
from .contracts import (
    ActionKind,
    ActionPlan,
    ApprovalChallenge,
    ApprovalDecision,
    Observation,
    VerificationOutcome,
    new_id,
)
from .journal import ActionJournal
from .planner import PlanningError, TaskSpec, TemplatePlanner
from .scene import describe
from .state_machine import TaskState as S
from .state_machine import TaskStateMachine
from .verifier import EvalContext, evaluate_all, verify_step

MAX_RECOVERY_PER_STEP = 2
MAX_REPLANS = 3
MAX_LOOP = 200
VERIFY_SETTLE_ATTEMPTS = 4
VERIFY_SETTLE_S = 0.25


@dataclass
class StepRecord:
    step_id: str
    description: str
    status: str = "pending"  # pending | verified | failed | unknown | awaiting | blocked
    note: str = ""


@dataclass
class TaskRunner:
    broker: ActionBroker
    adapter: SurfaceAdapter
    planner: Any = field(default_factory=TemplatePlanner)
    clock: Clock = SYSTEM_CLOCK
    on_event: Callable[[str, dict], None] | None = None
    vault: Any = None
    scope_app: str = ""

    def __post_init__(self) -> None:
        self.sm = TaskStateMachine()
        self.executor = Executor(self.broker)
        self.task_id = ""
        self.spec: TaskSpec | None = None
        self.plan: ActionPlan | None = None
        self.index = 0
        self.obs: Observation | None = None
        self.challenge: ApprovalChallenge | None = None
        self.approval_id: str | None = None
        self.lease_token: str | None = None
        self.steps: list[StepRecord] = []
        self.recoveries: dict[str, int] = {}
        self.replans = 0
        self.message = ""
        self.summary: list[str] = []
        self._run_lock = threading.Lock()
        if self.adapter not in self.broker.stop.adapters:
            self.broker.stop.adapters.append(self.adapter)
        self.broker.stop.listeners.append(self._on_stop)

    @property
    def journal(self) -> ActionJournal:
        return self.broker.journal

    @property
    def state(self) -> S:
        return self.sm.state

    # ------------------------------------------------------------ events
    def _emit(self, kind: str, **payload: Any) -> None:
        if self.on_event:
            self.on_event(kind, payload)

    def _set(self, st: S, reason: str = "") -> None:
        if self.sm.state == st:
            return
        self.sm.to(st, reason)
        if reason:
            self.message = reason
        self.journal.save_task(self.task_id, st.value, {"request": self.spec.request if self.spec else "", "index": self.index})
        self._emit("state", state=st.value, reason=reason)
        if st == S.COMPLETED:
            self._release_lease()
        if st in (S.PAUSED, S.COMPLETED, S.AWAITING_CONFIRMATION):
            self.checkpoint()

    def _pause(self, reason: str) -> S:
        if self.sm.state != S.PAUSED:
            if self.sm.can(S.PAUSED):
                self._set(S.PAUSED, reason)
            else:
                self.message = reason
        self._release_lease()
        return self.sm.state

    def _on_stop(self, reason: str) -> None:
        if self.sm.state in (S.PAUSED, S.IDLE, S.COMPLETED):
            return
        try:
            self.sm.stop(reason)
            self.message = f"Stopped: {reason}. Nothing further will be sent. Resume re-inspects the screen first."
            self.journal.save_task(self.task_id, self.sm.state.value, {"stopped": reason})
            self._emit("state", state=self.sm.state.value, reason=self.message)
        except Exception:
            pass
        self.challenge = None
        self.approval_id = None

    def _release_lease(self) -> None:
        if self.lease_token:
            self.broker.lease.release(self.lease_token)
            self.lease_token = None

    # ------------------------------------------------------------ public API
    def start(self, spec: TaskSpec) -> S:
        if self.sm.state not in (S.IDLE, S.COMPLETED, S.PAUSED):
            raise RuntimeError("a task is already active")
        if self.sm.state != S.IDLE:
            self.sm.to(S.IDLE)
        self._release_lease()  # a previous paused task gives up the writer lease
        self.broker.stop.clear_for_resume()
        getattr(self.adapter, "reset_cancel", lambda: None)()
        self.task_id = new_id("task")
        self.spec, self.plan, self.index = spec, None, 0
        self.steps, self.recoveries, self.replans, self.summary = [], {}, 0, []
        self.challenge = self.approval_id = None
        self.lease_token = self.broker.lease.acquire(f"task:{self.task_id}")
        self._set(S.OBSERVING, "Inspecting the authorized window.")
        return self.run()

    def run(self) -> S:
        with self._run_lock:
            for _ in range(MAX_LOOP):
                if self.broker.stop.stopped and self.sm.state not in (S.PAUSED, S.IDLE, S.COMPLETED):
                    self._on_stop(self.broker.stop.reason or "stop")
                st = self.sm.state
                if st in (S.PAUSED, S.COMPLETED, S.AWAITING_CONFIRMATION, S.IDLE):
                    return st
                if st == S.OBSERVING:
                    self._observe()
                    if self.sm.state != S.OBSERVING:
                        continue
                    if self.plan is None:
                        self._set(S.PLANNING, "Planning the next steps.")
                        if not self._plan():
                            continue
                    self._set(S.VALIDATING)
                elif st in (S.VALIDATING, S.REVALIDATING):
                    self._validate_and_execute()
                else:
                    return self._pause(f"Unexpected state {st.value}.")
            return self._pause("Loop budget exhausted; pausing for safety.")

    def decide(self, approved: bool, modality: str = "keyboard") -> S:
        if self.sm.state != S.AWAITING_CONFIRMATION or self.challenge is None:
            return self.sm.state
        ch = self.challenge
        ok = self.broker.decide(ApprovalDecision(challenge_id=ch.challenge_id, nonce=ch.nonce, approved=approved, modality=modality))
        self.challenge = None
        if not ok:
            return self._pause("That confirmation expired or no longer matches. Review again after resuming.")
        if not approved:
            self._mark_current("blocked", "You cancelled this step.")
            return self._pause("You cancelled the action. Nothing was sent.")
        self.approval_id = ch.challenge_id
        self._set(S.REVALIDATING, "Re-checking the screen against what you approved.")
        self._observe()
        return self.run()

    def pause(self, reason: str = "paused by you") -> None:
        self.broker.stop.stop(reason)

    def stop(self, reason: str = "emergency stop") -> int:
        return self.broker.stop.stop(reason)

    def resume(self) -> S:
        if self.sm.state != S.PAUSED or self.spec is None:
            return self.sm.state
        self.broker.stop.clear_for_resume()
        getattr(self.adapter, "reset_cancel", lambda: None)()
        self.lease_token = self.broker.lease.acquire(f"task:{self.task_id}")
        self.challenge = self.approval_id = None
        self._set(S.OBSERVING, "Resuming: re-inspecting live state first.")
        self._observe()
        if self.sm.state != S.OBSERVING:
            return self.sm.state
        if not self._reconcile_unknown():
            return self.sm.state
        return self.run()

    def confirm_not_applied(self) -> bool:
        """User asserts, after checking the record, that an unknown write did not apply."""
        changed = False
        for i in self.journal.unknown_intents(self.task_id):
            self.journal.resolve_unknown(i.ticket_id, False, "user confirmed the change was not applied", user_confirmed=True)
            changed = True
        return changed

    # ------------------------------------------------------------ internals
    def _observe(self) -> None:
        try:
            self.obs = self.adapter.observe(self.task_id)
        except PermissionError as e:
            self._pause(f"Permission unavailable: {e}")
            return
        except Exception as e:
            self._pause(f"Could not inspect the window: {e}")
            return
        self.summary = describe(self.obs)
        self._emit("observation", observation=self.obs, summary=self.summary)

    def _plan(self) -> bool:
        assert self.spec and self.obs
        try:
            self.plan = self.planner.plan(self.spec, self.obs, self.replans, self.adapter.surface)
        except PlanningError as e:
            self._pause(str(e))
            return False
        self.steps = [StepRecord(s.step_id, s.explanation or s.expected_effect) for s in self.plan.steps]
        self.index = 0
        self._emit("plan", plan=self.plan, steps=self.steps)
        return True

    def _mark_current(self, status: str, note: str = "") -> None:
        if self.plan and self.index < len(self.steps):
            self.steps[self.index].status = status
            self.steps[self.index].note = note
            self._emit("step", index=self.index, record=self.steps[self.index])

    def _validate_and_execute(self) -> None:
        assert self.plan is not None and self.obs is not None and self.spec is not None
        if self.index >= len(self.plan.steps):
            if self.spec.kind == "describe" or all(s.status == "verified" for s in self.steps):
                self._set(S.COMPLETED, "Done. Every step was verified on the screen." if self.steps else "Description ready.")
            else:
                self._pause("Not every step could be verified.")
            return
        step = self.plan.steps[self.index]
        auth: Authorization = self.broker.authorize(
            self.plan, step, self.obs, scope_app=self.scope_app or getattr(self.adapter, "scope_app", ""),
            lease_token=self.lease_token, approval_id=self.approval_id,
            idempotent=step.kind in (ActionKind.SET_VALUE, ActionKind.FOCUS, ActionKind.READ),
        )
        self._emit("authorization", decision=auth.decision, reason=auth.reason, risk=auth.risk.value if auth.risk else None)
        if auth.decision == "need_approval":
            self.challenge = auth.challenge
            self._mark_current("awaiting", "Waiting for your confirmation.")
            self._set(S.AWAITING_CONFIRMATION, "Confirmation needed: " + auth.reason)
            self._emit("challenge", challenge=auth.challenge)
            return
        if auth.decision in ("block", "handoff"):
            self._mark_current("blocked", auth.reason)
            self._pause(("Your turn: " if auth.decision == "handoff" else "Blocked: ") + auth.reason)
            return
        self.approval_id = None
        self._set(S.EXECUTING, f"Doing: {step.explanation or step.expected_effect}")
        pre = self.obs
        receipt = self.executor.execute(auth, step, self.adapter)
        self._emit("receipt", receipt=receipt)
        if receipt.result == "rejected" and self.broker.stop.stopped:
            self._on_stop(self.broker.stop.reason)
            return
        self._set(S.VERIFYING, "Checking the result on screen.")
        self._observe()
        if self.sm.state != S.VERIFYING:
            return
        assert self.obs is not None
        ctx = EvalContext(target=step.target, record_id=self.plan.reviewed_draft.get("record_id"), reviewed_draft=self.plan.reviewed_draft)
        commit_expected = step.step_id == "submit-record"
        vr = verify_step(step, receipt, pre, self.obs, ctx, commit_expected)
        for _ in range(VERIFY_SETTLE_ATTEMPTS):  # bounded wait for an asynchronous UI update
            if vr.outcome == VerificationOutcome.PASS or vr.forbidden_effects:
                break
            time.sleep(VERIFY_SETTLE_S)
            self._observe()
            if self.sm.state != S.VERIFYING:
                return
            vr = verify_step(step, receipt, pre, self.obs, ctx, commit_expected)
        self._emit("verification", result=vr)
        self.journal.audit("verify", {"step": step.step_id, "outcome": vr.outcome.value, "forbidden": vr.forbidden_effects})
        if vr.outcome == VerificationOutcome.PASS:
            self._mark_current("verified", "Confirmed on screen.")
            self.index += 1
            self._set(S.OBSERVING)
        elif vr.outcome == VerificationOutcome.UNKNOWN or vr.forbidden_effects:
            why = "; ".join(vr.forbidden_effects) or "The result could not be confirmed. It will not be retried automatically; check the record."
            self._mark_current("unknown", why)
            self._pause(why)
        elif not (step.kind in (ActionKind.SET_VALUE, ActionKind.FOCUS, ActionKind.READ)):
            why = "The expected result is not on screen. This write is not repeated automatically; check the record."
            self._mark_current("unknown", why)
            self._pause(why)
        else:
            n = self.recoveries.get(step.step_id, 0) + 1
            self.recoveries[step.step_id] = n
            self._mark_current("failed", f"Postcondition failed (attempt {n}).")
            self._set(S.RECOVERING, "The result did not match; recovering safely.")
            if n > MAX_RECOVERY_PER_STEP or self.replans >= MAX_REPLANS:
                self._pause("Recovery budget exhausted; pausing for guidance.")
                return
            self.replans += 1
            self.plan = None
            self._set(S.OBSERVING, "Re-inspecting before a bounded retry.")

    def _reconcile_unknown(self) -> bool:
        """After resume/restart: resolve unknown writes by observation only."""
        unknown = self.journal.unknown_intents(self.task_id)
        if not unknown or self.plan is None or self.obs is None:
            return True
        by_step = {s.step_id: s for s in self.plan.steps}
        for i in unknown:
            step = by_step.get(i.step_id)
            if step is None:
                continue
            ctx = EvalContext(target=step.target, record_id=self.plan.reviewed_draft.get("record_id"), reviewed_draft=self.plan.reviewed_draft)
            outcome, _ = evaluate_all(step.postconditions, self.obs, ctx)
            if outcome == VerificationOutcome.PASS:
                self.journal.resolve_unknown(i.ticket_id, True, "postconditions observed after resume")
                idx = self.plan.steps.index(step)
                self.steps[idx].status = "verified"
                self.steps[idx].note = "Confirmed on screen after reconciliation."
                if self.index == idx:
                    self.index += 1
            else:
                self._pause(
                    f"Step {step.step_id!r} has an unknown outcome and the screen does not show it applied. "
                    "It will not be resent. Check the record; if you confirm it was not applied, choose 'Confirm not applied'."
                )
                return False
        return True

    def checkpoint(self) -> None:
        if self.vault is None or self.spec is None:
            return
        try:
            self.vault.save_checkpoint(
                task_id=self.task_id, goal=self.spec.request, state=self.sm.state.value,
                completed=[s.step_id for s in self.steps if s.status == "verified"],
                unresolved=[f"{s.step_id}: {s.note}" for s in self.steps if s.status in ("unknown", "blocked", "failed", "awaiting")],
                next_step=self.steps[self.index].description if self.plan and self.index < len(self.steps) else "",
                app=self.obs.app_identity if self.obs else "",
            )
        except Exception as e:  # persistence failure must not hide task state
            self._emit("warning", message=f"checkpoint not saved: {e}")
