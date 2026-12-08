"""Coordinate transforms (PRD 'Fusion and coordinates').

Canonical space: display-local logical points, top-left origin, with an explicit
display ID. Every conversion is explicit; there is no universal scale factor.
Wayland portal streams may have no reliable global origin: such transforms are
`known=False` and any conversion raises TransformUnavailable so coordinate
execution is blocked instead of guessed.
"""

from __future__ import annotations

from dataclasses import dataclass, field

from .contracts import CoordinateSpace, Rect


class TransformUnavailable(Exception):
    """Raised when a mapping is not supported by observed metadata."""


@dataclass(frozen=True)
class Display:
    display_id: str
    origin_x: float  # global desktop logical points; may be negative
    origin_y: float
    width: float  # logical points
    height: float
    scale: float  # physical pixels per logical point, from the OS
    rotation: int = 0  # degrees clockwise of the framebuffer relative to logical view

    def __post_init__(self) -> None:
        if self.scale <= 0:
            raise ValueError("scale must be positive")
        if self.rotation not in (0, 90, 180, 270):
            raise ValueError("rotation must be 0/90/180/270")


@dataclass(frozen=True)
class CaptureRegion:
    """A captured surface (window or display) expressed in display logical points."""

    display: Display
    x: float
    y: float
    width: float
    height: float

    @property
    def px_width(self) -> int:
        w, h = round(self.width * self.display.scale), round(self.height * self.display.scale)
        return h if self.display.rotation in (90, 270) else w

    @property
    def px_height(self) -> int:
        w, h = round(self.width * self.display.scale), round(self.height * self.display.scale)
        return w if self.display.rotation in (90, 270) else h


@dataclass(frozen=True)
class Viewport:
    """Browser viewport placement: CSS px -> display logical points."""

    display: Display
    content_x: float  # viewport top-left in display logical points
    content_y: float
    zoom: float = 1.0  # logical points per CSS px (page zoom * device emulation)
    scroll_x: float = 0.0
    scroll_y: float = 0.0


def logical_to_global(x: float, y: float, d: Display) -> tuple[float, float]:
    return d.origin_x + x, d.origin_y + y


def global_to_logical(gx: float, gy: float, d: Display) -> tuple[float, float]:
    return gx - d.origin_x, gy - d.origin_y


def logical_to_screenshot(x: float, y: float, cap: CaptureRegion) -> tuple[float, float]:
    s = cap.display.scale
    ux, uy = (x - cap.x) * s, (y - cap.y) * s  # unrotated pixels
    w, h = cap.width * s, cap.height * s
    r = cap.display.rotation
    if r == 0:
        return ux, uy
    if r == 90:
        return h - uy, ux
    if r == 180:
        return w - ux, h - uy
    return uy, w - ux  # 270


def screenshot_to_logical(px: float, py: float, cap: CaptureRegion) -> tuple[float, float]:
    s = cap.display.scale
    w, h = cap.width * s, cap.height * s
    r = cap.display.rotation
    if r == 0:
        ux, uy = px, py
    elif r == 90:
        ux, uy = py, h - px
    elif r == 180:
        ux, uy = w - px, h - py
    else:
        ux, uy = w - py, px
    return ux / s + cap.x, uy / s + cap.y


def css_to_logical(cx: float, cy: float, vp: Viewport, *, page: bool = False) -> tuple[float, float]:
    """CSS client (viewport) coords -> display logical. page=True subtracts scroll first."""
    if page:
        cx, cy = cx - vp.scroll_x, cy - vp.scroll_y
    return vp.content_x + cx * vp.zoom, vp.content_y + cy * vp.zoom


def logical_to_css(x: float, y: float, vp: Viewport, *, page: bool = False) -> tuple[float, float]:
    cx, cy = (x - vp.content_x) / vp.zoom, (y - vp.content_y) / vp.zoom
    if page:
        cx, cy = cx + vp.scroll_x, cy + vp.scroll_y
    return cx, cy


def vision_to_screenshot(nx: float, ny: float, px_w: int, px_h: int) -> tuple[float, float]:
    """Apple Vision normalized (bottom-left origin) -> screenshot pixels (top-left)."""
    return nx * px_w, (1.0 - ny) * px_h


def screenshot_to_vision(px: float, py: float, px_w: int, px_h: int) -> tuple[float, float]:
    return px / px_w, 1.0 - py / px_h


@dataclass(frozen=True)
class StreamTransform:
    """Wayland portal stream mapping. known=False means no evidence-backed mapping."""

    stream_id: str
    known: bool
    display: Display | None = None
    offset_x: float = 0.0  # stream origin in display logical points, when known
    offset_y: float = 0.0
    scale: float = 1.0  # stream pixels per logical point
    evidence: str = ""

    def stream_to_logical(self, sx: float, sy: float) -> tuple[float, float]:
        if not self.known or self.display is None:
            raise TransformUnavailable(
                f"stream {self.stream_id}: no observed mapping to display coordinates; use a semantic action"
            )
        return self.offset_x + sx / self.scale, self.offset_y + sy / self.scale

    def logical_to_stream(self, x: float, y: float) -> tuple[float, float]:
        if not self.known or self.display is None:
            raise TransformUnavailable(f"stream {self.stream_id}: mapping unknown")
        return (x - self.offset_x) * self.scale, (y - self.offset_y) * self.scale


@dataclass
class TransformRegistry:
    """Current displays and a revision counter. Any change bumps the revision so
    stale coordinate plans fail the broker's unchanged-transform check."""

    displays: dict[str, Display] = field(default_factory=dict)
    streams: dict[str, StreamTransform] = field(default_factory=dict)
    revision: int = 0

    def set_displays(self, displays: list[Display]) -> None:
        new = {d.display_id: d for d in displays}
        if new != self.displays:
            self.displays = new
            self.revision += 1

    def set_stream(self, st: StreamTransform) -> None:
        if self.streams.get(st.stream_id) != st:
            self.streams[st.stream_id] = st
            self.revision += 1

    def rect_to_global(self, r: Rect) -> Rect:
        if r.space == CoordinateSpace.GLOBAL_DESKTOP:
            return r
        if r.space == CoordinateSpace.STREAM_LOCAL:
            st = self.streams.get(r.stream_id or "")
            if st is None:
                raise TransformUnavailable("unknown stream")
            x, y = st.stream_to_logical(r.x, r.y)
            assert st.display is not None
            gx, gy = logical_to_global(x, y, st.display)
            return Rect(x=gx, y=gy, w=r.w / st.scale, h=r.h / st.scale, space=CoordinateSpace.GLOBAL_DESKTOP)
        if r.space != CoordinateSpace.DISPLAY_LOGICAL or r.display_id not in self.displays:
            raise TransformUnavailable(f"cannot map {r.space.value} on display {r.display_id!r}")
        d = self.displays[r.display_id]
        gx, gy = logical_to_global(r.x, r.y, d)
        return Rect(x=gx, y=gy, w=r.w, h=r.h, space=CoordinateSpace.GLOBAL_DESKTOP)
