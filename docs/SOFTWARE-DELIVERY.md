# Software-first delivery

Product direction updated December 12, 2026: prioritize a signed-in application on hardware people already own. Dedicated hardware is an optional compatibility track, not a purchase requirement. Account sign-in and hosted multi-user delivery are not implemented in the current loopback prototype.

## Current simplified local preview

`npm run setup` prepares local speech/speaker assets and Chromium. Testers save their own key and can explicitly choose API task assistance for screen interpretation, meeting analysis and recall without Ollama. Connection checks choose accessible models for supported roles. The dedicated browser works without Docker; desktop applications retain the optional Linux guest. This is implemented source-preview setup, not account sign-in or a signed installer. See [ADR 0002](decisions/0002-byok-task-mode.md).

## Three delivery options

| Option | Where AI runs | Optional device and dependency |
| --- | --- | --- |
| Software only | Existing computer, or an explicitly selected remote service when necessary. | Existing microphone, headset, keyboard, switch or other supported access device. No dedicated Sentinel hardware required. |
| Software plus small companion | Existing computer or another paired processing device. | Candidate pocket/clip/desk controller with microphone, speaker/headset, tactile stop and a small display/orb. It does not need to house the LLM, but depends on the paired processor. |
| Standalone portable Sentinel | On the portable device as far as its tested resources permit. | Larger compute, memory and battery requirements. Optional external inference remains explicit. |

The small companion is a new design direction, not a selected product, measured dimension or priced bill of materials. Moving computation into software on an existing computer can reduce accessory size, heat and battery demand. It does not mean every model runs in a browser, nor that host restrictions disappear. A screen/control bridge is a separate optional component when direct software access is unavailable.

Keep these options behind common capabilities so individuals can combine voice, visual feedback, headphones, tactile controls and switch access as appropriate. Do not require someone to buy a custom accessory merely to get an essential software feature.

## Proposed experience

1. Sign into Sentinel through an accessible web or desktop application.
2. Complete the skippable My Sentinel introduction using the person's preferred communication method.
3. Connect selected notes, conversations and external services, with clear control over sharing and retention.
4. Use meetings, recall and connected-service workflows within the granted capabilities.
5. Add an approved local desktop companion when screen awareness and native keyboard/mouse control are needed. Report unavailable permissions and unsupported workflows plainly.

## Delivery layers

| Layer | Intended role | Current status |
| --- | --- | --- |
| Signed-in web application | Onboarding, preferences, conversations, notes, connected-service actions and supported browser-authorized audio/screen sessions. | Responsive UI exists locally; accounts, hosted isolation and remote deployment are planned. |
| Desktop application/companion | Local inference, screen/context adapters and permitted native computer input. | macOS context/orb helper exists; general host input and Windows/Linux helpers remain planned. |
| Optional hardware bridge | Capture/control route when software installation is unavailable and physical devices are permitted. | Researched only. It does not guarantee employer authorization or universal compatibility. |

A browser login alone does not provide arbitrary desktop control, unrestricted screen capture or universal system-audio access. An installed companion is a different deployment choice from the earlier no-host-install hardware requirement. Preserve the hardware route for those constrained environments instead of claiming the app eliminates their restrictions.

## Keep end-user cost down

Reuse the existing computer/tablet, microphone and screen. Keep routine transcription, recall, small-model inference and repeatable workflows local where the device can support them. Make external inference an explicit capability with usage controls rather than a mandatory continuous paid audio/video stream. Lightweight hardware may still need optional remote compute for difficult tasks; sign-in itself does not eliminate inference, hosting or support costs.

Use one orchestrator with bounded specialist roles and model-neutral capability adapters. Do not require several resident large models merely to implement sub-agents. Benchmark local workloads before setting a hardware floor or subscription price. No end-user pricing has been selected.

## Engineering work before a signed-in release

- Accessible authentication, session recovery and account management, with no essential visual-only challenge or typing-only path.
- Per-user data isolation and authenticated service APIs; the current loopback preview is not a multi-user hosted backend.
- Explicit separation of account identity, device-local data and optional synchronized memory. Signing in must not silently upload a local vault or speaker fingerprints.
- A paired, permission-scoped companion protocol with visible capture/control state, stop and revocation.
- Capability reporting for browser-only, companion-enabled and hardware-assisted sessions.
- Model routing, usage accounting, local performance gates and an accessible explanation of unavailable functions.
- Tests with relevant screen readers, keyboard/switch inputs, voice interruption and representative users on each declared platform.

See [PRODUCT-DIRECTION](PRODUCT-DIRECTION.md), [STATUS](STATUS.md) and the optional [HARDWARE](HARDWARE.md) track.
