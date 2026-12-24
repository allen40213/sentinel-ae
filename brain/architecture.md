# Architecture

How Sentinel AE works and why. "Now" means the code does it. "Goal" means Allen wants it and it is not built or not finished. "Assumed" means a tool added it and Allen has not confirmed it. Check [STATUS](../docs/STATUS.md) before calling anything shipped.

## Design philosophy (Allen, 2026-12-24)

- 2026-12-24: Sentinel meets each person where they are. It is not built for one kind of user or one disability.
- 2026-12-24: Computer use is the main feature: see the screen, act, check the result, stop safely.
- 2026-12-24: A screen reader only repeats what is on the screen. Sentinel must also help the person understand it, whether it was written or spoken.
- 2026-12-24: The person stays in charge. Sentinel asks before it changes how it works for them.
- 2026-12-24: The quality target is at least 80% as good as ChatGPT Skydive; 90% would be better. Vague until we agree how to measure it.

## How it should behave (goals)

- 2026-12-24: **Setup is a conversation.** One question at a time, and each answer shapes the next question, until Sentinel understands what the person needs.
- 2026-12-24: **Later changes ask first.** If Sentinel notices a new need, it suggests a change and waits for a yes.
- 2026-12-24: **Reading follows the person.** They select what they want, in the order they want, and hear it. From there they can get a summary, simpler words, or ask questions.
- 2026-12-24: **When stuck,** try one other way, then say what happened. If the step involves money, messages or deleting, stop and ask instead. The same goes for a step that may already have gone through (existing safety rule).
- 2026-12-24: **Memory lasts.** Sentinel remembers everything, so nobody has to repeat themselves. Limits are in [specs](specs.md). Not settled: the [PRD](../docs/PRD.md) says raw screen text is not kept.

## Parts (now, checked in the code 2026-12-24)

| Part | Where |
| --- | --- |
| Web app: talk page, settings, approvals, memory, meetings | `src/` (React, Vite) |
| Local server, answers only on this computer | `server/index.mjs` |
| Computer use: plan, approve, act, stop | `server/computer.mjs` |
| Check before "done" | `server/verify.mjs` |
| Visible web search window | `server/search-window.mjs` |
| Voice calls | `server/voice.mjs`, `src/VoiceCall.jsx` |
| Hosted model calls with the person's own key | `server/inference.mjs`, `server/models.mjs` |
| Saved data (SQLite) and memory | `server/store.mjs`, `server/memory.mjs` |
| Website barrier help | `server/barriers.mjs`, `src/access-rules.mjs` |
| Mac helper: reads the work window, cannot press or type | `native/ContextOrb.swift` |

## How a computer task runs (now)

1. The planner looks at the page and proposes one action.
2. Code checks the action and asks for approval when needed. Approval covers that exact action and screen, and it expires.
3. One action runs at a time, then Sentinel looks again.
4. Before "done", a separate check compares the request with a fresh look at the screen. If it cannot prove the result, the task is reported as not finished or not confirmed.

Today this works in Sentinel's own browser and an optional Linux desktop, not in the person's own apps. Windows app control comes first, then Mac (2026-12-24, see [decisions](decisions.md)).
