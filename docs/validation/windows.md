# Windows native validation (development preview)

Live validation of the C++/WinRT helper (`native/windows`) against the real Qt fixture window
(`python -m sentinel_ae.fixtures_native.qt_timesheet`), driven by the shared coordinator
(`TaskRunner` + `ActionBroker` + `HelperAdapter`). Synthetic fixture data only; the "submission"
is a JSON record in a local effects file. This is preview evidence for one machine, not a release claim.

Result: **pass** for observe/read, fill, independent read-back, exact approval, single submit,
record-state verification, and stop/revoked-ticket behaviour. Bugs found on the way are fixed in
commit `6c0c0ce` (see "Failures found and fixed").

## Environment

| Item | Value |
|---|---|
| OS | Windows Server 2022 Standard, DisplayVersion 21H2, build **20348.5622** (EditionID ServerStandard) |
| Hardware | Cloud Hypervisor VM (`cloud-hypervisor`), Intel Xeon Platinum 8559C, 8 logical processors, ~32 GB RAM, no GPU |
| Arch | x64 (AMD64); helper built as x64 |
| Desktop | Interactive console session, one display 1600x1200 |
| Account / integrity | Built-in Administrator, process token **High** mandatory level; `EnableLUA=0` in the VM image (pre-existing, not changed) |
| Compiler | Visual Studio Build Tools 2022 17.14.46 (installationVersion 17.14.37930.15), MSVC toolset 14.44.35207 |
| Windows SDK | 10.0.26100.0 |
| CMake | 4.5.0 (generator: Visual Studio 17 2022) |
| Python | 3.11.9 (CPython, venv from `requirements/lock-windows-x86_64-py311.txt`, installed with `--require-hashes`) |
| PySide6 / Qt | PySide6 6.12.1, Qt runtime 6.12.1 |
| pytest | 9.2.0 (pytest-qt 4.5.0), pydantic 2.14.4 |
| Base commit | `05f9cdd` (`devin/1796729656-sentinel-dev-preview`) |
| Helper commit | `6c0c0ce` (this branch); `sentinel-windows-helper.exe` Release, 254,464 bytes, SHA-256 `f89162a96b346bb2735a2c2d9088726cefe400fb57215e01104894c42b2191f6` |

## Permissions

- No permission prompt exists or was shown for UI Automation or Windows.Graphics.Capture on this OS;
  none was granted or changed. WGC draws its system capture border during each capture.
- The fixture and the helper were both started by the same user process (same token, same
  integrity level), so UIPI did not apply. No elevation, UAC bypass, integrity-level change,
  `uiAccess`, or secure-desktop access was used.
- Not tested: the UIPI refusal path (helper at Medium targeting a High window), because the VM
  image runs everything as an elevated Administrator with UAC disabled.

## Commands

```powershell
# toolchain (once): choco install cmake visualstudio2022buildtools (VCTools workload + Windows SDK)
py -3.11 -m venv .venv
.venv\Scripts\python -m pip install --require-hashes -r requirements\lock-windows-x86_64-py311.txt
.venv\Scripts\python -m pip install --no-deps -e .
cmake -S native/windows -B native/windows/build
cmake --build native/windows/build --config Release

# live workflow (visible fixture; never QT_QPA_PLATFORM=offscreen here)
$env:SENTINEL_LIVE_UIA="1"; $env:SENTINEL_LIVE_EVIDENCE="C:\Users\Administrator\val\run4"
.venv\Scripts\python -m pytest -v -p no:cacheprovider -m uia tests/test_uia_live.py

# full suite
$env:QT_QPA_PLATFORM="offscreen"; .venv\Scripts\python -m pytest -q -p no:cacheprovider
.venv\Scripts\python -m pyflakes src tests scripts
```

## Results

- Live UIA suite: **5 passed in 5.10s** (`test_live_uia_capabilities`, `test_live_uia_observe_reads_fixture`,
  `test_live_uia_pid_is_authoritative`, `test_live_uia_workflow_exact_approval_single_submit`,
  `test_live_uia_stop_revokes_helper_lease_and_pre_stop_ticket`).
- Full suite (helper built, live test not opted in): **107 passed, 9 skipped** on each of 10 consecutive
  runs after the vault fix. Before that fix, 1 of 7 runs failed `tests/test_ui.py::test_keyboard_workflow_confirm_and_complete`
  with `PermissionError: [Errno 13] Permission denied: '...\vault\tasks\task-...\checkpoint.md'`.
