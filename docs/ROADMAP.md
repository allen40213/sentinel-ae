# Sentinel AE Implementation Roadmap

The repository currently contains requirements and engineering guidance. Each milestone below requires observable evidence before its status changes to complete.

| Milestone | Status | Deliverables | Completion gate |
| --- | --- | --- | --- |
| M0 Project foundation | Complete | README, PRD, dependency input, roadmap, coding instructions. | Public GitHub repository created and all seven published files verified against the prepared originals. |
| M1 Platform feasibility | Planned | Signed Swift app/helper, permission flow, AX capture, ScreenCaptureKit, Vision OCR, display transforms, offline speech, local Metal model. | Reproducible capture/OCR/model smoke tests and documented permission behavior on the selected support matrix. |
| M2 Safe orchestration | Planned | Contracts, task state machine, action broker, confirmation, stop, journal, crash reconciliation. | Policy tests block expired/mismatched approvals and duplicate uncertain writes; stop does not depend on a model. |
| M3 Verified computer use | Planned | Chromium/native fixtures, scene graph, semantic targets, bounded coordinate fallback, verifier. | PRD grounding, task completion, verification, and failure-path gates pass. |
| M4 Accessible presentation and memory | Planned | Accessible spatial navigator, composable preferences, local vault, summaries, resume. | Keyboard/VoiceOver and selected mobility configurations tested; deletion and memory provenance tests pass. |
| M5 Enterprise recipes | Planned | Authorized application pilot, local inspection adapters, hook maps, version invalidation. | Evidence-backed recipes pass five repetitions, error/layout tests, and application-specific qualification. |
| M6 Participant pilot | Planned | Formative evaluation, packaging, support matrix, privacy and performance report. | Participant findings addressed and declared release gates pass. |

## First engineering tasks

1. Write a short architecture decision for the signed app/helper boundary and distribution model. Prove Accessibility and Screen Recording onboarding without attempting to bypass TCC.
2. Resolve `requirements.in` on the selected arm64 Python/macOS combination, create a hash lock, and archive the exact browser build.
3. Add a native fixture and a local web fixture with stable record identities and fake external effects.
4. Implement typed Observation, SceneNode, ActionPlan, ApprovalChallenge, ActionReceipt, and VerificationResult contracts with schema tests.
5. Implement a model-free action broker and stop path. No agent gets direct input credentials or shell access.
6. Establish the offline inference and image-understanding smoke tests before selecting the pilot model.

## Engineering ownership

The product owner sets supported workflows and publication decisions. Platform engineering owns native capture and permissions; ML engineering owns grounded interpretation and model evaluation; automation engineering owns execution and verification; accessibility engineering owns modality behavior and participant testing. These are required responsibilities, not currently assigned personnel.

## Release evidence

A release must include the certified support matrix, artifact hashes and licenses, test corpus and results, known limitations, privacy/egress evidence, accessibility testing, and recovery procedures. Demonstration videos and screenshots must use synthetic or explicitly approved data.
