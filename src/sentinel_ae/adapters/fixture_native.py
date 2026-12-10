"""Synthetic native timesheet fixture with a fake external service.

FIXTURE ONLY: exercises broker/coordinator/verifier invariants deterministically on any
host. It is not platform support and never touches the real desktop.
"""

from __future__ import annotations

import threading
from dataclasses import dataclass, field

from ..broker import DispatchRejected, DispatchTimeout, TicketVerifier
from ..clock import SYSTEM_CLOCK, Clock
from ..contracts import (
    ActionKind,
    ActionReceipt,
    ActionStep,
    CapabilityName as C,
    CapabilityReport,
    CapabilityStatus as St,
    DispatchTicket,
    EffectStatus,
    NodeSource,
    Observation,
    PermissionState,
    Rect,
    SceneNode,
    Sensitivity,
    Surface,
    Trust,
)
from ..records import probe_records
from ..scene import compute_edges
from .base import SurfaceAdapter, cap

APP_ID = "fixture.native.timesheet"
DISPLAY = "fixture-display-1"


@dataclass
class FakeExternalService:
    """Stands in for an employer system. Modes simulate uncertain writes."""

    records: dict[str, str] = field(default_factory=lambda: {"TE-1001": "Draft"})
    submissions: list[tuple[str, dict]] = field(default_factory=list)
    mode: str = "normal"  # normal | timeout_before_commit | timeout_after_commit | reject

    def submit(self, record_id: str, payload: dict) -> None:
        if self.mode == "reject":
            raise DispatchRejected("service rejected the request before applying it")
        if self.mode == "timeout_before_commit":
            raise DispatchTimeout("no response from service")
        self.submissions.append((record_id, dict(payload)))
        self.records[record_id] = "Submitted"
        if self.mode == "timeout_after_commit":
            raise DispatchTimeout("response lost after the service applied the change")


@dataclass
class _Widget:
    wid: str
    role: str
    name: str
    rect: tuple[float, float, float, float]
    value: str | None = None
    enabled: bool = True
    sensitivity: Sensitivity = Sensitivity.NORMAL
    actions: tuple[str, ...] = ()
    container: str = "Friday time entry"


