# ADR 0002: Semantic actions first; coordinate input only with evidence-backed transforms

Status: accepted (development preview)

The planner emits accessibility-semantic actions (set value, invoke, focus, allowlisted keys). The broker
authorizes coordinate actions only when the frame is at most 250 ms old and a known transform maps
the target to global desktop coordinates.

- Wayland: a portal/PipeWire stream does not reveal its global desktop position. `StreamTransform`
  raises `TransformUnavailable` unless mapping evidence exists, so coordinate input stays blocked.
- Browser: CSS-to-screen mapping depends on window chrome and zoom, so the Playwright adapter uses exact
  role/name locators only, never `force=True` and never raw coordinates.
- macOS/Windows helpers expose no pointer input in this preview.
