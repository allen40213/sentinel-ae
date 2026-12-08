# Sentinel AE

## Sentinel Accessibility Engine

**A proposed local accessibility engine for macOS, Windows, and Linux that preserves spatial context and helps people operate web and desktop interfaces.**

Sentinel AE combines accessibility trees, screen capture, local OCR, and local vision models to answer two practical questions: **What is on this screen, and how can I complete my task?** It translates user intent into bounded actions with explicit state checks, accessible feedback, and confirmation before consequential changes.

**Project owner:** [Allen Horn](https://github.com/allen40213)  
**Status:** Development preview (not a release). The shared core, policy broker, accessible Qt navigator, fixtures, browser adapter, and Linux X11 helper run and are tested on Linux; the macOS and Windows helpers are written but not yet built or validated on those systems. See [setup](docs/DEV_PREVIEW.md) and [per-OS status](docs/STATUS.md). Not benchmarked.  
**Product goal:** Verified computer use and adaptive accessibility across **macOS, Windows, and Linux**. All three platforms are required for the first general release.

## Why this project exists

Sequential speech is essential for many people, but complex visual interfaces can force users to hold layout and navigation context in working memory. Sentinel AE aims to reduce that burden through spatial summaries, direct navigation, persistent task context, and user-selected presentation modes. It supplements existing assistive technology, including VoiceOver, NVDA, Narrator, and Orca.

Descriptions preserve the application's original labels and distinguish observed content from inferred meaning. For example: “The navigation panel is on the left. The main panel contains three requests. The selected request has a Submit button at the lower right.”

## Planned capabilities

| Capability | Intended behavior |
| --- | --- |
| Dual stream introspection | Fuse native accessibility or browser DOM/AX structure with platform screen capture, local OCR, and local visual interpretation on all three operating systems. |
| Intent driven computer use | Turn a goal into an inspect, act, and verify workflow with bounded recovery. |
| Accessibility adaptation | Offer spatial speech, high contrast focus, simplified steps, keyboard and switch access, and alternatives to dragging. |
| Local recursive memory | Keep user-approved preferences, task checkpoints, and verified application recipes in a local vault. |
| Enterprise inspection | Build versioned action maps from authorized runtime observations, with optional Craft Anything and Reverse Engineer Anything adapters. |

## Proposed architecture

```mermaid
flowchart TD
    User[User goal and preferences] --> Coordinator[Local Python coordinator]
    Native[macOS AX / Windows UIA / Linux AT-SPI adapters] --> Observation[Timestamped spatial scene graph]
    Browser[Playwright and CDP] --> Observation
    Vision[Platform capture, local OCR, and local VLM] --> Observation
    Observation --> Introspection[Introspection agent]
    Introspection --> Compliance[Compliance Mapping agent]
    Introspection --> Remediation[Remediation agent]
    Compliance --> Remediation
    Coordinator --> Remediation
    Remediation --> Broker[Policy and action broker]
    Broker --> Consent[Accessible confirmation when required]
    Consent --> Execution[One serialized action executor]
    Execution --> Verification[Self Healing Verification Loop]
    Verification --> Observation
    Vault[Local preference and recipe vault] <--> Coordinator
```

All four agent roles share structured contracts. Only the action broker can authorize execution; agents do not receive unrestricted mouse, keyboard, shell, or browser control. Local screen processing does not prevent an application from communicating with its own servers during an authorized workflow.

## Project documents

- [Development preview setup and run](docs/DEV_PREVIEW.md)
- [Implementation status by OS](docs/STATUS.md)
- [Architecture decisions](docs/adr/)
- [Product requirements and engineering handover](docs/PRD.md)
- [Implementation roadmap and milestone gates](docs/ROADMAP.md)
- [Platform support and adapter requirements](docs/PLATFORMS.md)
- [Platform and inspection integration references](docs/REFERENCES.md)
- [Instructions for coding assistants](AGENTS.md)
- [Python dependency input](requirements.in)

## Development starting point

The shared foundation is Python 3.11 or newer, an accessible Qt desktop interface, a local llama.cpp inference service, and a dedicated Chromium automation profile. Native adapters provide each operating system's accessibility, capture, input, and permission integration.

| Platform | Accessibility and capture | Local inference |
| --- | --- | --- |
| macOS | AXUIElement, ScreenCaptureKit, and Vision OCR. | Metal acceleration on Apple Silicon, with a tested CPU fallback. |
| Windows | UI Automation, Windows.Graphics.Capture, and local OCR. | Tested CPU baseline; CUDA or Vulkan acceleration on certified hardware. |
| Linux | AT-SPI2, PipeWire capture through desktop portals on Wayland, and local OCR; a separately tested X11 adapter. | Tested CPU baseline; CUDA or Vulkan acceleration on certified hardware. |

Platform development previews may arrive separately. A macOS-only preview does not satisfy the cross-platform product goal. The first general release requires verified browser and native desktop workflows on macOS, Windows, and a declared Linux desktop configuration.

`requirements.in` describes the shared Python dependency set. Hash-pinned per-platform locks are in `requirements/` (Linux x86_64/aarch64, macOS arm64/x86_64, Windows x86_64, Python 3.11). Only the Linux x86_64 lock has been installed and tested so far; the locks are development locks, not validated release manifests.

## Privacy and control

The proposed default keeps screen frames, OCR, model inference, user preferences, and inspection evidence on the device. Raw frames remain in a bounded memory buffer unless the user explicitly enables an evidence export. The engine pauses for credentials and protected screens, supports an accessible emergency stop, and requires specific confirmation for irreversible or externally consequential changes.

## Contributing and licensing

The roadmap identifies the first engineering tasks. Accessibility requirements must be evaluated with people who use the relevant access methods. No software license has been selected for this project; public visibility alone does not grant a reuse license.
