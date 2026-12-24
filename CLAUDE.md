# Sentinel AE: table of contents

Shared rules for every AI tool, including the safety rules, live in one place:

@AGENTS.md

Before starting a task, read [HANDOFF.md](HANDOFF.md) for who owns what. Update it on your branch before you finish.

## Brain: read only what the task needs

Do not load the whole folder. An empty file means "not written yet", not "no rules".

| File | Read it when |
| --- | --- |
| `brain/architecture.md` | The task changes how parts work or fit together |
| `brain/conventions.md` | You are writing or reviewing code or user-facing text |
| `brain/taste.md` | You are designing or writing anything people will see or hear |
| `brain/specs.md` | The task touches platforms, dependencies, security or accessibility |
| `brain/decisions.md` | You need to know why something was chosen, or are about to change it |
| `brain/inbox.md` (private) | You are adding or sorting quick bug notes and ideas |
| `brain/private.md` (private) | You are about to reply to Allen or plan work with Allen |
| `brain/features/<name>.md` | The task touches that feature |
| `brain/integrations/<name>.md` | The task touches that API, MCP server or tool |
| `brain/skills/<name>.md` | The task matches the skill's one-line description; check with `head -3 brain/skills/*.md` |

## Keeping the brain useful

- Date every new fact or decision: `YYYY-MM-DD: ...`. Give the reason for decisions.
- Keep feature and integration pages to one short page each.
- Link to `docs/` for detail instead of copying it.
- This repository is public. The two private files are ignored by Git, so they may be missing on
  another computer. If they are, carry on and keep replies to Allen short and plain.
  Put personal details there and nowhere else. Never put secrets in any `brain/` file.

## When unsure, ask

If two files disagree or something is unclear, ask Allen. Do not guess.
Ask one short question at a time, in plain words. Allen is the product owner.

## Two-strike rule

If the same issue is still not fixed after two tries, stop. Do not try a third fix.
Suggest a clean handoff for a fresh session, saved as `work/handoff.md`, with: the goal,
what was tried, what happened, what is known, and the next thing to check.
Never save it as `handoff.md` at the root: on a Mac that overwrites `HANDOFF.md`.
