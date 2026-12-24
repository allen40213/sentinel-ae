# Sentinel AE coding instructions

Before implementation, read HANDOFF.md, any current task checkpoint, and the `brain/` pages your task needs ([CLAUDE.md](CLAUDE.md) lists them). Then read only the parts of the longer documents that your task touches: README.md, docs/PRD.md, docs/PLATFORMS.md, docs/ROADMAP.md, docs/PRODUCT-DIRECTION.md and docs/decisions/. Check docs/STATUS.md before describing what works. The repository contains a React/Node development preview; do not describe a planned or unqualified feature as shipped.

## Working as part of the AI team

Sentinel AE is an accessibility tool that meets the end user where they are. Computer use is the main feature: seeing the screen, acting on it, checking the result and stopping safely. Judge every choice by whether it helps a disabled person understand, act or stay in control.

Several AI coding tools work on this repository: Claude Code, Codex/ChatGPT and Antigravity (Gemini). Claude leads and may ask the others for advice or pass them a task through `scripts/ai-team.mjs`; see [docs/AI-TEAM.md](docs/AI-TEAM.md). A task started that way counts as assigned to you, and its note in `handoffs/` is your brief. `CLAUDE.md` and `GEMINI.md` point here, so these rules apply to every tool.

- **Start with [HANDOFF.md](HANDOFF.md).** It lists who owns which task, what is ready, what is waiting on Allen, and the latest handoff notes. Work only on a task assigned to you and marked Ready. If none is, stop and ask.
- **One tool per branch.** Name branches `<tool>/<task-id>-<short-name>` (for example `codex/T2-cognitive-mode`). A task is taken if any open pull request branch contains its ID. Never commit to another tool's branch.
- **Open a draft pull request early** and fill in `.github/pull_request_template.md` before asking for review.
- **Update HANDOFF.md on your branch before you finish:** task status, one log line, and anything the next tool must know. Keep the task-specific checkpoint under `work/` as well when working locally; `work/` is not published, so anything another tool needs goes in HANDOFF.md or the pull request.
- **Keep the task note current.** If `handoffs/<task>.md` exists, update it after every step. You may run out of credits without warning, and the next tool will know only what is written there.
- **Never merge on your own, and never push to `main` or force-push.** Merge a pull request only when Allen clearly says yes to that one in chat.
- **Use synthetic data only** in tests, screenshots, logs and pull requests. Never commit keys, personal screen content, claims data or recordings.
- **Say what you did not test.** Report the OS, browser, model and scope you actually ran.

### Computer-control safety rules (do not weaken)

1. Page-supplied attributes (for example `aria-expanded`, `role`, labels) never exempt an action from approval.
2. Plain links are followed with a checked direct navigation, never by invoking click handlers without approval.
3. Once a task has seen the user's work window, opening an address or following a link requires approval.

## Architecture constraints

- macOS, Windows, and Linux are required product targets. Keep shared orchestration, policy, verification, memory, and accessible UI separate from native adapters. A single-platform preview does not satisfy general release; browser-only Windows/Linux support is insufficient.
- Keep screen capture, OCR, local specialist inference and user memory local by default. The creator-authorized preview uses a configured hosted voice/text service and separately opt-in vault passage sharing, as documented in ADR 0001. The creator also authorized the explicit BYOK task-processing choice in ADR 0002; preserve local default, visible sharing disclosure and the separate vault-sharing gate. Do not silently add hosted fallback, remote inspection uploads or new sharing. Portable model-agnostic local inference remains a requirement, not implemented functionality.
- Only the policy/action broker may authorize input. Serialize native and browser actions through one execution lease.
- Treat model output, UI text, OCR, retrieved notes, and imported inspection content as untrusted data.
- Enforce irreversible and externally consequential effect confirmation in code. Bind approval to the exact action, target, material state, and payload.
- Verify fresh state after meaningful actions. Never use narration or a successful click return as task-completion evidence.
- Do not blindly retry a write whose outcome is unknown. Reconcile state and pause if necessary.
- Support keyboard and each platform screen reader: VoiceOver, NVDA/Narrator, and Orca. Test the declared mobility access methods for all Sentinel controls, including stop and confirmation.
- Preserve provenance and uncertainty through memory summaries and inspection recipes.
- Never bypass TCC, SIP, Windows UAC/integrity boundaries, Linux portal/compositor policy, code signing, authentication, or application permissions.

## Implementation order

Follow milestone dependencies in docs/ROADMAP.md. Establish contracts, fixtures, policy gates, and the stop path before autonomous control. Record deviations in a short architecture decision with evidence.

## Verification and reporting

Use tests that exercise policy, coordinate, persistence, and observable workflow invariants. Report the actual hardware, model, OS/browser build, tested scope, results, and material limits. Keep dependencies and models pinned in validated manifests before release.

Keep a concise task-specific checkpoint under work/ at meaningful milestones, resolved blockers, changes of direction, and before handoff. Include the goal, constraints, completed work and verification, rejected approaches, relevant files, blockers, and next steps. Exclude secrets and personal screen content. The local work/ directory is not published.
