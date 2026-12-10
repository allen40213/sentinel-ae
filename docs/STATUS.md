# Implementation status by OS (development preview)

Legend: **Implemented** = code exists and was exercised by automated tests in this repository on the
host listed below. **Partial** = code exists but some sub-feature is missing or blocked by design.
**Unverified** = source written but never built or run on the target OS. **Not started**.

Test host for every result below: Ubuntu 22.04.5 LTS x86_64 (kernel 6.8, AWS VM), Xorg display `:0`,
Python 3.12.16, PySide6 6.12.1, Playwright 1.65.3 with Chromium build 1255 (headless shell),
Tesseract 4.1.1, AT-SPI2 via a private D-Bus session. No macOS, Windows, or Wayland machine was available.

GitHub Actions (PR CI, hosted runners): Ubuntu 24.04 runs the full suite and the live AT-SPI/X11 tests under
Xvfb with Python 3.11; Windows Server 2022 runs the Python suite (live AT-SPI and Tesseract tests skip) and
builds the C++/WinRT helper with MSVC, then checks its stdio hello/capability handshake. That handshake is the
only Windows helper evidence: it has not observed or acted on a real application. The macOS jobs were skipped
by GitHub, so the Swift helper has never been compiled.

## Shared core (OS-independent Python)

| Area | Status | Evidence |
| --- | --- | --- |
| Contracts (strict schemas, limits, digests) | Implemented | tests/test_contracts.py |
| Coordinate transforms (multi-display, rotation, HiDPI, browser zoom/scroll, Vision, Wayland refusal) | Implemented | tests/test_transforms.py |
| Deterministic risk policy, key allowlist, prompt-injection resistance | Implemented | tests/test_policy.py, test_workflows.py |
| Broker: fresh-state, exact target, app scope, exact approval digest, single-use MAC tickets, one execution lease | Implemented | tests/test_broker.py |
| Model-independent emergency stop (lease revoke, adapter cancel, input release) | Implemented | test_broker.py, test_workflows.py, test_ui.py |
| Journal, audit hash chain, crash reconciliation, no blind retry of unknown writes | Implemented | tests/test_journal.py, test_workflows.py |
| Coordinator (observe, plan, approve, act, verify, bounded recovery, pause/resume) | Implemented | tests/test_workflows.py |
| Local vault (Markdown/YAML + FTS index), preferences, checkpoints, deletion, retention | Implemented | tests/test_vault.py |
| Local inference boundary (loopback-only, manifest, unavailable status, strict output schema) | Partial | tests/test_inference.py; no model was run, model planning not wired into the coordinator |
| Accessible PySide6 navigator | Implemented (offscreen) | tests/test_ui.py; **not yet tested with VoiceOver, NVDA, Narrator, or Orca** |
| Offline speech | Partial | engine discovery only; no audio verified |

## Native desktop adapters

| Capability | macOS (Swift helper) | Windows (C++/WinRT helper) | Linux X11 (AT-SPI2 + XTest) | Linux Wayland (AT-SPI2 + portal) |
| --- | --- | --- | --- | --- |
| Build | Unverified (CI job defined; skipped by GitHub) | Builds in CI (windows-2022, MSVC); handshake check only | n/a (Python) | n/a (Python) |
| Structural read | Unverified: AXUIElement | Unverified: UI Automation | Implemented: live Qt fixture | Partial: same AT-SPI code; not run on Wayland |
| Semantic actions | Unverified: AXPress/AXValue/AXFocused | Unverified: Invoke/Value/SetFocus | Implemented: live fill + submit | Unverified |
| Ticket MAC, lease, single-use, epoch checks in helper | Unverified (same protocol) | Unverified (same protocol) | Implemented: test_helpers.py | Implemented (shared code) |
| Permission states | Unverified: AX trust + Screen Recording preflight, no prompts | Unverified: UIPI/integrity noted | Implemented: bus probe | Partial: portal presence probe only |
| Screen capture | Unverified: ScreenCaptureKit | Unverified: Windows.Graphics.Capture | Implemented: X11 capture | Not started: PipeWire ScreenCast session |
| Local OCR | Unverified: Vision | Unverified: Windows.Media.Ocr | Implemented: Tesseract (test_capture_ocr.py) | Implemented: Tesseract (no capture source yet) |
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

1. **macOS 14+ (Apple Silicon and Intel)**: build the Swift helper; grant Accessibility and Screen Recording
   to the signed helper in System Settings; run the native fixture workflow (Qt fixture via AX); verify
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