class SyntheticNativeFixture(SurfaceAdapter):
    name = "fixture-native"
    surface = Surface.NATIVE
    is_fixture = True
    scope_app = APP_ID

    def __init__(self, verifier: TicketVerifier, clock: Clock = SYSTEM_CLOCK, service: FakeExternalService | None = None) -> None:
        self.verifier = verifier
        self.clock = clock
        self.service = service or FakeExternalService()
        self.record_id = "TE-1001"
        self.revision = 0
        self.focus = "project"
        self.held_modifiers: set[str] = set()
        self.cancelled = False
        self.dispatch_log: list[str] = []
        self._lock = threading.Lock()
        self.duplicate_submit_button = False
        self.input_permission = St.SUPPORTED
        self.widgets: dict[str, _Widget] = {
            "project": _Widget("project", "textbox", "Project", (140, 80, 240, 32), value="", actions=("set_value", "focus")),
            "hours": _Widget("hours", "textbox", "Hours", (140, 124, 120, 32), value="", actions=("set_value", "focus")),
            "notes": _Widget("notes", "textbox", "Notes", (140, 168, 240, 32), value="", actions=("set_value", "focus")),
            "pin": _Widget("pin", "password", "Approver PIN", (140, 212, 120, 32), value=None, sensitivity=Sensitivity.PROTECTED, actions=("focus",)),
            "icon": _Widget("icon", "button", "", (400, 20, 20, 20), actions=("invoke",)),
            "next": _Widget("next", "button", "Next", (300, 260, 80, 44), actions=("invoke",)),
            "submit": _Widget("submit", "button", "Submit", (400, 260, 96, 44), actions=("invoke",)),
        }

    # ---------------------------------------------------------------- fixture controls
    def mutate_record_value(self, wid: str, value: str) -> None:
        """Simulate the application changing state (e.g. between approval and dispatch)."""
        with self._lock:
            self.widgets[wid].value = value
            self.revision += 1

    def capabilities(self) -> CapabilityReport:
        r = "synthetic fixture (no real OS surface)"
        return CapabilityReport(
            backend=self.name, os_family="any", session="fixture", is_fixture=True,
            capabilities=[
                cap(C.STRUCTURAL_READ, St.SUPPORTED, r), cap(C.SEMANTIC_ACTION, St.SUPPORTED, r),
                cap(C.SCREEN_CAPTURE, St.SUPPORTED, r + "; simulated frames"),
                cap(C.POINTER_INPUT, St.SUPPORTED, r), cap(C.KEYBOARD_INPUT, St.SUPPORTED, r),
                cap(C.FOCUS_OBSERVATION, St.SUPPORTED, r),
                cap(C.USER_INPUT_OBSERVATION, St.UNAVAILABLE, "fixture cannot observe human input"),
                cap(C.OVERLAY, St.UNAVAILABLE, "no overlay in fixture"),
                cap(C.OFFLINE_SPEECH, St.UNAVAILABLE, "speech is provided by the shell, not the fixture"),
            ],
        )

    def observe(self, task_id: str) -> Observation:
        with self._lock:
            now = self.clock.monotonic_ns()
            nodes = [SceneNode(node_id="win", role="window", name="Sentinel Timesheet Fixture", source=NodeSource.FIXTURE,
                               bounds=Rect(x=0, y=0, w=520, h=340, display_id=DISPLAY), reading_index=0)]
            nodes.append(SceneNode(node_id="form", role="group", name="Friday time entry", source=NodeSource.FIXTURE, parent="win",
                                   bounds=Rect(x=20, y=60, w=480, h=260, display_id=DISPLAY), reading_index=1))
            idx = 2
            for w in self.widgets.values():
                x, y, ww, hh = w.rect
                if w.role in ("textbox", "password"):
                    nodes.append(SceneNode(node_id=f"lbl-{w.wid}", role="label", name=w.name, source=NodeSource.FIXTURE, parent="form",
                                           bounds=Rect(x=40, y=y, w=90, h=hh, display_id=DISPLAY), reading_index=idx))
                    idx += 1
                states = ["focused"] if self.focus == w.wid else []
                if not w.enabled:
                    states.append("disabled")
                nodes.append(SceneNode(
                    node_id=w.wid, role=w.role, name=w.name,
                    value=None if w.sensitivity == Sensitivity.PROTECTED else w.value,
                    source=NodeSource.FIXTURE, parent="form", container_name=w.container,
                    bounds=Rect(x=x, y=y, w=ww, h=hh, display_id=DISPLAY), states=states, actions=list(w.actions),
                    sensitivity=w.sensitivity, source_ref=f"fixture:{w.wid}@{self.revision}", reading_index=idx))
                idx += 1
            if self.duplicate_submit_button:
                nodes.append(SceneNode(node_id="submit2", role="button", name="Submit", source=NodeSource.FIXTURE, parent="form",
                                       container_name="Friday time entry", bounds=Rect(x=400, y=300, w=96, h=44, display_id=DISPLAY),
                                       actions=["invoke"], reading_index=idx))
                idx += 1
            status_text = f"Record {self.record_id} status: {self.service.records[self.record_id]}"
            nodes.append(SceneNode(node_id="status", role="status", name=status_text, source=NodeSource.FIXTURE, parent="win",
                                   bounds=Rect(x=20, y=20, w=300, h=24, display_id=DISPLAY), reading_index=idx))
            obs = Observation(
                task_id=task_id, monotonic_ns=now, producer=self.name, trust=Trust.FIXTURE, os_family="any",
                session="fixture", backend=self.name, pid=None, app_identity=APP_ID, window_id="fixture-win-1",
                scene_revision=self.revision, transform_revision=1, transform_known=True, frame_monotonic_ns=now,
                permission=PermissionState(structural=St.SUPPORTED, capture=St.SUPPORTED, input=self.input_permission),
                sources=[NodeSource.FIXTURE], nodes=nodes, focused_node=self.focus,
                records=probe_records([n.name for n in nodes]),
            )
            obs.edges = compute_edges(obs)
            return obs

    def dispatch(self, ticket: DispatchTicket, step: ActionStep, node: SceneNode) -> ActionReceipt:
        start = self.clock.monotonic_ns()
        self.verifier.verify_and_consume(ticket)  # independent enforcement
        if self.cancelled:
            raise DispatchRejected("adapter cancelled by stop")
        with self._lock:
            w = self.widgets.get(node.node_id)
            if w is None or not w.enabled:
                raise DispatchRejected("target no longer present")
            self.dispatch_log.append(f"{step.kind.value}:{w.wid}")
            kind = step.kind
            if kind == ActionKind.COORDINATE_CLICK:
                kind = ActionKind.FOCUS if w.role == "textbox" else ActionKind.INVOKE
            if kind == ActionKind.SET_VALUE:
                if w.sensitivity == Sensitivity.PROTECTED:
                    raise DispatchRejected("protected field")
                w.value = step.params["value"]
                self.focus = w.wid
            elif kind == ActionKind.FOCUS:
                self.focus = w.wid
            elif kind == ActionKind.KEY:
                order = [k for k in self.widgets if self.widgets[k].enabled]
                if step.params["key"] == "Tab":
                    self.focus = order[(order.index(self.focus) + 1) % len(order)] if self.focus in order else order[0]
            elif kind == ActionKind.INVOKE:
                if w.wid in ("submit", "submit2"):
                    payload = {k: self.widgets[k].value or "" for k in ("project", "hours", "notes")}
                    self.revision += 1
                    self.service.submit(self.record_id, payload)  # may raise timeout/reject
            self.revision += 1
        return ActionReceipt(ticket_id=ticket.ticket_id, backend=self.name, resolved_target=node.node_id,
                             start_ns=start, end_ns=self.clock.monotonic_ns(), result="dispatched", effect=EffectStatus.KNOWN_OK)

    def cancel(self) -> None:
        self.cancelled = True

    def release_all_input(self) -> None:
        self.held_modifiers.clear()

    def reset_cancel(self) -> None:
        self.cancelled = False
