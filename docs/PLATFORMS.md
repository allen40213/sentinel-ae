# Sentinel AE Platform Support

## Product goal

Sentinel AE must provide local accessibility intelligence and verified computer use on **macOS, Windows, and Linux**. The shared goal, policy, verification, and memory layers apply equally to all three. Native implementation differences belong behind adapters; they do not reduce Windows or Linux to browser-only support.

The project now includes a local React/Node preview with a Swift macOS companion and a Docker Linux guest. No operating system is certified for the complete release requirements yet. Development previews may arrive separately, while the first general release requires the common workflows below on all three operating systems.

## Current preview coverage

| Surface | Current state |
| --- | --- |
| macOS host | Local application and Swift orb/context helper implemented; general host input and full release qualification outstanding. |
| Dedicated Linux guest | Docker desktop/Chromium worker implemented. This is not certification of a user's Linux desktop session. |
| Windows host / Linux host | Native host adapters and assistive-technology qualification remain planned. |
| Mobile browser layout | Narrow-layout screenshots exist; loopback-only hosting and desktop dependencies remain. |
| Portable tablet/device | Research proposal only; no Android port or hardware benchmark. |

The Python/Qt table below specifies the original release architecture. The actual preview uses React/Node; see [ADR 0001](decisions/0001-local-preview.md) and [STATUS](STATUS.md).

## Initial certification targets

| Target | Proposed baseline | Required native coverage |
| --- | --- | --- |
| macOS | macOS 14 or newer; Apple Silicon; exact OS build and SDK pinned before pilot. | AXUIElement/AXObserver, selected-window capture, Vision OCR, semantic actions and permitted keyboard/pointer fallback. |
| Windows | A currently supported Windows 11 build on x86-64; exact build and SDK pinned before pilot. | UI Automation tree/events/control patterns, selected-window capture, local OCR, semantic actions and permitted input fallback. |
| Linux Wayland | Ubuntu 24.04 LTS GNOME Wayland; pin compositor, portal backend, PipeWire, and AT-SPI versions. | AT-SPI tree/events/actions, user-granted capture/input sessions, local OCR, stream-aware targeting and verification. |
| Linux X11 | A separately declared and tested Linux X11 session. | AT-SPI, X11 capture, semantic actions and XTest input within the session. |

Windows ARM64, Intel macOS, KDE, additional distributions, remote sessions, and further accelerator combinations need their own certification. “Linux supported” always identifies the tested desktop and session type.

## Native adapter implementation

### macOS

Implement a signed Swift helper using AXUIElement and AXObserver, ScreenCaptureKit, Vision, and permitted Quartz events. Keep app identity stable across upgrades and test TCC onboarding and revocation. Metal is the primary inference accelerator on Apple Silicon; CPU mode remains available for diagnostics and a qualified fallback.

### Windows

Implement a C++/WinRT helper using UI Automation COM interfaces for structure and control patterns. Configure COM threading, event subscriptions, call timeouts, process identity checks, and per-monitor DPI awareness explicitly. Use Windows.Graphics.Capture with a selected capture item and a bounded Direct3D frame pool. Normalize physical pixels and logical UI coordinates without assuming a fixed DPI.

Prefer UIA Invoke, Value, Selection, and other supported control patterns. Use SendInput only within permitted integrity boundaries. Secure desktop, UAC, protected content, and inaccessible higher-integrity processes produce a user handoff; the application must not elevate itself to bypass those limits.

### Linux

Implement a native Rust helper using the session accessibility bus and AT-SPI2, D-Bus desktop portals, and PipeWire. On Wayland, negotiate the actual portal interface and backend capabilities. Create a scoped ScreenCast or combined RemoteDesktop session, obtain the granted streams/devices, and close the session on stop or revocation. Use portal input APIs or supported EIS integration rather than global root-level injection.

AT-SPI semantic actions remain preferred. Do not assume an AT-SPI screen rectangle can be mapped to a portal stream without evidence. Resolve the relationship from stream metadata and supported desktop observations; abstain from coordinate input if the transform is unknown. Compositor policies may prevent arbitrary global focus queries, overlays, or passive input monitoring. Provide an accessible task panel and explicit control-session indicator instead of promising unsupported OS behavior.

The X11 backend uses a separate capture/input implementation and security model. XTest and X11 capture are not Wayland fallbacks. Do not request root, `/dev/uinput`, or disabling compositor protections to make a workflow pass.

