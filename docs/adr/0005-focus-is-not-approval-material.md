# ADR 0005: Keyboard focus is not part of what the user approved

Status: accepted

## Problem

`Observation.material_digest()` included every node's states, and the AT-SPI, browser, and fixture
adapters all report `focused`. When the user reads and answers Sentinel's confirmation with a screen
reader, keyboard, or switch, focus leaves the target application. The re-observed digest then differs
from the approved one, so the broker issued a fresh challenge ("Changed since approval") instead of
dispatching. On a real desktop, approving through the accessible navigator would never complete.
Fixture tests did not catch this because the fixture's focus does not move when the test approves
programmatically.

## Decision

1. `focused` and `active` are excluded from the approval digest (`TRANSIENT_FOCUS_STATES`). Values,
   names, roles, containers, other states such as `enabled`/`checked`/`selected`, and record states
   still bind the approval.
2. Native `KEY` steps are blocked unless a fresh observation shows the resolved target focused. Native
   key events go to whatever has OS focus, which may be Sentinel's own window right after an approval.
   The plan must focus the target and re-observe first. Browser key steps are unaffected because
   Playwright presses on the located element.
3. Input to Sentinel's own windows is never treated as user takeover of the target. Takeover detection
   (`user_input_observation`) remains unavailable on all current backends. When it is implemented, it
   must attribute each event to Sentinel UI, the target surface, or another surface, and treat an
   unattributable event as target input.

## Evidence

- `tests/test_broker.py::test_focus_moving_to_sentinel_confirmation_keeps_approval` fails on the
  previous code and passes now.
- `test_focus_excluded_but_values_still_bind` shows a value change still voids the approval.
- `test_native_key_needs_target_focus` covers the key guard.
- The live Linux, macOS, and Windows validations approved through the API rather than through the
  navigator with a screen reader. The end-to-end assistive-technology check is still required.
