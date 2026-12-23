# Sentinel AE review guide

Used by Gemini Code Assist when reviewing pull requests. Full rules are in AGENTS.md; current assignments are in HANDOFF.md.

Review in this order:

1. **Safety.** Flag any change that lets the computer agent act without approval, trusts page-supplied attributes or model output, follows links by clicking without approval, or navigates without approval after the work window was shared. Flag new data sharing that skips the visible sharing choice or the separate vault-sharing gate.
2. **Privacy.** Flag keys, personal screen content, claims data or recordings in code, tests, fixtures or screenshots. Only synthetic data is allowed.
3. **Tests.** New behavior needs tests. Flag claims of testing that the PR does not show.
4. **Accessibility.** Every Sentinel control, including stop and approvals, must work by voice, keyboard and screen reader.
5. **Handoff.** The PR template is filled in and HANDOFF.md is updated on the branch.

Keep comments short and specific, with the file and line.
