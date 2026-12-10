# macOS native validation: Swift helper against the Qt native fixture

Date: 2026-12-10. Scope: one Apple Silicon macOS VM, synthetic fixture data only. This is development-preview
evidence for one machine; it is not a release qualification.

## Environment

| Item | Value |
| --- | --- |
| OS | macOS 26.6.2, build 25G83 (Darwin 25.6.0, xnu-12377.161.14~5, RELEASE_ARM64_VMAPPLE) |
| Hardware | Apple Virtual Machine 1 (VirtualMac2,1), Apple M4 Pro (Virtual), 12 cores, 16 GB, arm64 |
| Display | one virtual display, 1600x1200, backing scale 1 (non-Retina) |
| Toolchain | Xcode 26.6 (17F113), Apple Swift 6.3.3 (swiftlang-6.3.3.1.3), macOS SDK 26.5 (25F70); package tools-version 5.9 |
| Python | CPython 3.11.18 (Homebrew), venv from `requirements/lock-macos-arm64-py311.txt` with `--require-hashes` (installed cleanly) |
| Qt | PySide6 6.11.3 / Qt 6.11.3 (Cocoa platform plugin, not offscreen) |
| Other | pytest 9.2.0, pydantic 2.14.4, Playwright 1.65.3 + Chromium headless shell build 1255, pyflakes 4.1.0 |
| SIP | enabled (`csrutil status`) |
| Base | branch `devin/1796729656-sentinel-dev-preview` at 05f9cdd |
| Helper | source at f88c71a (this branch); `swift build -c release --package-path native/macos`; binary ad-hoc linker-signed, sha256 `988e35886a2d93a3e0e49f66854644d7dbf513cfcdd659039536400999cb3703` |

## Permissions

- Accessibility and Screen & System Audio Recording were already granted, in System Settings > Privacy &
  Security, to `devin-remote` (the VM's agent process; it is the TCC responsible process for the shell that
  runs pytest, which spawns the helper). Both entries were checked in System Settings (screenshots
  `05-tcc-accessibility.png`, `06-tcc-screen-recording.png`). Nothing was added, removed, or edited. TCC.db
  was not touched; SIP stayed enabled.
- Because the grant belongs to the launching agent, this run does **not** show a grant to a signed
  Sentinel helper or app identity. That still needs a signed bundle and its own consent flow.
- Denied-permission states (helper reporting `denied` with no prompt) were **not** tested. Revoking the
  grant would also have removed this session's control of the VM.
- An unrelated "Allow 'Python' to find devices on local networks?" prompt appeared during the browser tests.
  It was answered **Don't Allow**. The native workflow does not use the network.

## Bugs found on a real macOS app and fixed in this branch

| # | Symptom | Cause | Fix (native/macos/Sources/SentinelMacHelper/main.swift) |
| --- | --- | --- | --- |
| 1 | `observe`/`capture` returned `LookupError: target application not running` for a fixture started after the helper | `NSWorkspace.runningApplications` only updates from the main run loop, and the helper's stdin loop blocks that run loop, so the list stayed stale | Look up a pid with `NSRunningApplication(processIdentifier:)`; pump the run loop before name or bundle lookups |
| 2 | The Approver PIN field was a normal `textbox` with `set_value` | Qt 6.11 marks password QLineEdits only with role description "secure text field", not with the `AXSecureTextField` subrole | Treat a text role whose role description equals the system secure-text-field description as `password` (protected: no value, no `set_value`) |
| 3 | The unlabeled 20x20 gear button was named "Friday time entry" | Qt gives buttons in a form row the group box as `AXTitleUIElement`, and the empty button's `AXTitle` comes from it | Drop a title that equals the title of an ancestor used as `AXTitleUIElement`; the button becomes unlabeled and the WCAG 4.1.2 finding fires |
| 4 | `capture` crashed the helper: `Assertion failed: (did_initialize), function CGS_REQUIRE_INIT` | ScreenCaptureKit needs a window-server connection, and the helper had none | Create `NSApplication.shared` with `.prohibited` activation policy (no Dock icon) on first capture |
| 5 | After fix 4, `capture` timed out | The `Task {}` inherited the main actor, and the synchronous handler was blocking the main thread | Use `Task.detached`; pump the main run loop while waiting (4 s bound) |

The ticket/MAC/lease protocol, `AXValue` set and `AXPress` worked unchanged.

## Live test

