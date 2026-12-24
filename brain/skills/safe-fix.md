# Safe fix

Use when fixing a security issue or privacy gap in a public repo.

This page is public. Never describe a real, unfixed weakness here.

## Steps

1. **Check if the repo is public.** Run `gh repo view --json visibility`. Check again right before any push.
   *Why:* anything pushed to a public repo can be read and copied at once, even if it is deleted later.
2. **Write the problem in the private inbox only.** Use `brain/inbox.md`, and confirm Git ignores it with `git check-ignore brain/inbox.md`. Keep details out of commits, branch names, pull requests and `HANDOFF.md`.
   *Why:* a public note tells people about the weakness before users are protected.
3. **Give users a plain warning if they need one.** Say what to avoid, not how the weakness works. Remove any public claim that is wrong.
   *Why:* people can stay safe without the details being exposed.
4. **Build the fix on a local branch.** Do not push it. Find every place the data goes, including copies.
   *Why:* fixing one place can leave the same data exposed in another.
5. **Test with made-up secrets only.** Cover what must be caught, what must be left alone, and what really reaches the disk. Switch the fix off once to prove the tests fail without it.
   *Why:* real secrets can leak through tests and logs, and a test that cannot fail proves nothing.
6. **Show Allen a short summary and the diff.** Include what the fix can miss.
   *Why:* Allen decides, and needs the limits as well as the good news.
7. **After a yes, update the local app.** Check that nothing is running, back up the old files, run the tests, restart, and confirm it works.
   *Why:* the fix protects nobody until the running app has it, and a backup makes it easy to go back.
8. **Check old data read-only.** Report counts, never the content. Ask before changing or deleting anything.
   *Why:* a fix for new data does not clean old data, and printing it would be another leak.
9. **Ask before publishing.** Scan the diff and commit message for private details. Remind Allen that the code itself can reveal the weakness. Push only after a clear yes to that exact change.
   *Why:* publishing cannot be fully undone.

## Done when

The local app is fixed and tested, its limits are written down, old data has been checked, and Allen has decided whether to publish.

## Lessons learned

Add new lessons at the top, with a date. Keep them general until the fix is public.

- 2026-12-24: Check for copies. The same text can also be saved in titles, history and logs.
- 2026-12-24: Check public notes against the code. A note that says something is safe may be wrong.
- 2026-12-24: Try tricky examples after the tests pass. They found gaps that the first tests missed.
