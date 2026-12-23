# Implementation status and evidence

Updated December 23, 2026. “Implemented” means code is present in this preview; it does not mean generally qualified, production ready or universally accessible.

## BYOK setup and task processing

A new setup path prepares local speech/speaker assets and an independent Chromium browser with `npm run setup`. In Settings, API task assistance can use the tester's key for computer interpretation, meeting analysis and source-verified recall without Ollama. It explicitly shares relevant screen observations/screenshots, transcript excerpts and preferences; vault passages retain their separate consent gate. Local task mode remains the default and keeps the original Ollama paths. Docker is optional for the dedicated Linux desktop; the standalone browser does not run general desktop applications or provide an OS sandbox.

Saving a key probes conversation/tool requests, reasoning, structured image output and live voice setup. Alternative advertised/configured models are tried within bounded limits. Successful routes are cached locally with a key fingerprint; another key cannot inherit a verified profile. This is capability setup, not a guarantee that every output is correct or that provider quotas remain available.

Verification on December 12, 2026: the actual setup command downloaded speech, speaker and browser assets and built successfully on macOS. A real synthetic API smoke passed model access, exact-source recall, meeting notes/first-person clarification/Brain export, and a real browser inspection without Docker or Ollama. Only synthetic content and example.com were used. Voice verification was a live setup handshake, not a newly recorded conversational audio-quality evaluation. Unit tests also verify opt-in routing, key isolation, cancellation propagation, key-change races and vault sharing. Other OS installation paths and another person's provider account have not been tested.

## Skills and open-source attribution

Vercel Labs `skills` 1.10.1 supplies directory search and pinned source/install APIs. Sentinel adds a Skills view, voice/text discovery and reviewed-skill tools, complete source/license preview, app-scoped installation, enable/disable and content-hash checks. It runs no imported supporting scripts. A skill requiring an unconnected service does not make that service available. Full skill creation and validated automation recipes remain planned.

A real temporary installation of upstream `vercel-labs/skills` → `find-skills` was reviewed at its exact commit, installed with the Vercel library, read for agent use and disabled. The model key is not needed or shared for this integration. Directory search contacts skills.sh; repository review contacts GitHub. Tests cover unreviewed installs, changed instructions, private/local-source rejection, preserved licensing and disabled skills.

[CREDITS](../CREDITS.md) describes how projects are used or adapted. [DEPENDENCIES](DEPENDENCIES.md) includes all locked packages; the license collection preserves installed-package notices. Local downloaded model cards remain alongside their assets. The dependency's older archive library is overridden with tar 8.1.5; npm audit reported zero vulnerabilities after this scoped change.

Web search now tries Bing's public RSS endpoint before browser-page extraction. Live RSS returned eight source links on this machine. Browser search pages alone failed during testing; provider-backed search probes also encountered account quota limits and are not the shipped path. Public search service availability and relevance are not guaranteed.

## Implemented preview

- React/Vite voice-first Talk page, fog orb, phone controls, compact connected-call UI, optional text/transcript and local wake worker.
- Swift macOS orb/context companion with bounded accessibility observations and attempted prior-application activation.
- Dedicated Chromium and optional Docker Linux workspace; chosen local/hosted specialist; search, typed actions, approval binding, serialized dispatch, stop and restart handling.
- SQLite conversation persistence, cross-conversation lexical recall, My Sentinel preferences and reviewed vault note writes.
- Scoped Obsidian Markdown indexing, explicit-link Brain graph, filters, neighborhood exploration and connection-list alternative.
- Local meeting transcription worker, local or explicitly hosted note analysis, source-linked first-person clarification questions, invitation cues and linked note/transcript export.
- Local speaker segmentation/embeddings, tentative name evidence, manual correction, explicit opt-in persistent profiles and forget controls.
- Shared identity instructions describing Sentinel's accessibility purpose and individual terminology.

Details, setup and failure behavior: [LOCAL-DEVELOPMENT](LOCAL-DEVELOPMENT.md).