- pyflakes: clean. Release build: no warnings after the narrowing fixes.
- Protocol smoke (as in CI): `hello` -> `{"helper":"windows-uia","ok":true,"os":"windows","session":"desktop","version":1}`,
  `capabilities`, `shutdown` -> `{"bye":true}`.

## Workflow steps

| Step | Result | Evidence |
|---|---|---|
| Capabilities | pass | `windows-uia`: structural_read, semantic_action, screen_capture, keyboard_input, focus_observation supported; pointer_input, user_input_observation, overlay, offline_speech unavailable. Report validates against the strict `CapabilityReport`. |
| Observe / read fields | pass | UIA tree of the real window (pid of the interpreter that owns it): label `Record TE-3001 status: Draft`, textboxes `Project`/`Hours`/`Notes` (empty, `set_value`), password `Approver PIN` (`protected`, value never read, no `set_value`), button `Submit` (`invoke`); record `TE-3001: Draft`; bounds on all controls. Extra UIA nodes: an unnamed wrapper (`unknown`), title-bar `System` menu and Minimize/Maximize/Close buttons. |
| PID targeting | pass | Same title with a different pid (the test process) -> `target window not found`; no title fallback. |
| Fill | pass | `Project=Apollo`, `Hours=8` via `ValuePattern.SetValue`; receipts `known_ok`; broker verification `field_value_equals` pass after each write. |
| Independent read-back | pass | A second helper process with a new session key read `Project=Apollo, Hours=8, Notes='', Approver PIN=None (protected), status Draft`; WGC capture `02-after-fill.png` shows the values. |
| Exact approval | pass | Challenge `invoke 'Submit' \| button 'Submit' in 'Friday time entry' \| TE-3001: Draft`; effects file absent before approval. |
| Submit exactly once | pass | One `InvokePattern.Invoke`; effects file == `[{"record":"TE-3001","payload":{"Project":"Apollo","Hours":"8","Notes":""}}]`; a repeated approval is a no-op and the file still has 1 record. |
| Record state | pass | Broker verification `record_state_equals Submitted`, `record_identity_unchanged TE-3001`; fresh helper read `Record TE-3001 status: Submitted`; `03-after-submit.png`. |
| Stop / revoked ticket | pass | Ticket issued and helper lease synced before stop; after `TaskRunner.stop`: broker stopped, lease token `None`, adapter's pushed lease `None`; dispatching the pre-stop ticket directly to the helper -> `lease revoked`; late approval -> `PAUSED`; no effects file; fresh read shows `Draft`. |
| Screen capture / OCR | pass (with OCR error) | WGC window capture 422x332 for before-fill, after-fill, after-submit. Windows.Media.Ocr misreads `TE-3001` as `TE-3DOI`; UIA is authoritative and OCR stays untrusted data. |

## Failures found and fixed (commit `6c0c0ce`)

1. **Capability report rejected.** The helper added a top-level `local_ocr` key; the coordinator's
   strict `CapabilityReport` raised `local_ocr: Extra inputs are not permitted`, so every capability
   showed as unavailable. OCR availability now goes in the `screen_capture` reason.
2. **PID was not authoritative.** Window lookup matched `pid OR title`, so a target with a wrong pid
   could bind to a same-titled window of another process. A pid now restricts matching to that process.
3. **venv redirector pid.** `.venv\Scripts\python.exe` starts the base interpreter as a child that owns
   the Qt window, so `Popen.pid` is not the window's pid. The live test resolves the child
   (Toolhelp32 snapshot) and targets it explicitly.
4. **Stdio encoding.** Helper pipes now decode as UTF-8 regardless of the ANSI code page.
5. **MSVC C4267/C4244** narrowing warnings in the HMAC compare and SendInput key map.
6. **Vault sharing violation (shared code, Windows only).** `os.replace` of a checkpoint while the UI
   thread reads it raises a transient `PermissionError` on Windows; read/replace now retry briefly on `nt`.

## Not covered

- Windows 10/11 client SKUs, ARM64, multi-monitor/high-DPI scaling, and the Medium-integrity/UIPI path.
- Keyboard injection (`SendInput`), focus events and pointer input were not exercised against the fixture.
- Narrator/NVDA with Sentinel's own UI.
- The Sentinel GUI / CLI driving the native surface end to end (the test uses the same coordinator classes directly).