`tests/test_macos_ax_live.py` (marker `macos_ax`, opt-in through `SENTINEL_LIVE_MACOS=1`, and skipped off
macOS) follows `tests/test_atspi_live.py`. It launches `python -m sentinel_ae.fixtures_native.qt_timesheet`
as a real Cocoa app, without `QT_QPA_PLATFORM=offscreen`, and drives it through `TaskRunner` +
`ActionBroker` + `HelperAdapter` targeting the fixture pid. Independent read-back uses a **second helper
process** with its own session key and lease that never writes, plus the fixture's effects JSON file and
the on-screen record label.

Commands and results on this machine:

```
swift build -c release --package-path native/macos                              # Build complete
SENTINEL_LIVE_MACOS=1 SENTINEL_LIVE_EVIDENCE_DIR=<dir> .venv/bin/python -m pytest -v -s -m macos_ax tests/test_macos_ax_live.py
    # 4 passed in 4.68s
SENTINEL_LIVE_MACOS=1 QT_QPA_PLATFORM=offscreen .venv/bin/python -m pytest -v -s -rs
    # 111 passed, 4 skipped (3 Linux AT-SPI live, 1 tesseract not installed)
QT_QPA_PLATFORM=offscreen .venv/bin/python -m pytest -q -rs
    # 107 passed, 8 skipped (adds the 4 opt-in macOS live tests skipped)
pyflakes src tests scripts                                                       # clean
```

Before Playwright Chromium was installed (`python -m playwright install chromium`), the 3 browser tests failed
with "Executable doesn't exist". After the install they pass. This was a setup step, not a code issue.

## Workflow steps

| Step | Result | Evidence |
| --- | --- | --- |
| Build helper | pass | `swift build -c release` completes. hello/capabilities report `structural_read`, `semantic_action`, `screen_capture`, `keyboard_input` supported, and `pointer_input` unavailable by design |
| Observe / read fields | pass | Backend `macos-ax`, app `org.python.python`, pid matches. Textboxes Project/Hours/Notes with `set_value` in container "Friday time entry". Buttons Next/Submit with `invoke`. Approver PIN is `password`/`protected` with no value and no `set_value`. One unlabeled button with a 4.1.2 finding. Records `{TE-3001: Draft}` |
| Fill | pass | `AXValue set` receipts. The coordinator's own verification passed `field_value_equals` for each field |
| Independent read-back | pass | Second helper: `{'Project': 'Apollo', 'Hours': '8', 'Notes': ''}`, records `{TE-3001: Draft}`, effects file absent before approval. Screenshot `02-after-fill.png` |
| Exact approval for one fake submission | pass | Challenge: action `invoke 'Submit'`, target `button 'Submit' in 'Friday time entry'`, record `TE-3001: Draft`, reviewed values `{Project: Apollo, Hours: 8, record_id: TE-3001}`, consequence "Submit record TE-3001 with the reviewed values to the external system." |
| Submit exactly once | pass | One `AXPress` receipt. Effects file `[{"record": "TE-3001", "payload": {"Project": "Apollo", "Hours": "8", "Notes": ""}}]`. A repeated approval is a no-op, and the file still has 1 entry after 0.5 s |
| Verify record state | pass | Coordinator predicates `record_state_equals` (Submitted) and `record_identity_unchanged` (TE-3001) pass. A fresh second-helper observation shows `{TE-3001: Submitted}`. Screenshot `03-after-submit.png` |
| Stop / revoked ticket | pass | With approval pending, a Submit ticket was issued under the live lease and pushed to the helper. After `stop`: lease token is None and epoch increased; the adapter sent `revoke` to the helper; dispatching the pre-stop ticket was refused **by the helper** with `PermissionError: lease revoked or not current in helper`. A late approval left the task `PAUSED`, the effects file stayed absent, and the record stayed Draft |
| ScreenCaptureKit + Vision OCR | pass | Window capture 420x332 at scale 1. Vision OCR read "Sentinel Native Fixture Record TE-3001 status: Draft Friday time entry Project Hours Notes Approver PIN Next Submit" |

## Not covered / limits

- Grant to a signed Sentinel identity, denied-permission states, and Retina (scale 2) capture and
  `vision_to_screenshot` mapping on a physical display. This VM has a single non-Retina virtual display.
- Intel macOS, macOS 14/15 (only 26.6.2 was run here; CI separately builds on macOS 15), and VoiceOver with
  the navigator. Keyboard `key` dispatch through CGEvent was not exercised by the workflow.
- The observation includes the app's menu bar, including the system Apple menu items. The planner targets
  exact field and button labels, so these items are not used, but they add about 50 nodes.
- `app_identity` for the fixture is `org.python.python` (the Python framework bundle), so app scope binds by pid.
