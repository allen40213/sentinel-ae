"""Typed shared contracts (PRD 'Shared data contracts').

All models forbid unknown fields and bound their collections. Model output and
observed content are validated into these types but never gain authority by doing so.
"""

from __future__ import annotations

import hashlib
import json
import uuid
from datetime import datetime, timezone
from enum import Enum
from typing import Annotated, Any, Literal, Union

from pydantic import BaseModel, ConfigDict, Field, model_validator

SCHEMA_VERSION = "1.0"
MAX_NODES = 2000
MAX_STEPS = 32
MAX_EDGES = 8000
MAX_TEXT = 4000


def new_id(prefix: str) -> str:
    return f"{prefix}-{uuid.uuid4().hex[:16]}"


def canonical_digest(value: Any) -> str:
    """SHA-256 over canonical JSON. Used for approval binding and content digests."""
    if isinstance(value, BaseModel):
        value = value.model_dump(mode="json")
    data = json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
    return hashlib.sha256(data.encode("utf-8")).hexdigest()


class Strict(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=False, validate_assignment=True)


class Trust(str, Enum):
    """Source trust. Only POLICY and USER may influence authorization."""

    POLICY = "policy"
    USER = "user"
    STRUCTURAL = "structural"  # AX/UIA/AT-SPI/DOM: untrusted content, trusted-ish geometry
    OCR = "ocr"
    MODEL = "model"
    IMPORTED = "imported"
    FIXTURE = "fixture"


class Envelope(Strict):
    schema_version: Literal["1.0"] = SCHEMA_VERSION
    task_id: str = Field(max_length=128)
    event_id: str = Field(default_factory=lambda: new_id("evt"), max_length=128)
    monotonic_ns: int = Field(ge=0)
    wall_time: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    producer: str = Field(max_length=128)
    trust: Trust
    evidence_refs: list[str] = Field(default_factory=list, max_length=64)


# ---------------------------------------------------------------- geometry
class CoordinateSpace(str, Enum):
    DISPLAY_LOGICAL = "display_logical"  # canonical: display-local logical points, top-left origin
    GLOBAL_DESKTOP = "global_desktop"
    SCREENSHOT_PX = "screenshot_px"
    CSS_PX = "css_px"
    VISION_NORMALIZED = "vision_normalized"  # 0..1, bottom-left origin (Apple Vision)
    STREAM_LOCAL = "stream_local"  # Wayland portal stream pixels


class Rect(Strict):
    x: float
    y: float
    w: float = Field(ge=0)
    h: float = Field(ge=0)
    space: CoordinateSpace = CoordinateSpace.DISPLAY_LOGICAL
    display_id: str | None = Field(default=None, max_length=64)
    stream_id: str | None = Field(default=None, max_length=64)

    @property
    def cx(self) -> float:
        return self.x + self.w / 2

    @property
    def cy(self) -> float:
        return self.y + self.h / 2

    def contains(self, px: float, py: float) -> bool:
        return self.x <= px < self.x + self.w and self.y <= py < self.y + self.h

    def intersects(self, other: "Rect") -> bool:
        return not (
            other.x >= self.x + self.w
            or other.x + other.w <= self.x
            or other.y >= self.y + self.h
            or other.y + other.h <= self.y
        )


# ---------------------------------------------------------------- capabilities
class CapabilityName(str, Enum):
    STRUCTURAL_READ = "structural_read"
    SEMANTIC_ACTION = "semantic_action"
    SCREEN_CAPTURE = "screen_capture"
    POINTER_INPUT = "pointer_input"
    KEYBOARD_INPUT = "keyboard_input"
    FOCUS_OBSERVATION = "focus_observation"
    USER_INPUT_OBSERVATION = "user_input_observation"
    OVERLAY = "overlay"
    OFFLINE_SPEECH = "offline_speech"


class CapabilityStatus(str, Enum):
    SUPPORTED = "supported"
    DENIED = "denied"
    UNAVAILABLE = "unavailable"


class Capability(Strict):
    name: CapabilityName
    status: CapabilityStatus
    reason: str = Field(max_length=500)
    validated_on_target: bool = False  # True only when exercised on the real OS/session


