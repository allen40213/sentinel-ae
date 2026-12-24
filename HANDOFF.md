# Handoff board

**Every AI coding tool reads this file before starting work and updates it before finishing.** This is the shared source of truth for Claude Code, Codex/ChatGPT and Antigravity (Gemini) working on Sentinel AE. Allen (product owner) decides what gets merged.

Last updated: December 24, 2026, by Claude.

## How to use this board

1. Read `AGENTS.md` (rules), then this file, then `docs/STATUS.md`.
2. Pick only a task that is **assigned to you** and marked **Ready**. If nothing is assigned to you, stop and ask Allen.
3. Check open pull requests. A task is taken if an open PR branch contains its ID (for example `T1`). Never work on a task or branch another tool already has open.
4. Create your branch: `<tool>/<task-id>-<short-name>`, for example `claude/T1-contextual-reader`, `codex/T2-cognitive-mode`, `gemini/T6-switch-access`.
5. Open a **draft** pull request early, so the other tools can see the task is in progress.
6. Before you finish: run `npm test` and `npm run build`, fill in the pull request template, and update this file on your branch: task status, a line in the log, and anything the next tool needs.
7. Never merge without Allen's clear yes, never push to `main`, never force-push. See `AGENTS.md`.

## Waiting on Allen

| Item | What is needed |
| --- | --- |
| Decision D1: PR #1 stack (#1, #3, #4) | PR #1 is a separate Python/Qt implementation (broker, native helpers, accessible navigator) by Devin; #3 and #4 build on it. None of it is in `main`, which is the Node/React app. Decide: merge it alongside, port the useful parts into the Node app, or close it. Until decided, no tool works on that stack. **Advice, December 23:** Codex recommends porting parts, not merging: safety tests first, then focus-safe approvals and stop, the verifier, accessible navigation, then the native helpers. Claude agrees. |
| Decision D2: what to park | Proposed: pause the hardware track, hide the Docker Linux desktop from end users (keep for developers), and stop saving persistent voice fingerprints. Needs Allen's yes or no (task T10). |

## Task board

Status values: **Ready**, **In progress** (open PR), **Blocked**, **Review** (PR ready for review), **Done** (merged), **Backlog** (not assigned yet).

| ID | Task | Owner | Status | Notes |
| --- | --- | --- | --- | --- |
| W1 | Act in the user's own Windows apps: press, type and select by control name through UI Automation, with existing approvals | Unassigned | Backlog | **Now first priority** (Allen, December 24): testing will happen on Windows. Start by getting the current app running there. Before writing a Windows helper, review the one in PR #3 (`native/windows`). Decision D1 affects this task. |
| C1 | Act in the user's own Mac apps: press, type and select by control name through macOS Accessibility, with existing approvals | Unassigned | Blocked | Main feature. After W1. Waits for D1. See docs/research/SKYDIVE-FEATURES.md, items 1 and 3. |
| C2 | Check before "done": look again after every action and judge the result against the request | Claude | Done | Merged December 23 in PR #8. Built by Claude, reviewed by Codex in several rounds. |
| C3 | Instant takeover: the user's own input pauses the agent, with settings for tremor and switch use | Unassigned | Backlog | After C1. Item 4. |
| C4 | Speak through the user's screen reader without moving focus | Unassigned | Backlog | After C1. Items 5 and 6. |
| T1 | Contextual screen reader, browser first: combine accessibility tree and screenshot, "what matters here" summary, user reading order, ask-anything about the screen, flag unlabeled or skipped elements | Claude | Ready | Core of the product vision. Defines the screen-description contract that T4 uses. |
| T2 | Cognitive support mode: plain-language setting, step-by-step guidance, "where was I" recap, pacing controlled by the user | Codex | Ready | Preference lives in My Sentinel. Must work by voice and text. |
| T3 | Voice-guided setup: first-run setup Sentinel talks you through, accessible key entry, path to a signed installer | Unassigned | Backlog | Signing needs Allen's Apple Developer account and Mac. |
| T4 | Low-vision mode: highlight or magnify the area Sentinel is describing (Swift companion) | Claude Code on Allen's Mac | Blocked | Waits for T1's contract. Must be built and tested on macOS. |
| T5 | Provider-neutral model adapters: Claude, OpenAI and local models alongside Gemini | Codex | Ready | Keep ADR 0002 sharing rules; key isolation tests must still pass. |
| T6 | Voice-only and switch access for every Sentinel control, including stop and approvals | Gemini | Ready | Follow AGENTS.md accessibility rules; add keyboard and switch tests. |
| T7 | Teach once: record a workflow in Sentinel's browser, replay with approvals | Unassigned | Backlog | Replays must go through the action broker and approval gates. |
| T8 | Persona and continuity: steady personality, memory across days, polite proactive notices | Unassigned | Backlog | No hidden data sharing; proactive notices must be easy to turn off. |
| T9 | Code Mode for read-only tools: model writes one script that calls vault, memory and search lookups in a locked sandbox | Unassigned | Backlog | Read-only tools only. Computer actions stay step by step with approvals. |
| T10 | Park hardware track, hide Docker desktop from users, drop persistent voice fingerprints | Unassigned | Blocked | Waits for decision D2. |