## Shared runtime and local dependencies

| Layer | Shared implementation | Platform-specific requirements |
| --- | --- | --- |
| Coordinator | Python 3.11+, asyncio, typed Pydantic contracts. | Validated dependency lock per OS/architecture. |
| Accessible application | PySide6 Qt Widgets, explicit control names/roles, task navigator. | Qt accessibility plugins, native helper integration, and assistive-technology tests. Review Qt/PySide distribution obligations before packaging. |
| Browser automation | Playwright-managed Chromium and CDP. | Pinned browser binary and a separate local profile for each OS. |
| Inference | Local llama.cpp server and reviewed GGUF/projector artifacts. | Metal on macOS; CPU baseline on every OS; CUDA or Vulkan on separately certified Windows/Linux hardware. |
| OCR | Common text/geometry/provenance contract. | Vision on macOS; local Tesseract executable and pinned language data on Windows/Linux. |
| Speech | Local installed engines and voices, adjustable output. | macOS local speech; Windows installed local speech; Linux Speech Dispatcher/eSpeak NG or another reviewed local engine. Verify offline behavior and Qt plugin availability. |
| IPC | Authenticated, user-restricted local transport. | Unix domain sockets on macOS/Linux; current-user named pipes on Windows. |
| Memory | Local Markdown/YAML vault, SQLite journal and indexes. | FileVault/encrypted APFS, BitLocker/approved encrypted storage, or LUKS/approved encrypted storage. |

Install the engine and language data for Tesseract separately; `pytesseract` is only the Python wrapper. On the proposed Ubuntu target, the initial system dependency inventory includes `tesseract-ocr`, `tesseract-ocr-eng`, `libatspi2.0-dev`, `libpipewire-0.3-dev`, `pkg-config`, a working session D-Bus, and the matching desktop portal backend. Final package names and versions must be resolved against the certified distribution, then archived in its build manifest.

Windows builds need the selected Windows SDK, C++ build tools, the reviewed Tesseract distribution and language data, and the selected inference backend toolchain. macOS builds need the selected Xcode/Swift toolchain. None of these platform prerequisites is supplied by `pip install` alone.

## Required common workflows

Every general-release platform certificate must demonstrate:

1. Describe the active authorized interface using regions, controls, focus, and spatial relationships.
2. Navigate and fill a form using native semantics when available, with independently observed value checks.
3. Complete an explicitly confirmed fake external submission and verify the resulting record state.
4. Handle an unlabeled or visually grounded target through bounded fallback or a clear abstention.
5. Pause, stop, release held input, and resume through fresh inspection after an interruption.
6. Retain user-approved preferences and task checkpoints locally; delete records and derived indexes correctly.
7. Operate the Sentinel interface and approval prompts with keyboard and the platform screen reader.
8. Process screen content and inference without transmitting those payloads off device.

Run the PRD's policy, grounding, completion, verification, privacy, and latency tests separately on each OS. Report failures and abstentions by platform, not as a pooled result that hides an unsupported backend. Establish and publish CPU and accelerated model latency budgets during feasibility; the UI remains responsive and can stop inference at either speed.

## Assistive technology and interface differences

Test VoiceOver on macOS; NVDA and Narrator on Windows; and Orca on the certified Linux desktop. Test macOS Switch Control/Voice Control, Windows Voice Access and the selected keyboard/switch configuration, and the declared Linux keyboard/switch configuration. OS-native voice input can be optional when no suitable offline engine exists; keyboard/switch control and accessible confirmation are mandatory.

Global overlays, global shortcuts, passive user-input monitoring, and capture-source identity differ across desktops. Publish these as individual capabilities with an accessible fallback. The common product behavior is grounded task assistance, policy enforcement, and verifiable results, not identical low-level APIs.

## Release and packaging gates

Ship separately signed/notarized macOS artifacts, a signed Windows installer, and tested Linux packages for the declared desktop. Linux package format and sandbox permissions require a feasibility decision; do not assume Flatpak/AppImage packaging automatically grants AT-SPI, portal, overlay, or host-control access.

Archive per-platform dependency locks, helper builds, browser versions, OCR/language data, model manifests, license notices, privacy tests, and assistive-technology results. An installer completing successfully does not establish platform support. A single-platform preview remains explicitly labeled as such until all required platform certificates pass.
