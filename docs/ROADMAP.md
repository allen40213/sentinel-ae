# Sentinel AE Implementation Roadmap

The repository currently contains requirements and engineering guidance. Each milestone below requires observable evidence before its status changes to complete.

The product goal is full task assistance on **macOS, Windows, and Linux**. Platform previews may be delivered separately, but the first general release requires qualified browser and native desktop workflows on all three operating systems. See [Platform support](PLATFORMS.md).

| Milestone | Status | Deliverables | Completion gate |
| --- | --- | --- | --- |
| M0 Project foundation | Complete | README, PRD, platform plan, dependency input, roadmap, coding instructions. | Public GitHub repository created and published project files verified against the prepared originals. |
| M1 Platform feasibility on macOS Windows and Linux | Planned (runs in parallel with M2; see ADR 0001) | Shared accessible shell; macOS AX/ScreenCaptureKit/Vision; Windows UIA/GraphicsCapture/local OCR; Linux AT-SPI/portal/PipeWire/local OCR; transforms, offline speech, and local inference. | Capture/OCR/model smoke tests and documented consent/input behavior on every required platform; no platform removed when an implementation spike fails. |
| M2 Safe orchestration | In progress: platform-independent safety core started (`src/sentinel_ae/core`) | Contracts, task state machine, action broker, confirmation, stop, journal, crash reconciliation. | Policy tests block expired/mismatched approvals and duplicate uncertain writes; stop does not depend on a model. |
| M3 Verified computer use on all three operating systems | Planned | Chromium and native fixtures per OS, scene graph, semantic targets, bounded coordinate fallback, verifier. | PRD grounding, task completion, verification, and failure-path gates pass separately on macOS, Windows, and certified Linux sessions. |
| M4 Accessible presentation and memory | Planned | Accessible spatial navigator, composable preferences, local vault, summaries, resume. | Keyboard, VoiceOver, NVDA/Narrator, Orca, and selected mobility configurations tested; deletion and memory provenance tests pass on each OS. |
| M5 Enterprise recipes | Planned | Authorized application pilot, local inspection adapters, hook maps, version invalidation. | Evidence-backed recipes pass five repetitions, error/layout tests, and application-specific qualification. |
| M6 Participant pilot | Planned | Formative evaluation, packaging, support matrix, privacy and performance report. | Participant findings addressed and declared release gates pass. |

## Sequencing decision

The safety core in M2 is plain Python with no native dependencies, so it starts first and runs in parallel with M1 rather than waiting for all three platform spikes. Native adapters then plug into contracts that are already tested. This does not reduce any platform requirement. See [ADR 0001](decisions/0001-safety-core-before-native-feasibility.md).

## First engineering tasks

0. **Started:** safety core contracts, approval binding, execution lease, model-free stop, state machine, and action journal, with a model-free test suite. See `src/sentinel_ae/core` and `tests/`.
1. Write architecture decisions for the shared core, three native adapter boundaries, and distribution models. Prove macOS TCC, Windows UIA/capture/integrity, and Linux AT-SPI/portal consent without bypassing platform protections.
2. Resolve `requirements.in` per selected OS/architecture, create separate hash locks, and archive exact browser and local OCR builds.
3. Add native fixtures for each OS and a local web fixture with stable record identities and fake external effects.
4. Implement typed Observation, SceneNode, ActionPlan, ApprovalChallenge, ActionReceipt, and VerificationResult contracts with schema tests.
5. Implement a model-free action broker and stop path. No agent gets direct input credentials or shell access.
6. Establish offline text/image smoke tests for the CPU baseline and each selected accelerator before choosing pilot models. Metal applies to macOS; Windows/Linux accelerator builds receive their own tests.

## Engineering ownership

The product owner sets supported workflows and publication decisions. Platform engineering owns native capture and permissions; ML engineering owns grounded interpretation and model evaluation; automation engineering owns execution and verification; accessibility engineering owns modality behavior and participant testing. These are required responsibilities, not currently assigned personnel.

## Release evidence

A release must include the certified support matrix, artifact hashes and licenses, test corpus and results, known limitations, privacy/egress evidence, accessibility testing, and recovery procedures. Demonstration videos and screenshots must use synthetic or explicitly approved data.