class CapabilityReport(Strict):
    backend: str = Field(max_length=64)
    os_family: Literal["macos", "windows", "linux", "any"]
    session: str = Field(default="", max_length=64)  # e.g. wayland, x11
    is_fixture: bool = False
    capabilities: list[Capability] = Field(max_length=16)

    @model_validator(mode="after")
    def _complete(self) -> "CapabilityReport":
        names = {c.name for c in self.capabilities}
        missing = set(CapabilityName) - names
        if missing:
            raise ValueError(f"capability report missing: {sorted(m.value for m in missing)}")
        return self

    def get(self, name: CapabilityName) -> Capability:
        for c in self.capabilities:
            if c.name == name:
                return c
        raise KeyError(name)

    def supported(self, name: CapabilityName) -> bool:
        return self.get(name).status == CapabilityStatus.SUPPORTED


# ---------------------------------------------------------------- scene
class NodeSource(str, Enum):
    AX = "ax"
    UIA = "uia"
    ATSPI = "atspi"
    DOM = "dom"
    OCR = "ocr"
    MODEL = "model"
    FIXTURE = "fixture"


class Sensitivity(str, Enum):
    NORMAL = "normal"
    PROTECTED = "protected"  # password/secure field: value never read or stored


class Confidence(Strict):
    text: float = Field(default=1.0, ge=0, le=1)
    identity: float = Field(default=1.0, ge=0, le=1)
    geometry: float = Field(default=1.0, ge=0, le=1)
    meaning: float = Field(default=1.0, ge=0, le=1)


class EdgeKind(str, Enum):
    CONTAINS = "contains"
    LEFT_OF = "left_of"
    ABOVE = "above"
    OVERLAPS = "overlaps"
    LABEL_FOR = "label_for"
    CONTROLS = "controls"
    FOCUS_NEXT = "focus_next"
    NEAR = "near"


class Edge(Strict):
    kind: EdgeKind
    src: str = Field(max_length=128)
    dst: str = Field(max_length=128)


class SceneNode(Strict):
    node_id: str = Field(max_length=128)  # observation-scoped
    role: str = Field(max_length=64)
    name: str = Field(default="", max_length=MAX_TEXT)  # original label, untrusted
    value: str | None = Field(default=None, max_length=MAX_TEXT)
    source: NodeSource
    bounds: Rect | None = None
    parent: str | None = Field(default=None, max_length=128)
    container_name: str = Field(default="", max_length=256)
    states: list[str] = Field(default_factory=list, max_length=32)  # enabled, focused, visible...
    actions: list[str] = Field(default_factory=list, max_length=16)
    sensitivity: Sensitivity = Sensitivity.NORMAL
    confidence: Confidence = Field(default_factory=Confidence)
    conflicts: list[str] = Field(default_factory=list, max_length=8)
    source_ref: str = Field(default="", max_length=256)  # AX ref / UIA runtime id / AT-SPI path / selector (epoch-scoped)
    reading_index: int = 0

    @property
    def enabled(self) -> bool:
        return "disabled" not in self.states

    @property
    def visible(self) -> bool:
        return "hidden" not in self.states


class PermissionState(Strict):
    structural: CapabilityStatus = CapabilityStatus.UNAVAILABLE
    capture: CapabilityStatus = CapabilityStatus.UNAVAILABLE
    input: CapabilityStatus = CapabilityStatus.UNAVAILABLE


# States that change whenever the user moves to Sentinel's own UI. Not material
# to what the user approved; see Observation.material_digest and ADR 0005.
TRANSIENT_FOCUS_STATES = frozenset({"focused", "active"})


