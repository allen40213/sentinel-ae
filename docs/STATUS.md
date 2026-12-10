# Implementation status by OS (development preview)

Legend: **Implemented** = code exists and was exercised by automated tests in this repository on the
host listed below. **Partial** = code exists but some sub-feature is missing or blocked by design.
**Unverified** = source written but never built or run on the target OS. **Not started**.

Test host for every result below: Ubuntu 22.04.5 LTS x86_64 (kernel 6.8, AWS VM), Xorg display `:0`,
Python 3.12.16, PySide6 6.12.1, Playwright 1.65.3 with Chromium build 1255 (headless shell),
Tesseract 4.1.1, AT-SPI2 via a private D-Bus session. No macOS, Windows, or Wayland machine was available.

GitHub Actions (PR CI, hosted runners), all passing:
- Ubuntu 24.04, Python 3.11: full suite 108 passed / 3 skipped, then the 3 live AT-SPI/X11 tests pass under Xvfb.
- Windows Server 2022, Python 3.11: 107 passed / 4 skipped (live AT-SPI and Tesseract tests skip). The C++/WinRT
  helper builds with MSVC and answers the stdio hello/capabilities/shutdown handshake.
- macOS 15.8.2 (arm64), Python 3.11: 107 passed / 4 skipped. The Swift helper builds (`swift build -c release`)
  and answers the same handshake; it reported Accessibility and Screen Recording as granted on that runner.
On Windows the handshake is still the only native-helper evidence: that helper has not observed or acted on a real
application yet.

