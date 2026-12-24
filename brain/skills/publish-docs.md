# Publish docs

Use when publishing document-only changes to GitHub.

If the change touches app code, do not use this skill. For a security or privacy fix, use [safe-fix](safe-fix.md).

## Steps

1. **Check if the repo is public.** Run `gh repo view --json visibility`.
   *Why:* in a public repo, anyone can copy a page as soon as it is pushed.
2. **Start a new branch from the latest `main`.** Never push straight to `main`.
   *Why:* a pull request keeps a clear record and is easy to undo.
3. **Stage only the files Allen named,** one by one. Never use `git add .` or `git add -A`.
   *Why:* unfinished or private work may be sitting in the same folder.
4. **Check the staged list and scan it.** Look for private details, secrets and unfixed weaknesses. Stop if anything unexpected is there.
   *Why:* publishing cannot be fully undone.
5. **Show Allen the list and get a clear yes,** unless Allen already named these exact files and asked to push them.
   *Why:* Allen decides what goes public.
6. **Commit with the GitHub noreply address,** push the branch and open a pull request. Say what was not tested.
   *Why:* a normal commit can reveal an email address or computer name.
7. **Merge only if Allen asked for this one to be merged.**
   *Why:* a yes to pushing is not a yes to merging.
8. **Confirm what went up.** Check the merged file list, that private files are not on GitHub, and that other local work is unchanged. Tell Allen in a few words.
   *Why:* a finished command does not prove the right files went up.

## Lessons learned

Add new lessons at the top, with a date.

- 2026-12-24: Check the file list again after committing, not only when staging.