class Observation(Envelope):
    observation_id: str = Field(default_factory=lambda: new_id("obs"), max_length=128)
    os_family: str = Field(max_length=16)
    session: str = Field(default="", max_length=64)
    backend: str = Field(max_length=64)
    pid: int | None = None
    process_start: str = Field(default="", max_length=64)
    app_identity: str = Field(max_length=256)  # bundle/package/executable or browser origin
    window_id: str = Field(default="", max_length=128)
    stream_id: str = Field(default="", max_length=128)
    document_id: str = Field(default="", max_length=128)
    scene_revision: int = Field(ge=0)
    transform_revision: int = Field(default=0, ge=0)
    transform_known: bool = True
    frame_monotonic_ns: int | None = None
    permission: PermissionState = Field(default_factory=PermissionState)
    sources: list[NodeSource] = Field(default_factory=list, max_length=8)
    nodes: list[SceneNode] = Field(default_factory=list, max_length=MAX_NODES)
    edges: list[Edge] = Field(default_factory=list, max_length=MAX_EDGES)
    focused_node: str | None = None
    truncated: bool = False
    coverage_notes: list[str] = Field(default_factory=list, max_length=16)
    records: dict[str, str] = Field(default_factory=dict, max_length=64)  # fixture/app record states observed

    def node(self, node_id: str) -> SceneNode | None:
        for n in self.nodes:
            if n.node_id == node_id:
                return n
        return None

    def material_digest(self) -> str:
        """Digest of state material to approvals: roles, names, values, states, records.

        Keyboard focus and window activation are excluded (ADR 0005): reading and
        answering Sentinel's own confirmation with a screen reader, keyboard, or
        switch moves focus away from the target, and that alone must not void the
        approval. The broker restores and re-checks target focus before dispatch.
        """
        material = [
            (n.role, n.name, n.container_name, n.value if n.sensitivity == Sensitivity.NORMAL else "<protected>",
             sorted(s for s in n.states if s not in TRANSIENT_FOCUS_STATES))
            for n in sorted(self.nodes, key=lambda n: (n.container_name, n.role, n.name, n.node_id))
        ]
        return canonical_digest({"app": self.app_identity, "nodes": material, "records": self.records})


# ---------------------------------------------------------------- goals & plans
class Goal(Envelope):
    original_request: str = Field(max_length=MAX_TEXT)
    objective: str = Field(max_length=500)
    scope_app: str = Field(max_length=256)
    excluded_effects: list[str] = Field(default_factory=list, max_length=16)
    constraints: list[str] = Field(default_factory=list, max_length=16)
    expires_monotonic_ns: int | None = None


class ActionKind(str, Enum):
    READ = "read"
    FOCUS = "focus"
    SET_VALUE = "set_value"
    INVOKE = "invoke"
    KEY = "key"
    COORDINATE_CLICK = "coordinate_click"


class Surface(str, Enum):
    BROWSER = "browser"
    NATIVE = "native"


class Target(Strict):
    surface: Surface
    app_identity: str = Field(max_length=256)
    role: str = Field(max_length=64)
    name_exact: str | None = Field(default=None, max_length=256)
    container_name: str | None = Field(default=None, max_length=256)
    # Coordinate fallback (display logical points). Only used with COORDINATE_CLICK.
    point: tuple[float, float] | None = None


class PUniqueEnabledTarget(Strict):
    type: Literal["unique_enabled_target"]


class PDraftMatchesReviewedDigest(Strict):
    type: Literal["draft_matches_reviewed_digest"]


class PRecordStateEquals(Strict):
    type: Literal["record_state_equals"]
    record: str = Field(default="current", max_length=128)
    value: str = Field(max_length=128)


class PRecordIdentityUnchanged(Strict):
    type: Literal["record_identity_unchanged"]


class PFieldValueEquals(Strict):
    type: Literal["field_value_equals"]
    role: str = Field(max_length=64)
    name_exact: str = Field(max_length=256)
    value: str = Field(max_length=MAX_TEXT)


class PNodeExists(Strict):
    type: Literal["node_exists"]
    role: str = Field(max_length=64)
    name_exact: str = Field(max_length=256)


class PNoNodeNamed(Strict):
    type: Literal["no_node_named"]
    name_exact: str = Field(max_length=256)


class PFocusOn(Strict):
    type: Literal["focus_on"]
    name_exact: str = Field(max_length=256)


Predicate = Annotated[
    Union[
        PUniqueEnabledTarget,
        PDraftMatchesReviewedDigest,
        PRecordStateEquals,
        PRecordIdentityUnchanged,
        PFieldValueEquals,
        PNodeExists,
        PNoNodeNamed,
        PFocusOn,
    ],
    Field(discriminator="type"),
]


class RiskClass(str, Enum):
    READ_NAVIGATE = "read_navigate"
    REVERSIBLE_DRAFT = "reversible_draft"
    EXTERNAL_COMMIT = "external_commit"
    UNKNOWN = "unknown"
    CREDENTIAL = "credential"


class RetryPolicy(Strict):
    max_dispatches: int = Field(default=1, ge=1, le=3)


