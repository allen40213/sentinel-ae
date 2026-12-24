# Update the local app

Use when updating the Sentinel that runs on this computer.

Only start after Allen says yes to updating and restarting.

## Steps

1. **Check that nothing is in progress.** Look for a live call, a running task or a waiting approval. If there is one, ask Allen before going on.
   *Why:* a restart would cut it off.
2. **Compare the app's files with the version you expect.** If they differ, stop and ask.
   *Why:* copying over them could erase local changes.
3. **Back up the files you will replace** in a new, dated folder under `work/`. Do not touch settings, `.env.local` or `data/`.
   *Why:* it makes going back easy and keeps Allen's data safe.
4. **Copy only the changed files,** then compare each copy with the original.
   *Why:* a half-finished copy can break the app.
5. **Run the tests in the app folder.** Run `npm run build` too if anything in `src/` changed. If something fails, put the old files back.
   *Why:* the app folder can differ from the place the change was built.
6. **Restart it** with `npm start`.
   *Why:* the running app keeps using the old code until it restarts.
7. **Confirm it works.** Check that the page opens, the computer connection is ready, and the number of saved messages and tasks has not dropped.
   *Why:* started is not the same as working.
8. **Tell Allen** it is back, what changed and what was not tested.

## Lessons learned

Add new lessons at the top, with a date.

- 2026-12-24: The app folder has fewer tests than the project folder, so a lower total there is normal.
