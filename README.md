# Sentinel AE

**An accessibility tool that meets you where you are.**

> **Try the local preview — bring your own API key.** Run the setup command, add your own supported key in Settings, and choose API task assistance for voice, browser work, meeting notes and recall without Ollama. No dedicated hardware purchase is required. [Start testing](#test-with-your-own-api-key).

Sentinel Accessibility Engine helps people understand, remember and act within systems that would otherwise exclude them. It is built around voice, contextual screen awareness, personal access preferences and a computer workspace of its own.

**Status: local development prototype.** This repository now includes the React/Node application, a macOS context/orb companion, local meeting and memory services, and tests. The portable hardware is a researched proposal. Neither the complete cross-platform product nor the portable device has been qualified for release.

## Why I’m building Sentinel

My two-year IT degree took almost seven years. The coursework wasn’t the hard part. The systems weren’t built for someone who sees the way I do.

I’d made a promise to myself, to my husband, to my family, and before God that I would finish, no matter what. So I kept going, year after year, and graduated with high honors.

That promise didn’t end at graduation. It became the reason I’m building Sentinel AE: so the next person doesn’t have to fight that hard just to begin.

I’m a blind, low-vision guy, vibe coding my own tools to bridge the gaps in a visual world. Sentinel is how I’m turning that experience into something useful: a tool that meets people where they are, helps them understand what’s happening, and gives them a way to act.

![Sentinel Talk screen: a glowing fog orb, prominent Call Sentinel button, microphone-off status, optional hands-free control and text alternative.](docs/images/talk-desktop.png)

*Actual application UI, captured with disposable synthetic data. No microphone or live model connection was used. [Full screenshot gallery and text descriptions](docs/UI-GALLERY.md).*

## What is in the prototype

| Area | Current implementation | Important boundary |
| --- | --- | --- |
| Voice-first interface | Talk landing page, phone controls, animated fog orb, optional transcript/text, local wake detection. | Live conversation uses a configured hosted service. Wake reliability is not qualified. |
| Work context | macOS floating orb, compact call controls, bounded native accessibility observations. | Prior-application restoration is attempted; exact window/tab restoration and host-app input are not implemented. |
| Own computer and browser | Dedicated Chromium browser, optional Docker Linux desktop, web search, chosen local/hosted specialist and serialized action queue. | Dedicated browser works without Docker; Linux desktop applications use optional Docker. Host control and Citrix remain unverified. |
| My Sentinel | Voice-led introduction, confirmed preferences and recall of captured conversations. | Remembering a reading-order preference does not yet implement a universal contextual screen reader. |
| Obsidian Brain | Scoped Markdown vault connection, local retrieval, linked-note graph and accessible connection list. | Explicit note links drive the graph; retrieval is lexical, not semantic embeddings. |
| Meetings and training | Local transcription, local or hosted draft notes, first-person clarification questions, invitation cues, linked Brain export. | Chunk/model latency applies. Questions are not automatically spoken into meetings. |
| Speaker attribution | Local turn/overlap analysis and voice embeddings, tentative name clues, corrections, opt-in remembered profiles. | Unknown/overlapping speakers remain uncertain; no identity guarantee. |

![Brain view showing connected synthetic notes, graph navigation and an accessible connection list.](docs/images/brain.png)

![Meeting view showing a saved synthetic training session, speaker attribution and a first-person clarification question.](docs/images/meetings.png)

## Software first: use the device you already own

The main delivery goal is **a signed-in Sentinel application**, with an approved local companion for deeper computer access. People should not need to buy a dedicated device to use Sentinel. Web access can provide the account and service experience; native screen/input access needs the appropriate companion and permissions. Account sign-in and multi-user deployment are planned, not part of the present loopback preview.

Offer three paths: **software only**, **software with a small companion controller**, and **standalone portable AI hardware**. A small companion can leave processing on a paired computer; the standalone device has to carry its own compute and battery. These delivery options are planned. See [software-first delivery and cost strategy](docs/SOFTWARE-DELIVERY.md).

## Optional portable hardware: eyes, ears and hands

For environments where a hardware approach is useful and permitted, the proposed device combines a small battery-powered tablet, local AI and a hardware computer-control bridge. It should capture the actual work screen, listen to the user and meeting audio, and operate keyboard/mouse input without installing Sentinel on the target computer.

The current lower-cost research baseline is an **8 GB physical-RAM Headwolf FPad5** plus **NanoKVM-USB** and connection accessories: approximately **$190–230** before tax, shipping, cellular service and target-specific adapters. This is an engineering estimate, not a tested kit or buying recommendation. Reusing a compatible tablet may reduce cost.

LFM3-Omni-2B is a candidate small local voice/vision model. Its documented realtime interface is turn-based with cancellation. The proposed independent listening worker would support interruption while speech or screen work runs. This must not be confused with a verified native full-duplex LLM. Model adapters should remain replaceable; the present application is not yet model agnostic end to end.

Read the [hardware proposal, sources, compatibility gaps and acceptance tests](docs/HARDWARE.md). No Android port, battery/thermal measurements, universal USB-C connection or hardware validation is claimed.

## Test with your own API key

1. Follow the local preview commands below, then open [Sentinel](http://127.0.0.1:4317/).
2. Open **Settings**, enter your own API key, and select **Save settings**. You can also use the local [key setup page](http://127.0.0.1:4317/setup).
3. Choose **Use my API key for task assistance** to use your key for screen observations, screenshots, meeting transcript analysis and recall. This is an explicit sharing choice and may incur provider charges. Vault passages still require separate consent in My Sentinel. Keep **Local models on this computer** if you prefer Ollama.
4. Saving a new key automatically checks text, reasoning, image/structured output and live voice access. Sentinel tries alternative models if a candidate is unavailable, and remembers successful routes for that key. Check **Connection readiness**, then choose **Call Sentinel** and allow microphone access.
5. A dedicated browser launches without Docker. Connect a vault in My Sentinel to explore Brain and save meetings there. Local speech and speaker assets are installed by the setup command; microphone/tab sharing still needs browser permission.
6. Share useful results or access barriers through [the contribution guide](CONTRIBUTING.md). Use synthetic examples when sharing screenshots or transcripts.

**Supported key today:** the existing conversation adapter requires a Google Gemini API key with access to the configured text and live-audio models. Other providers' keys are not interchangeable yet; model-agnostic adapters remain planned. Automatic setup checks actual candidate requests with your key; it cannot grant provider access or remove quotas. Each tester uses their own provider account, quotas and any applicable usage charges. No shared project key or API credit is included.

The creator's installation will continue using its existing configured API key while the hardware implementation develops. Local hardware inference remains an optional development track; it is not a prerequisite for trying the current app.

Keys are saved server-side in the ignored local `.env.local` file. Do not add keys to issues, screenshots, vault notes or commits. This is a local single-user preview; account sign-in and public multi-user hosting are not implemented. BYOK does not make hosted conversation offline. Local computer, meeting and speaker features have the additional prerequisites listed below.

## Run the local preview

Requires Node.js 24 or newer. Run from the repository root:

```sh
npm ci
npm run setup
npm start
```

Open **http://127.0.0.1:4317/**. Configure the conversation service in Settings for live voice/text. Credentials stay in the ignored local environment file; never commit it. Without credentials, local UI, vault exploration and other non-hosted features remain available when their dependencies are prepared.

`npm run setup` prepares wake recognition, meeting speech, speaker models, Chromium and the UI in one command. Downloads need an internet connection and disk space; Linux may require browser system libraries. If interrupted, run it again to reuse completed assets. Node is still required for this source preview. A signed graphical installer is not yet available.

Advanced/local options:

```sh
# Local wake phrase and meeting transcription assets (downloads)
npm run prepare:wake
npm run prepare:meeting

# Local speaker segmentation and voice embeddings (downloads)
npm run prepare:speakers

# Rebuild after preparing browser model assets
npm run build

# Dedicated Linux desktop/browser: requires Docker Desktop
npm run computer:start

# Optional macOS orb/context companion: requires Swift toolchain
node scripts/build-companion.mjs
```

In **local task mode**, computer interpretation, meeting analysis and memory answers require the configured Ollama model. **API task assistance** uses the tester's key for these roles and does not require Ollama. Defaults and environment overrides, platform permissions, capture limitations and all feature workflows are documented in [local development](docs/LOCAL-DEVELOPMENT.md). The current desktop model is not assumed to fit the proposed tablet.

The server binds to loopback. The dedicated browser uses a fresh session with no personal browser profile; it is not the optional Linux desktop or an OS sandbox. Desktop apps and broader native computer control retain their separate requirements. Responsive mobile screenshots show layout only; they do not establish a phone deployment or access to desktop-native services from a phone.

## Architecture and product direction

```mermaid
flowchart LR
    User[Voice or optional text] --> UI[Sentinel UI and orb]
    UI <--> Conversation[Configured conversation service]
    Conversation --> Broker[Typed tools and action broker]
    Broker --> Computer[Dedicated Chromium or optional Linux desktop]
    Computer --> Specialist[Explicit local or hosted task specialist]
    Broker <--> Memory[My Sentinel and conversation memory]
    Memory <--> Vault[Selected Obsidian Markdown vault]
    Vault --> Brain[Brain graph and accessible list]
    Audio[Meeting audio] --> Speech[Local transcription and speaker workers]
    Speech --> Notes[Local or hosted notes and first-person questions]
    Notes --> Vault
```

The original macOS, Windows and Linux release objective remains. This development preview does not satisfy those platform gates. The expanded direction includes configurable reading order, a skill creator, reusable workflows, orchestration/sub-agents, external-tool plugins and portable local inference. Those remain clearly separated from the implemented preview.

- [Current product direction and requirements](docs/PRODUCT-DIRECTION.md)
- [Implementation status and verification](docs/STATUS.md)
- [UI gallery and screenshot reproduction](docs/UI-GALLERY.md)
- [Software-first delivery](docs/SOFTWARE-DELIVERY.md) and [optional hardware design](docs/HARDWARE.md)
- [Architecture decision: current preview and original PRD](docs/decisions/0001-local-preview.md)
- [Original product requirements](docs/PRD.md), [roadmap](docs/ROADMAP.md), [platform requirements](docs/PLATFORMS.md)
- [Integration references](docs/REFERENCES.md) and [coding instructions](AGENTS.md)

## Privacy and verification

Chats and captured meeting text persist locally. Live conversation and confirmed preferences use the configured hosted conversation service; selected vault passages are shared only when the separate setting permits it. In API task mode, relevant screen observations/screenshots, meeting excerpts and preferences are sent to the configured provider. In local task mode they stay with local specialist services. Speaker embeddings and raw meeting audio remain local and are not included in Brain exports. Remembered named voice profiles require explicit permission. See the development guide for retention, correction and deletion limits.

```sh
npm test
npm run build
```

For this publication, **62 tests passed**, the production build passed, and eight screenshots were captured from the real UI using synthetic fixtures without page errors. A real synthetic BYOK smoke check is also available with `npm run smoke:byok` (uses your configured key and provider quota). These checks do not certify assistive-technology interoperability, live meeting accuracy, Citrix, hardware performance or all three operating systems. See [the evidence and limitations](docs/STATUS.md).

## Skills: powered by Vercel Labs

Sentinel integrates [Vercel Labs Skills](https://github.com/vercel-labs/skills) (`skills` 1.10.1, MIT) for discovery and installation. The new **Skills** view adds voice access, complete source/license review, commit-pinned installation, original attribution and enable/disable controls. Reviewed instructions are available to the voice/text agent through `find_skills`, `list_skills` and `read_skill`. Supporting scripts are not executed, and a skill cannot grant unavailable connectors or bypass action approvals. See [how Sentinel repurposes the project](CREDITS.md#vercel-labs-skills-discovery-adapted-for-sentinel).

All projects used deserve credit. [CREDITS](CREDITS.md) explains the integrations, downloaded model provenance and research references. [DEPENDENCIES](docs/DEPENDENCIES.md) records the full locked software inventory; [third-party notices](public/third-party-licenses.txt) preserves installed-package license/copyright texts. Credits are also available inside Settings and About.

## Help shape Sentinel

Better approaches are welcome. We need help with accessible interaction, local voice performance, smaller and cheaper KVM hardware, native platform access and dependable skills. Share the problem, your proposed solution and what you have actually tested. See [contributing](CONTRIBUTING.md) and the [compact hardware and industrial design brief](docs/DESIGN.md). The brief describes an ambition; there is no custom Sentinel PCB or validated enclosure yet.

## Licensing

Sentinel's original code and documentation are open source under the [Apache License 2.0](LICENSE). Dependencies, referenced hardware projects and downloaded models retain their respective licenses; they are not relicensed by this repository. `requirements.in` is retained as the original Python architecture input, not the installer for this Node/React preview.