## Verification for this publication

| Check | Result | Scope |
| --- | --- | --- |
| `npm test` | 62 passed, 0 failed | Local unit/integration fixtures covering tools, approvals, cancellation, persistence, memory, graph, meeting evidence/export and speaker/name handling. |
| `npm run build` | Passed | Production browser bundle from the published source. |
| `SENTINEL_DOCS_BROWSER=chrome npm run docs:screenshots` | Eight captures; no page errors | Real UI with synthetic database/vault/meeting data; desktop and 390-pixel layout. No live service, microphone or computer task. |

Local publication environment: Node 24.22.2, Vite 8.4.2, Playwright 1.66.0 and installed Chrome on macOS. Screenshot reproduction supports Playwright Chromium or an installed Chrome channel. Images and descriptions are in [UI-GALLERY](UI-GALLERY.md).

Earlier local development recorded real browser/search, live voice delegation, native orb controls and synthetic/public-audio speaker smoke checks. Those integration checks were **not rerun in full for this update**. No personal recordings or vault data accompany the repository.

## Combined version, December 23, 2026

This version adds access help ([ACCESS-HELP](ACCESS-HELP.md)), visible full-screen search, the desktop bridge, the approval and privacy hardening from PR #5, and the AI team workflow.

| Check | Result |
| --- | --- |
| `npm test` | 94 passed, 0 failed |
| `npm run build` | Passed |
| `node scripts/smoke-access.mjs` | Passed in Chromium 160 with synthetic pages |
| `node scripts/smoke-visible-search.mjs` | Failed once because full screen was not confirmed in time, then passed six runs in a row |

Run on macOS 27.2 with Node 24.22.2. Not tested for this version: live voice, a live model or public website, VoiceOver or other screen readers, the macOS companion, Docker, Windows and Linux.

Computer tasks are checked before they are called done: a separate check compares the request with a fresh look at the screen, and a result it cannot prove is reported as not finished or not confirmed (task C2, `npm run smoke:verify`). Known gaps: the check reads text, not pictures, so picture-only screens are reported as not confirmed. Sentinel cannot press or type in the user's own Mac apps (task C1).

## Outstanding requirements

- Complete native control, capture and assistive-technology certification on macOS, Windows and Linux.
- Verified Citrix/enterprise workflows, exact previous-window/tab restoration and universal screen awareness.
- Actual personalized screen-reader reading order, switch scanning and comprehensive VoiceOver/NVDA/Narrator/Orca evaluation.
- Skill creation, validated application recipes, full orchestrator/sub-agent roles, Gmail/external-tool connectors and plugin marketplace.
- End-to-end model independence, entirely local live conversation and validated native full-duplex multimodal inference.
- Accessible account sign-in, multi-user service isolation and signed-in web/desktop delivery.
- Standalone tablet/Android operation, optional hardware assembly, battery/thermal/latency tests and carrier/USB compatibility.
- Signed distribution, production support matrix, comprehensive security/privacy qualification and participant evaluation.

## Known limits to retain

Current live voice/text uses a hosted adapter; local hosting does not mean offline conversation. Reading-order preferences are remembered but do not automatically restructure every screen. Vault retrieval uses lexical full-text matching. A graph is based on explicit links, not inferred semantic relationships. Existing external conversations require deliberate imports; an imported planning summary is not a complete transcript.

Meetings process either microphone or shared-tab audio, not both together. Chunking, recognition and local analysis introduce delay; overlap, names and missing steps can be missed. Confirmed speaker/transcript attribution updates Brain source labels, but previously generated note prose can retain an old name until corrected or regenerated. Saved speaker fingerprints are local biometrics and not identity proof.

The hardware proposal's small model supports turn-based streaming/cancellation; a separate listening process is proposed for interruption. Native full-duplex performance on the inexpensive tablet has not been demonstrated. Price estimates are dated research and exclude tax/shipping/service and some compatibility-dependent adapters.