class ActionStep(Strict):
    step_id: str = Field(max_length=128)
    kind: ActionKind
    target: Target
    params: dict[str, str] = Field(default_factory=dict, max_length=8)
    preconditions: list[Predicate] = Field(default_factory=list, max_length=8)
    postconditions: list[Predicate] = Field(default_factory=list, max_length=8)
    expected_effect: str = Field(max_length=500)
    # Advisory only. The broker recomputes risk and never lowers it on this basis.
    risk_class: RiskClass | None = None
    approval_required: bool | None = None
    retry_policy: RetryPolicy = Field(default_factory=RetryPolicy)
    deadline_ms: int = Field(default=15000, ge=100, le=120000)
    explanation: str = Field(default="", max_length=500)


class ActionPlan(Envelope):
    plan_revision: int = Field(ge=0)
    goal_objective: str = Field(max_length=500)
    observation_id: str = Field(max_length=128)
    steps: list[ActionStep] = Field(max_length=MAX_STEPS)
    reviewed_draft: dict[str, str] = Field(default_factory=dict, max_length=32)


# ---------------------------------------------------------------- approval / dispatch
class ApprovalChallenge(Strict):
    challenge_id: str = Field(max_length=128)
    task_id: str = Field(max_length=128)
    plan_revision: int
    step_id: str = Field(max_length=128)
    digest: str = Field(min_length=64, max_length=64)
    nonce: str = Field(max_length=64)
    issued_ns: int
    expires_ns: int
    action_summary: str = Field(max_length=500)
    target_summary: str = Field(max_length=500)
    record_summary: str = Field(max_length=500)
    reviewed_values: dict[str, str] = Field(default_factory=dict, max_length=32)
    consequence: str = Field(max_length=500)


class ApprovalDecision(Strict):
    challenge_id: str = Field(max_length=128)
    nonce: str = Field(max_length=64)
    approved: bool
    modality: Literal["keyboard", "pointer", "screen_reader", "switch", "test"] = "keyboard"


class DispatchTicket(Strict):
    ticket_id: str = Field(max_length=128)
    task_id: str = Field(max_length=128)
    step_id: str = Field(max_length=128)
    digest: str = Field(max_length=64)
    lease_token: str = Field(max_length=64)
    lease_epoch: int
    issued_ns: int
    expires_ns: int
    idempotent: bool
    mac: str = Field(max_length=64)  # HMAC-SHA256 so helpers can verify independently


class EffectStatus(str, Enum):
    KNOWN_OK = "known_ok"
    KNOWN_FAILED = "known_failed"
    UNKNOWN = "unknown"


class ActionReceipt(Strict):
    ticket_id: str = Field(max_length=128)
    backend: str = Field(max_length=64)
    resolved_target: str = Field(max_length=256)
    start_ns: int
    end_ns: int
    result: Literal["dispatched", "transport_failure", "rejected", "timeout"]
    effect: EffectStatus
    detail: str = Field(default="", max_length=500)


class VerificationOutcome(str, Enum):
    PASS = "pass"
    FAIL = "fail"
    UNKNOWN = "unknown"


class PredicateResult(Strict):
    predicate: str = Field(max_length=64)
    outcome: VerificationOutcome
    expected: str = Field(default="", max_length=500)
    observed: str = Field(default="", max_length=500)


class VerificationResult(Strict):
    step_id: str = Field(max_length=128)
    new_observation_id: str = Field(max_length=128)
    results: list[PredicateResult] = Field(max_length=16)
    outcome: VerificationOutcome
    forbidden_effects: list[str] = Field(default_factory=list, max_length=8)
    next_transition: str = Field(max_length=32)


class AccessibilityFinding(Strict):
    rule_pack: str = Field(max_length=64)
    criterion: str = Field(max_length=64)
    surface: str = Field(max_length=256)
    evidence: list[str] = Field(max_length=16)
    evaluator: Literal["deterministic", "heuristic", "manual"]
    kind: Literal["observed_failure", "potential_issue"]
    message: str = Field(max_length=500)
    manual_review_required: bool = True


class ApplicationRecipe(Strict):
    recipe_id: str = Field(max_length=128)
    app_identity: str = Field(max_length=256)
    app_version: str = Field(max_length=64)
    evidence_hashes: list[str] = Field(max_length=32)
    initial_state_fingerprint: str = Field(max_length=64)
    steps: list[ActionStep] = Field(max_length=MAX_STEPS)
    risk_overrides: dict[str, RiskClass] = Field(default_factory=dict, max_length=32)
    expires: datetime
    verified_runs: int = Field(default=0, ge=0)
