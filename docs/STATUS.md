# Implementation status and evidence

Updated December 12, 2026. “Implemented” means code is present in this preview; it does not mean generally qualified, production ready or universally accessible.

## Implemented preview

- React/Vite voice-first Talk page, fog orb, phone controls, compact connected-call UI, optional text/transcript and local wake worker.
- Swift macOS orb/context companion with bounded accessibility observations and attempted prior-application activation.
- Docker Linux computer and Chromium workspace; local specialist; search, typed actions, approval binding, serialized dispatch, stop and restart handling.
- SQLite conversation persistence, cross-conversation lexical recall, My Sentinel preferences and reviewed vault note writes.
- Scoped Obsidian Markdown indexing, explicit-link Brain graph, filters, neighborhood exploration and connection-list alternative.
- Local meeting transcription worker, local note analysis, source-linked first-person clarification questions, invitation cues and linked note/transcript export.
- Local speaker segmentation/embeddings, tentative name evidence, manual correction, explicit opt-in persistent profiles and forget controls.
- Shared identity instructions describing Sentinel's accessibility purpose and individual terminology.

Details, setup and failure behavior: [LOCAL-DEVELOPMENT](LOCAL-DEVELOPMENT.md).

## Verification for this publication

| Check | Result | Scope |
| --- | --- | --- |
| `npm test` | 53 passed, 0 failed | Local unit/integration fixtures covering tools, approvals, cancellation, persistence, memory, graph, meeting evidence/export and speaker/name handling. |
| `npm run build` | Passed | Production browser bundle from the published source. |
| `SENTINEL_DOCS_BROWSER=chrome npm run docs:screenshots` | Six captures; no page errors | Real UI with synthetic database/vault/meeting data; desktop and 390-pixel layout. No live service, microphone or computer task. |

Local publication environment: Node 24.22.2, Vite 8.4.2, Playwright 1.66.0 and installed Chrome on macOS. Screenshot reproduction supports Playwright Chromium or an installed Chrome channel. Images and descriptions are in [UI-GALLERY](UI-GALLERY.md).

Earlier local development recorded real browser/search, live voice delegation, native orb controls and synthetic/public-audio speaker smoke checks. Those integration checks were **not rerun for this publication**. No personal recordings or vault data accompany the repository.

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
