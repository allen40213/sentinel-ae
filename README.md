# Sentinel AE

## Sentinel Accessibility Engine

**A proposed local accessibility engine that preserves spatial context and helps people operate web and desktop interfaces.**

Sentinel AE combines accessibility trees, screen capture, local OCR, and local vision models to answer two practical questions: **What is on this screen, and how can I complete my task?** It translates user intent into bounded actions with explicit state checks, accessible feedback, and confirmation before consequential changes.

**Project owner:** [Allen Horn](https://github.com/allen40213)  
**Status:** Architecture and product requirements. The engine has not yet been implemented or benchmarked.

## Why this project exists

Sequential speech is essential for many people, but complex visual interfaces can force users to hold layout and navigation context in working memory. Sentinel AE aims to reduce that burden through spatial summaries, direct navigation, persistent task context, and user-selected presentation modes. It supplements existing assistive technology, including VoiceOver.

Descriptions preserve the application's original labels and distinguish observed content from inferred meaning. For example: “The navigation panel is on the left. The main panel contains three requests. The selected request has a Submit button at the lower right.”

## Planned capabilities

| Capability | Intended behavior |
| --- | --- |
| Dual stream introspection | Fuse macOS accessibility or browser DOM/AX structure with ScreenCaptureKit frames, Vision OCR, and local visual interpretation. |
| Intent driven computer use | Turn a goal into an inspect, act, and verify workflow with bounded recovery. |
| Accessibility adaptation | Offer spatial speech, high contrast focus, simplified steps, keyboard and switch access, and alternatives to dragging. |
| Local recursive memory | Keep user-approved preferences, task checkpoints, and verified application recipes in a local vault. |
| Enterprise inspection | Build versioned action maps from authorized runtime observations, with optional Craft Anything and Reverse Engineer Anything adapters. |

## Proposed architecture

```mermaid
flowchart TD
    User[User goal and preferences] --> Coordinator[Local Python coordinator]
    Native[Native macOS bridge] --> Observation[Timestamped spatial scene graph]
    Browser[Playwright and CDP] --> Observation
    Vision[Vision OCR and local VLM] --> Observation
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

- [Product requirements and engineering handover](docs/PRD.md)
- [Implementation roadmap and milestone gates](docs/ROADMAP.md)
- [Platform and inspection integration references](docs/REFERENCES.md)
- [Instructions for coding assistants](AGENTS.md)
- [Python dependency input](requirements.in)

## Development starting point

The first implementation target is an Apple Silicon Mac, Python 3.11 or newer, a native Swift accessibility and capture helper, a local llama.cpp server with Metal acceleration, and a dedicated Chromium automation profile. The PRD defines setup commands, service contracts, confirmation behavior, and release criteria.

`requirements.in` describes the initial Python dependency set. It is not a validated release lock, and installing it does not produce a working Sentinel AE application. The first milestone must generate and verify a dependency lock on the selected macOS and Python versions.

## Privacy and control

The proposed default keeps screen frames, OCR, model inference, user preferences, and inspection evidence on the device. Raw frames remain in a bounded memory buffer unless the user explicitly enables an evidence export. The engine pauses for credentials and protected screens, supports an accessible emergency stop, and requires specific confirmation for irreversible or externally consequential changes.

## Contributing and licensing

The roadmap identifies the first engineering tasks. Accessibility requirements must be evaluated with people who use the relevant access methods. No software license has been selected for this project; public visibility alone does not grant a reuse license.
