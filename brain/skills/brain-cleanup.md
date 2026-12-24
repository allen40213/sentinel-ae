# Brain cleanup

Use when reviewing recent sessions or doing a weekly cleanup of the brain folder.

This skill only suggests changes. It never edits, moves or deletes a live file.

## Steps

1. **Get ready.** Run `git check-ignore brain/proposed/x`. If it prints nothing, stop and ask Allen to have Git ignore `brain/proposed/`.
   *Why:* suggestions can quote private notes, and this repository is public.
2. **Read the sources.** `brain/inbox.md`, `brain/decisions.md`, the newest entries in the `HANDOFF.md` log, and the newest Sentinel `*checkpoint*.md` files in `work/`. Skip other projects. If this copy sits inside another `work/` folder, look there too. Skip any that are missing and say so. Open another brain page only to check a fact.
   *Why:* recent notes show what changed, and reading everything wastes time.
3. **Look for three things.**
   - **Outdated or contradicted facts.** Check them against the code, Git or `docs/STATUS.md`. A newer date alone does not make a fact right.
   - **Repeated rules.** Pick one home for each rule and suggest a link from the other places. Never suggest weakening a safety rule in `AGENTS.md`.
   - **Repeated manual work.** Suggest a new skill if we did the same steps by hand at least twice.
4. **Write suggestions only in `brain/proposed/`.** Use one file per run, named `YYYY-MM-DD-cleanup.md`. For each suggestion give: the file, the current text, the new text, the reason and the proof. Mark anything uncertain as a question for Allen.
   *Why:* Allen can say yes or no to each one, and nothing is lost by mistake.
5. **Check `CLAUDE.md`.** Run `wc -l CLAUDE.md`. It must stay under 60 lines, counting any suggested additions. If it would not, suggest what to move into a brain page.
   *Why:* every session loads it, so it must stay short.
6. **Tell Allen the result.** Give the number of suggestions and the most important ones in plain words, then ask one question. If there is nothing to fix, say so.
7. **After a yes, apply only what Allen approved.** Date each change. Keep private details out of public files. Ask again before committing or pushing.

## Done when

The suggestions are in `brain/proposed/`, every live file is unchanged, and Allen has a short summary.

## Lessons learned

Add new lessons at the top, with a date.

- 2026-12-24: Read only this project's notes. The same folder can hold notes from other projects.