macOS native validation (Devin child session, PR #2, report `docs/validation/macos.md`): macOS 26.6.2 (25G83) on an
Apple Silicon VM (M4 Pro virtual, 1600x1200 at scale 1), Xcode 26.6 / Swift 6.3.3, Python 3.11.18, PySide6 6.11.3.
The Swift helper (sha256 `988e3588...3cb3703`, ad-hoc signed) drove the real Qt fixture app: observe, fill, read-back
from a second helper process, exact approval, exactly one fake submission, record `Submitted` re-observed, helper
rejected a pre-stop ticket after stop, late approval sent nothing; ScreenCaptureKit capture and Vision OCR worked.
`SENTINEL_LIVE_MACOS=1` suite: 111 passed / 4 skipped. Five helper bugs were found and fixed (pid lookup, Qt secure
text role, borrowed group title, CGS_REQUIRE_INIT capture crash, main-actor capture deadlock). Accessibility and
Screen Recording were already granted to the VM agent process, not to a signed Sentinel identity.

## Shared core (OS-independent Python)

| Area | Status | Evidence |
| --- | --- | --- |
| Contracts (strict schemas, limits, digests) | Implemented | tests/test_contracts.py |
| Coordinate transforms (multi-display, rotation, HiDPI, browser zoom/scroll, Vision, Wayland refusal) | Implemented | tests/test_transforms.py |
| Deterministic risk policy, key allowlist, prompt-injection resistance | Implemented | tests/test_policy.py, test_workflows.py |
| Broker: fresh-state, exact target, app scope, exact approval digest, single-use MAC tickets, one execution lease | Implemented | tests/test_broker.py |
| Model-independent emergency stop (lease revoke, adapter cancel, input release) | Implemented | test_broker.py, test_workflows.py, test_ui.py |
| Stop reachable from inside the target app (global shortcut or always-reachable control) | Not started | ADR 0006; current shortcuts work only while a Sentinel window has focus |
| Approval survives focus moving to Sentinel's confirmation; native keys need target focus | Implemented | ADR 0005; test_broker.py (focus tests) |
| Journal, audit hash chain, crash reconciliation, no blind retry of unknown writes | Implemented | tests/test_journal.py, test_workflows.py |
| Coordinator (observe, plan, approve, act, verify, bounded recovery, pause/resume) | Implemented | tests/test_workflows.py |
| Local vault (Markdown/YAML + FTS index), preferences, checkpoints, deletion, retention | Implemented | tests/test_vault.py |
| Local inference boundary (loopback-only, manifest, unavailable status, strict output schema) | Partial | tests/test_inference.py; no model was run, model planning not wired into the coordinator |
| Accessible PySide6 navigator | Implemented (offscreen) | tests/test_ui.py; **not yet tested with VoiceOver, NVDA, Narrator, or Orca** |
| Offline speech | Partial | engine discovery only; no audio verified |

## Native desktop adapters

| Capability | macOS (Swift helper) | Windows (C++/WinRT helper) | Linux X11 (AT-SPI2 + XTest) | Linux Wayland (AT-SPI2 + portal) |
| --- | --- | --- | --- | --- |
| Build | Builds in CI (macOS 15) and on macOS 26.6.2 (Swift 6.3.3) | Builds in CI (windows-2022, MSVC); handshake check only | n/a (Python) | n/a (Python) |
| Structural read | Implemented: live Qt fixture via AXUIElement (macOS 26.6.2 VM only) | Unverified: UI Automation | Implemented: live Qt fixture | Partial: same AT-SPI code; not run on Wayland |
| Semantic actions | Implemented: live fill (AXValue) + submit (AXPress) | Unverified: Invoke/Value/SetFocus | Implemented: live fill + submit | Unverified |
| Ticket MAC, lease, single-use, epoch checks in helper | Implemented: pre-stop ticket rejected live | Unverified (same protocol) | Implemented: test_helpers.py | Implemented (shared code) |
| Permission states | Partial: granted state seen (grant held by VM agent); denied state untested | Unverified: UIPI/integrity noted | Implemented: bus probe | Partial: portal presence probe only |
| Screen capture | Implemented: ScreenCaptureKit window capture at scale 1; Retina untested | Unverified: Windows.Graphics.Capture | Implemented: X11 capture | Not started: PipeWire ScreenCast session |
| Local OCR | Implemented: Vision read the fixture text | Unverified: Windows.Media.Ocr | Implemented: Tesseract (test_capture_ocr.py) | Implemented: Tesseract (no capture source yet) |
| Coordinate input | Blocked by design in preview | Blocked by design in preview | Implemented in helper (XTest), not used by planner | Blocked: no evidence-backed stream mapping (ADR 0002) |
| Keyboard (allowlisted keys) | Unverified: CGEvent | Unverified: SendInput | Implemented | Unverified |
| Screen reader with Sentinel UI | Not tested: VoiceOver | Not tested: NVDA/Narrator | Not tested: Orca | Not tested: Orca |

## Browser

| Capability | macOS | Windows | Linux |
| --- | --- | --- | --- |
| Playwright Chromium adapter (dedicated profile, CDP AX tree, exact role/name actions, origin scope) | Unverified | Unverified | Implemented: tests/test_browser.py (headless) |
| Web fixture workflow with exact approval | Unverified | Unverified | Implemented |
| CSS-to-screen coordinate actions | Blocked by design (semantic only) | Blocked | Blocked |

## Exact validation still required

1. **macOS 14/15 and Intel; signed identity** (the fixture workflow passed on one macOS 26.6.2 Apple Silicon VM):
   grant Accessibility and Screen Recording to a signed helper/app identity in System Settings; verify
   denied-permission states without prompts; ScreenCaptureKit window capture and Vision OCR coordinate
   mapping (`vision_to_screenshot`) on Retina and non-Retina displays; VoiceOver with the navigator.
2. **Windows 10 22H2 and 11**: build the C++/WinRT helper; run the Qt fixture through UIA at medium integrity;
   confirm elevated windows are refused (UIPI); Windows.Graphics.Capture border and per-monitor DPI v2 bounds
   on mixed-DPI multi-monitor setups; Windows.Media.Ocr language availability; NVDA and Narrator.
3. **Linux Wayland (GNOME 46+, KDE Plasma 6)**: AT-SPI2 workflow under Wayland; xdg-desktop-portal
   ScreenCast/RemoteDesktop consent flow and PipeWire capture (not yet implemented); confirm coordinate
   input stays blocked without mapping evidence; Orca.
4. **Linux X11 on a physical desktop session** (this host is a VM with Xorg): multi-monitor and HiDPI
   transforms against real capture; Orca with the navigator.
5. **Browsers on macOS/Windows**: Chromium workflow, headed mode, dedicated profile isolation.
6. **Locks**: install each lock on its platform with `--require-hashes` (only the Linux x86_64 lock was
   installed here; the others were resolved, not installed).
7. **Local models**: CPU baseline and Metal/CUDA/Vulkan smoke tests with a pinned manifest (no model was run).
8. **People**: keyboard, switch, and screen-reader evaluation with users of those access methods.
9. **Approve through the navigator with a screen reader** on each OS (not only through the API), confirming the approval still dispatches after focus moves to Sentinel (ADR 0005).
