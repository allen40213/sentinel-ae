"""Chromium adapter: Playwright-launched browser with a dedicated profile.

Structure comes from CDP Accessibility.getFullAXTree plus DOM box models. Actions
use exact role/name locators with Playwright's normal actionability checks; never
force=True or synthetic events. Bounds stay in CSS px (transform to display
coordinates is not established), so coordinate actions are blocked here.
"""

from __future__ import annotations

import threading
from pathlib import Path
from typing import Any
from urllib.parse import urlparse

from ..broker import DispatchRejected, DispatchTimeout, TicketVerifier
from ..clock import SYSTEM_CLOCK, Clock
from ..contracts import (
    ActionKind,
    ActionReceipt,
    ActionStep,
    CapabilityName as C,
    CapabilityReport,
    CapabilityStatus as St,
    CoordinateSpace,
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
from .base import SurfaceAdapter, cap, current_os_family, normalize_role

SKIP_ROLES = {"none", "ignored", "inlinetextbox", "linebreak"}
KEYMAP = {"Enter": "Enter", "Return": "Enter", "Space": " ", "Escape": "Escape", "Shift+Tab": "Shift+Tab"}


def origin_of(url: str) -> str:
    u = urlparse(url)
    return f"{u.scheme}://{u.netloc}"


class PlaywrightChromium(SurfaceAdapter):
    name = "chromium-playwright"
    surface = Surface.BROWSER
    is_fixture = False

    def __init__(self, verifier: TicketVerifier, start_url: str, profile_dir: str | Path, headless: bool = True,
                 clock: Clock = SYSTEM_CLOCK, max_nodes: int = 800) -> None:
        self.verifier = verifier
        self.start_url = start_url
        self.scope_app = origin_of(start_url)
        self.profile_dir = Path(profile_dir)
        self.headless = headless
        self.clock = clock
        self.max_nodes = max_nodes
        self._pw = self._ctx = self._page = None
        self._thread: int | None = None
        self.cancelled = False
        self.revision = 0
        self.error = ""

    # Playwright's sync API is thread-affine: everything runs on the creating thread.
    def _ensure(self) -> Any:
        if self._page is not None:
            if threading.get_ident() != self._thread:
                raise RuntimeError("browser adapter used from a different thread")
            return self._page
        from playwright.sync_api import sync_playwright

        self.profile_dir.mkdir(parents=True, exist_ok=True)
        self._pw = sync_playwright().start()
        self._ctx = self._pw.chromium.launch_persistent_context(
            str(self.profile_dir), headless=self.headless, args=["--no-first-run", "--disable-sync", "--metrics-recording-only"],
        )
        self._page = self._ctx.pages[0] if self._ctx.pages else self._ctx.new_page()
        self._page.goto(self.start_url)
        self._thread = threading.get_ident()
        return self._page

    def capabilities(self) -> CapabilityReport:
        try:
            import importlib.util
            if importlib.util.find_spec("playwright.sync_api") is None:
                raise ImportError("playwright.sync_api not found")
            ok, why = True, "Playwright Chromium with a dedicated profile"
        except Exception as e:
            ok, why = False, f"playwright not installed: {e}"
        s = St.SUPPORTED if ok else St.UNAVAILABLE
        fam = current_os_family()
        return CapabilityReport(
            backend=self.name, os_family=fam if fam in ("macos", "windows", "linux") else "any", session="chromium",
            capabilities=[
                cap(C.STRUCTURAL_READ, s, why + "; CDP Accessibility tree"),
                cap(C.SEMANTIC_ACTION, s, why + "; exact role/name locators"),
                cap(C.SCREEN_CAPTURE, s, "page screenshots (viewport only)"),
                cap(C.POINTER_INPUT, St.UNAVAILABLE, "CSS-to-display transform not established; semantic actions only"),
                cap(C.KEYBOARD_INPUT, s, "allowlisted keys to the focused element"),
                cap(C.FOCUS_OBSERVATION, s, "document.activeElement via AX focused state"),
                cap(C.USER_INPUT_OBSERVATION, St.UNAVAILABLE, "human input in the page is not monitored"),
                cap(C.OVERLAY, St.UNAVAILABLE, "no page overlay injected"),
                cap(C.OFFLINE_SPEECH, St.UNAVAILABLE, "provided by the Sentinel shell"),
            ],
        )

    def observe(self, task_id: str) -> Observation:
        page = self._ensure()
        t0 = self.clock.monotonic_ns()
        cdp = self._ctx.new_cdp_session(page)
        try:
            tree = cdp.send("Accessibility.getFullAXTree")["nodes"]
            nodes: list[SceneNode] = []
            truncated = False
            by_id = {n["nodeId"]: n for n in tree}
            focused = None
            container_of: dict[str, str] = {}
            for n in tree:
                if len(nodes) >= self.max_nodes:
                    truncated = True
                    break
                if n.get("ignored"):
                    continue
                raw_role = (n.get("role") or {}).get("value", "")
                role = normalize_role(raw_role)
                if role in SKIP_ROLES:
                    continue
                name = str((n.get("name") or {}).get("value", ""))
                value = (n.get("value") or {}).get("value")
                props = {p["name"]: (p.get("value") or {}).get("value") for p in n.get("properties", [])}
                parent = n.get("parentId")
                pc = container_of.get(parent or "", "")
                if role in ("form", "group", "region", "dialog") and name:
                    pc = name
                container_of[n["nodeId"]] = pc
                states = []
                if props.get("focused"):
                    states.append("focused")
                if props.get("disabled"):
                    states.append("disabled")
                sens = Sensitivity.NORMAL
                bounds = None
                be = n.get("backendDOMNodeId")
                if be and role not in ("label", "group", "document") or (be and role == "status"):
                    try:
                        if role == "textbox":
                            d = cdp.send("DOM.describeNode", {"backendNodeId": be})["node"]
                            attrs = d.get("attributes", [])
                            if "type" in attrs and attrs[attrs.index("type") + 1] == "password":
                                sens, role = Sensitivity.PROTECTED, "password"
                        q = cdp.send("DOM.getBoxModel", {"backendNodeId": be})["model"]["border"]
                        xs, ys = q[0::2], q[1::2]
                        bounds = Rect(x=min(xs), y=min(ys), w=max(xs) - min(xs), h=max(ys) - min(ys), space=CoordinateSpace.CSS_PX)
                    except Exception:
                        bounds = None
                if role == "document" and parent is None:
                    vp = page.viewport_size or page.evaluate("({width: innerWidth, height: innerHeight})")
                    bounds = Rect(x=0, y=0, w=vp["width"], h=vp["height"], space=CoordinateSpace.CSS_PX)
                nid = f"ax{self.revision + 1}-{n['nodeId']}"
                if "focused" in states and role not in ("document",):
                    focused = nid
                actions = []
                if role in ("button", "link", "checkbox", "radio", "menuitem", "tab"):
                    actions.append("invoke")
                if role in ("textbox", "combobox", "searchbox", "spinbutton"):
                    actions += ["set_value", "focus"]
                nodes.append(SceneNode(
                    node_id=nid, role=role, name=name[:4000],
                    value=None if sens == Sensitivity.PROTECTED or value is None else str(value)[:4000],
                    source=NodeSource.DOM, bounds=bounds,
                    parent=f"ax{self.revision + 1}-{parent}" if parent in by_id else None,
                    container_name=pc[:256], states=states, actions=actions, sensitivity=sens,
                    source_ref=f"cdp-ax:{n['nodeId']}"[:256], reading_index=len(nodes),
                ))
        finally:
            cdp.detach()
        self.revision += 1
        obs = Observation(
            task_id=task_id, monotonic_ns=t0, producer=self.name, trust=Trust.STRUCTURAL, os_family=current_os_family(),
            session="chromium", backend=self.name, app_identity=origin_of(page.url), document_id=page.url[:128],
            scene_revision=self.revision, transform_revision=0, transform_known=False, frame_monotonic_ns=None,
            permission=PermissionState(structural=St.SUPPORTED, capture=St.SUPPORTED, input=St.SUPPORTED),
            sources=[NodeSource.DOM], nodes=nodes, focused_node=focused, truncated=truncated,
            coverage_notes=["Closed shadow roots, canvas and cross-origin frames may be missing."],
            records=probe_records([n.name for n in nodes]),
        )
        obs.edges = compute_edges(obs)
        return obs

    def dispatch(self, ticket: DispatchTicket, step: ActionStep, node: SceneNode) -> ActionReceipt:
        start = self.clock.monotonic_ns()
        self.verifier.verify_and_consume(ticket)
        if self.cancelled:
            raise DispatchRejected("stopped")
        page = self._ensure()
        if origin_of(page.url) != step.target.app_identity:
            raise DispatchRejected("page origin changed")
        role = "textbox" if node.role == "password" else node.role
        loc = page.get_by_role(role, name=node.name, exact=True)
        if node.container_name:
            container = page.get_by_role("form", name=node.container_name, exact=True)
            if container.count() == 1:
                loc = container.get_by_role(role, name=node.name, exact=True)
        if loc.count() != 1:
            raise DispatchRejected(f"locator matched {loc.count()} elements at dispatch")
        from playwright.sync_api import TimeoutError as PwTimeout

        try:
            if step.kind == ActionKind.SET_VALUE:
                loc.fill(step.params["value"], timeout=step.deadline_ms)
            elif step.kind == ActionKind.INVOKE:
                loc.click(timeout=step.deadline_ms)
            elif step.kind == ActionKind.FOCUS:
                loc.focus(timeout=step.deadline_ms)
            elif step.kind == ActionKind.KEY:
                loc.press(KEYMAP.get(step.params["key"], step.params["key"]), timeout=step.deadline_ms)
            else:
                raise DispatchRejected(f"{step.kind.value} unsupported in browser adapter")
            page.wait_for_load_state("networkidle", timeout=step.deadline_ms)
        except PwTimeout as e:
            if step.kind in (ActionKind.INVOKE, ActionKind.KEY):
                raise DispatchTimeout(str(e)[:300]) from e
            raise DispatchRejected(str(e)[:300]) from e
        return ActionReceipt(ticket_id=ticket.ticket_id, backend=self.name, resolved_target=node.node_id, start_ns=start,
                             end_ns=self.clock.monotonic_ns(), result="dispatched", effect=EffectStatus.KNOWN_OK)

    def cancel(self) -> None:
        self.cancelled = True

    def reset_cancel(self) -> None:
        self.cancelled = False

    def close(self) -> None:
        try:
            if self._ctx is not None:
                self._ctx.close()
            if self._pw is not None:
                self._pw.stop()
        finally:
            self._pw = self._ctx = self._page = None
