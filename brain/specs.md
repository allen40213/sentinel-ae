# Hard constraints

[AGENTS.md](../AGENTS.md) holds the full safety rules and wins if this page is less strict. "Goal" means not built or not finished. "Assumed" means a tool added it and Allen has not confirmed it.

## Platforms

- 2026-12-24: Code is written on a Mac and tested on Windows.
- 2026-12-24: Control of the person's own apps comes to **Windows first, then Mac**. Linux is still required for general release.
- 2026-12-24: The current app has not been tested on Windows. The older Python version has a Windows helper with one test report, in open PR #3.

## Accessibility

- 2026-12-24: (goal) **Voice comes first,** then keyboard, then other ways. Assumed: the others are mouse, touch and switch.
- 2026-12-24: (goal) **Stop works two ways:** saying "stop" or pressing one key. Either one works right away.
- Now (checked 2026-12-24): the instant voice commands are "stop computer", "stop computer task" and "stop all tasks". "Stop" alone is not one of them.
- 2026-12-24 (goal): Works with NVDA, JAWS, Narrator and magnification on Windows. JAWS is new; older docs do not list it. VoiceOver (Mac) and Orca (Linux) stay required.
- 2026-12-24 (goal): People who use no screen reader must be able to select text and hear it.
- Web screens start from WCAG 2.2 AA ([PRD](../docs/PRD.md)).

## Always ask first

- 2026-12-24: Always stop and ask before **spending money, sending messages or deleting things**. No setting turns this off.
- The other approval rules in AGENTS.md still apply. This list adds to them.

## Models

- 2026-12-24: The person can choose a local model or bring their own key (BYOK).
- Local is the default for computer tasks (existing project rule). Never switch to a hosted model, or share more with one, without asking.
- Now: live voice needs a hosted Gemini key. Local voice conversation is a goal.

## Memory and secrets

- 2026-12-24: (goal) Sentinel remembers everything. Memory is stored on the person's computer. If they choose an online model, the parts a request needs can be sent to it, after they agree to that sharing.
- 2026-12-24 (goal): Passwords, card numbers and bank details may be saved, but only in the computer's own secure storage, such as Windows Credential Manager or Mac Keychain.
- 2026-12-24 (goal): Fingerprint, face or PIN unlocks them. A spoken password is an optional extra and is never enough alone.
- 2026-12-24 (goal): They never go into normal memory, notes, logs, screenshots or `brain/`, and never to an online AI service.
- 2026-12-24 (goal): A spoken password must be checked on the person's own computer only.
- This secure storage is not built yet. Do not give Sentinel passwords, card numbers or bank details.

## Dependencies

- Node 24 is the tested version. Exact packages are in `package-lock.json`.
- 2026-12-24: Choosing open-source parts: see [conventions](conventions.md).
- Sentinel is Apache-2.0. Do not copy GPL or AGPL code into it (from the Skydive research).

## Security

- The server answers only on this computer (`127.0.0.1`).
- Page text, labels and model output are untrusted and never approve an action.
- Never commit keys, private data or recordings. This repository is public.
