"""Model-free introspection: spatial edges, regions, summaries, and rule findings."""

from __future__ import annotations

from .contracts import AccessibilityFinding, Edge, EdgeKind, Observation, SceneNode, Sensitivity

INTERACTIVE = {"button", "textbox", "checkbox", "radio", "combobox", "spinbutton", "link", "menuitem", "tab", "password", "slider"}


def compute_edges(obs: Observation, near_px: float = 48.0, cap: int = 4000) -> list[Edge]:
    edges: list[Edge] = []
    nodes = [n for n in obs.nodes if n.bounds is not None and n.visible]
    for n in obs.nodes:
        if n.parent:
            edges.append(Edge(kind=EdgeKind.CONTAINS, src=n.parent, dst=n.node_id))
    inter = [n for n in nodes if n.role in INTERACTIVE or n.role == "label"]
    for a in inter:
        for b in inter:
            if a is b or len(edges) >= cap:
                continue
            ra, rb = a.bounds, b.bounds
            assert ra and rb
            same_row = abs(ra.cy - rb.cy) < max(ra.h, rb.h) / 2
            same_col = abs(ra.cx - rb.cx) < max(ra.w, rb.w) / 2
            if same_row and ra.x + ra.w <= rb.x:
                edges.append(Edge(kind=EdgeKind.LEFT_OF, src=a.node_id, dst=b.node_id))
                if a.role == "label" and b.role != "label" and rb.x - (ra.x + ra.w) < near_px:
                    edges.append(Edge(kind=EdgeKind.LABEL_FOR, src=a.node_id, dst=b.node_id))
            if same_col and ra.y + ra.h <= rb.y:
                edges.append(Edge(kind=EdgeKind.ABOVE, src=a.node_id, dst=b.node_id))
            if ra.intersects(rb) and a.node_id < b.node_id:
                edges.append(Edge(kind=EdgeKind.OVERLAPS, src=a.node_id, dst=b.node_id))
    order = sorted((n for n in obs.nodes if n.role in INTERACTIVE and n.visible), key=lambda n: n.reading_index)
    for a, b in zip(order, order[1:]):
        edges.append(Edge(kind=EdgeKind.FOCUS_NEXT, src=a.node_id, dst=b.node_id))
    return edges[:cap]


def _where(n: SceneNode, frame: SceneNode | None) -> str:
    if not n.bounds or not frame or not frame.bounds or frame.bounds.w == 0 or frame.bounds.h == 0:
        return "position unknown"
    fx = (n.bounds.cx - frame.bounds.x) / frame.bounds.w
    fy = (n.bounds.cy - frame.bounds.y) / frame.bounds.h
    v = "upper" if fy < 0.34 else "lower" if fy > 0.66 else "middle"
    h = "left" if fx < 0.34 else "right" if fx > 0.66 else "center"
    return "center" if (v, h) == ("middle", "center") else f"{v} {h}"


def describe(obs: Observation, max_items: int = 12) -> list[str]:
    """Short overview first, then controls. Labels are quoted verbatim (source evidence)."""
    frame = next((n for n in obs.nodes if n.role in ("window", "document") and n.bounds), None)
    if frame is None:  # e.g. AT-SPI exposes the Qt top-level as a filler/group
        bounded = [n for n in obs.nodes if n.bounds and n.bounds.w > 0 and n.bounds.h > 0]
        frame = max(bounded, key=lambda n: n.bounds.w * n.bounds.h, default=None)
    lines = [f"Application {obs.app_identity!r} via {obs.backend}; scene revision {obs.scene_revision}."]
    regions = [n for n in obs.nodes if n.role in ("group", "form", "region", "table", "list") and n.name and n is not frame]
    if regions:
        lines.append("Regions: " + "; ".join(f"{r.name!r} at the {_where(r, frame)}" for r in regions[:6]) + ".")
    focus = obs.node(obs.focused_node) if obs.focused_node else None
    lines.append(f"Focus: {focus.role} {focus.name!r}." if focus else "Focus: not observed.")
    controls = [n for n in sorted(obs.nodes, key=lambda n: n.reading_index) if n.role in INTERACTIVE and n.visible]
    for n in controls[:max_items]:
        label = repr(n.name) if n.name else "(no accessible name)"
        val = ""
        if n.sensitivity == Sensitivity.PROTECTED:
            val = ", protected value not read"
        elif n.value:
            val = f", value {n.value!r}"
        state = "" if n.enabled else ", disabled"
        lines.append(f"{n.role} {label} at the {_where(n, frame)}{val}{state} [source: {n.source.value}].")
    if len(controls) > max_items:
        lines.append(f"{len(controls) - max_items} more controls not listed.")
    for rid, st in sorted(obs.records.items()):
        lines.append(f"Record {rid} status {st!r} (observed on screen).")
    if obs.truncated:
        lines.append("The tree was truncated by traversal budgets; some content is not described.")
    for note in obs.coverage_notes:
        lines.append(f"Limit: {note}")
    return lines


def relative_query(obs: Observation, name: str, direction: str) -> str:
    """'What is to the right of <name>?'"""
    src = next((n for n in obs.nodes if n.name == name and n.bounds), None)
    if src is None or src.bounds is None:
        return f"{name!r} was not found with a known position."
    cands = []
    for n in obs.nodes:
        if n is src or not n.bounds or not n.visible or n.role not in INTERACTIVE | {"label"}:
            continue
        b, s = n.bounds, src.bounds
        if direction == "right" and b.x >= s.x + s.w and abs(b.cy - s.cy) < max(b.h, s.h):
            cands.append((b.x - s.x, n))
        elif direction == "left" and b.x + b.w <= s.x and abs(b.cy - s.cy) < max(b.h, s.h):
            cands.append((s.x - b.x, n))
        elif direction == "below" and b.y >= s.y + s.h and abs(b.cx - s.cx) < max(b.w, s.w):
            cands.append((b.y - s.y, n))
        elif direction == "above" and b.y + b.h <= s.y and abs(b.cx - s.cx) < max(b.w, s.w):
            cands.append((s.y - b.y, n))
    if not cands:
        return f"Nothing is directly {direction} of {name!r}."
    n = min(cands, key=lambda c: c[0])[1]
    return f"{n.role} {n.name!r}" if n.name else f"an unlabeled {n.role}"


def findings(obs: Observation) -> list[AccessibilityFinding]:
    out: list[AccessibilityFinding] = []
    for n in obs.nodes:
        if n.role in INTERACTIVE and not n.name.strip():
            out.append(AccessibilityFinding(
                rule_pack="wcag22-initial@0.1", criterion="4.1.2", surface=obs.app_identity, evidence=[n.node_id],
                evaluator="deterministic", kind="observed_failure",
                message=f"{n.role} has no accessible name in the {n.source.value} tree.", manual_review_required=True))
        if n.role in INTERACTIVE and n.bounds and (n.bounds.w < 24 or n.bounds.h < 24):
            out.append(AccessibilityFinding(
                rule_pack="wcag22-initial@0.1", criterion="2.5.8", surface=obs.app_identity, evidence=[n.node_id],
                evaluator="heuristic", kind="potential_issue",
                message=f"{n.role} {n.name!r} may be smaller than 24x24 CSS px; spacing exceptions need manual review."))
    return out
