# Running the AI team

How Allen runs Claude Code, Codex/ChatGPT and Gemini together on Sentinel AE. The tools never talk to each other directly. They share this GitHub repository:

- **AGENTS.md**: the one rulebook. `CLAUDE.md` and `GEMINI.md` point to it.
- **HANDOFF.md**: who does what, what is ready, what is waiting on Allen, and the latest notes.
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

### Gemini

- **Gemini CLI (coding):** on your Mac, run `npm install -g @google/gemini-cli`, then run `gemini` inside the repository folder and sign in. It reads `GEMINI.md`, which loads `AGENTS.md`.
- **Gemini Code Assist (reviews):** install the Gemini Code Assist app on GitHub for this repository. It reviews new pull requests using `.gemini/styleguide.md`; comment `/gemini review` to ask for another review.
- **Credit for live testing:** Sentinel's voice uses a Gemini API key. A key from the Google account that holds the credit can pay for live voice testing (Settings in Sentinel).

## Starting prompt for each tool

Paste this to start a work session. Change the first word to the tool's name.

```
You are Codex, working on Sentinel AE (github.com/allen40213/sentinel-ae) as part of a team with Claude Code and Gemini.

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