## Review pairing

The tool that builds a task does not review it. Default reviewers:

- Claude builds: Codex reviews (comment `@codex review` on the PR).
- Codex builds: Claude or Gemini reviews.
- Gemini builds: Claude or Codex reviews.

Reviewers check the safety rules in `AGENTS.md` first, then tests, then accessibility.

## Log

Newest first. One line per handoff: date, tool, task, what happened, what is next.

- 2026-12-24, Claude: merged the brain folder, its corrections, two skills (`safe-fix`, `brain-cleanup`) and `brain/taste.md` in PRs #9 to #13. Documents only. Next: get the current app running on Windows (W1).
- 2026-12-24, Claude: corrected the `brain/` pages on `claude/brain-corrections` after Allen reviewed them. Goals and assumptions are now marked, and tools read only the long documents a task needs. "Stop" alone is not an instant voice command yet; see `brain/specs.md`. No code changed. Next: Allen decides what to fix first in the app.
- 2026-12-24, Claude: added the `brain/` folder and a short `CLAUDE.md`, filled in from an interview with Allen, on `claude/brain-context`. Windows app control (W1) now comes before Mac (C1). Documents only, no code changed. Next: Allen decides on merging.
- 2026-12-23, Claude: combined the newer local app, PR #5 and PR #6 into `sentinel/one-version`. 94 tests, the build and the browser access check pass. The visible-search check failed once on full screen, then passed six times in a row. Next: Allen merges it, then C2.
- 2026-12-23, Claude: C2 on `claude/C2-check-before-done`. Before "done", a separate check judges the goal against a fresh look at the screen, blind to the planner's steps; code confirms its quotes are whole lines on screen, rejects failure wording, picture-only proof and a screen that changed during checking. Otherwise the task is `unconfirmed` and says so first. A false claim goes back to work at most twice. Also: scroll and key steps report `screenChanged`, status shows only the asking conversation, and a stop just before an approved desktop input sends nothing. Codex reviewed in several rounds; see the branch commits. 113 tests, build, `smoke-verify` (also with the local model judging: right on all three practice pages), `smoke-access` and `smoke-visible-search` (usually; its full-screen timing check sometimes fails, as it did before C2) pass. Not tested: hosted mode checking, voice reading of `unconfirmed`, VoiceOver, the Linux desktop. Next: Allen approves a PR, then C1.
- 2026-12-23, Claude: added `scripts/ai-team.mjs` (ask the other tools, pass tasks on when credits run out) and Skydive research; put computer use (C1 to C4) first.
- 2026-12-12, Claude: set up this board, shared rule files for Claude, Codex and Gemini, and the PR template. Next: Allen reviews this PR and PR #5; Claude starts T1 when Allen says go.
- 2026-12-12, Claude: PR #5 opened (approval bypass, work-window privacy, timezone, search tabs). 67 unit tests and 10/10 live Chromium checks pass. ChatGPT reviewed and agreed. Mac companion test outstanding.
