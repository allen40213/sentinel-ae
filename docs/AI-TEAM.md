# Running the AI team

How Allen runs Claude Code, Codex/ChatGPT and Antigravity (Gemini) together on Sentinel AE.

**Claude leads.** It breaks work into tasks, asks the other tools when a decision is worth a second opinion, checks their answers against the code and tests, and recommends one. When Claude is out of credits, the next tool continues from the handoff note.

## The best workflow for this project

1. **One starting point.** Everyone works from the same branch in git. Work that exists only on one computer comes in first.
2. **One tool builds, a different one reviews.**
3. **Ask all three only for big decisions:** architecture, safety, privacy, or a bug that survived one fix. Asking about everything uses credits without improving routine work.
4. **Evidence decides, not votes.** Two tools can agree and be wrong. Claude checks the code and runs the tests.
5. **Small tasks.** Each should fit in one session, so a handoff is short.
6. **Allen decides** what gets merged.

## Commands

Run these in the repository folder.

Ask Codex and Antigravity a question. They can read the code but are told not to change it:

```bash
npm run team -- ask "Which approach should C1 use, and why?"
```

Start a task on its own branch. Claude goes first:

```bash
npm run team -- run C1 --brief "What to build and how we know it works"
```

Continue a task when Claude is out of credits:

```bash
npm run team -- run C1 --from codex
```

`ai-team.config.json` sets the model for each tool and the order they take over.

## What happens when credits run out

- Each task has a note, `handoffs/<task>.md`: goal, done, still to do, decisions, test results and warnings. The tool updates it after every step, because it may be cut off without warning.
- The script adds the branch, changed files and who stopped, so that part is right even if the tool stopped mid-sentence.
- The next tool gets the note and the unfinished edits, checks one against the other, and continues.
- Only a credit or usage-limit message moves the task on. Any other error stops and is shown, so a real fault is not hidden.
- If all three are out, the note stays. Run the same command later.

**Limits.** The switch is automatic only for tasks started with `npm run team -- run`. If a Claude chat in the app runs out, start the `--from codex` command yourself. The tools do not report remaining credit in advance, so the script reacts to the limit message; if a tool changes its wording, the task stops with the error instead of switching. The script removes paid API keys from the tools' environment so they use your signed-in plans. Nothing is committed, pushed or merged by the script. The tools are told not to do so either, but that is an instruction, not a lock, so check `git log` after a task. Antigravity runs tasks in its auto mode, which reviews each command, inside its sandbox.

## Existing project to try: Claw Orchestrator

[Enderfga/claw-orchestrator](https://github.com/Enderfga/claw-orchestrator) (MIT, version 8.15.1 on December 23, 2026) does this job more fully than our script. From its documentation: Claude can delegate to Codex and Antigravity, a session that reaches a usage limit continues on the next engine with its conversation, and a task counts as done only when checks the tools did not write pass. It accepts edits by default rather than bypassing permissions.

It has not been installed or tested here. Try it on a small practice project first. It runs a local server whose token gives full control of the computer, so keep it on this machine only. If it works well, use it to run the tools and keep our handoff notes as the plain-language record. Until then, use `npm run team`.

Also considered: `awslabs/cli-agent-orchestrator` (its README does not mention switching at limits), `akashpandey/agent-relay` (does the switch, but small and mostly one person's work), and `willynikes2/agent-orchestrator` (does the switch, but its Codex default gives full access to the computer).

## What they share

- **AGENTS.md**: the one rulebook. `CLAUDE.md` and `GEMINI.md` point to it.
- **HANDOFF.md**: who does what, what is ready, what is waiting on Allen, and the latest notes.
- **handoffs/**: one note per task, for passing work on partway through.
- **Pull requests**: each task gets its own branch and pull request, filled in from the template.

Allen assigns tasks in HANDOFF.md and decides what gets merged.

## Connect each tool (one time)

Menu names change over time; if a step looks different, ask the tool itself how to connect GitHub.

### Codex (ChatGPT)

1. Open Codex in ChatGPT and connect your GitHub account.
2. Give it access to `allen40213/sentinel-ae` and create an environment for it. Setup command: `npm ci`. Test command: `npm test`.
3. Turn on code review for the repository in Codex settings, so commenting `@codex review` on a pull request starts a review.

Codex reads `AGENTS.md` automatically.

### Claude Code

Use Claude Code in the Claude app, or run `claude` in the repository folder on your Mac. It reads `CLAUDE.md`, which loads `AGENTS.md`.

### Antigravity and Gemini

- **Antigravity (coding):** use the Antigravity app, or run `agy` in the repository folder and sign in. The team script uses `agy`.
- **Gemini Code Assist (reviews):** install the Gemini Code Assist app on GitHub for this repository. It reviews new pull requests using `.gemini/styleguide.md`; comment `/gemini review` to ask for another review.
- **Credit for live testing:** Sentinel's voice uses a Gemini API key. A key from the Google account that holds the credit can pay for live voice testing (Settings in Sentinel).

## Starting prompt for each tool

Paste this to start a work session. Change the first word to the tool's name.

```
You are Codex, working on Sentinel AE (github.com/allen40213/sentinel-ae) as part of a team with Claude Code and Antigravity.

1. Read AGENTS.md, then HANDOFF.md, then docs/STATUS.md.
2. Find the task assigned to you that is marked Ready. Check open pull requests so you don't take a task already in progress. If there is nothing for you, tell me and stop.
3. Tell me in a few short sentences which task you're taking and your plan. Wait for my OK.
4. Work on a branch named <your tool>/<task ID>-<short name>, open a draft pull request early, and use only synthetic data.
5. Before you finish: run npm test and npm run build, fill in the pull request template, and update HANDOFF.md on your branch (status, a log line, notes for the next tool).
6. Never merge or push to main. Report back briefly: what you built, test results, what you did not test.
```

## Review prompt

```
Review pull request #<number> on github.com/allen40213/sentinel-ae. Read AGENTS.md and HANDOFF.md first. Check safety rules first, then privacy, tests and accessibility. Leave short, specific comments on the pull request. Don't push changes to the branch. Tell me in a few sentences whether it's ready to merge.
```

## Allen's checklist

- Assign tasks by changing the Owner and Status columns in HANDOFF.md (or ask any tool to do it).
- One tool per task. Don't start two tools on the same task.
- Merge only after a different tool has reviewed it and the tests pass.
- After merging, tell the next tool to pull the latest `main` before starting.
