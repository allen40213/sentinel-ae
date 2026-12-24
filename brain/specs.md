# Hard constraints

[AGENTS.md](../AGENTS.md) holds the full safety rules and wins if this page is less strict. "Goal" means not built yet.

## Platforms

- 2026-12-24: Code is written on a Mac and tested on Windows.
- 2026-12-24: Control of the person's own apps comes to **Windows first, then Mac**. Linux is still required for general release.
- Nothing has been tested on Windows yet (as of 2026-12-24).

## Accessibility

- 2026-12-24: **Voice comes first,** then keyboard, then mouse, touch and switch.
- 2026-12-24: **Stop works two ways:** saying "stop" or pressing one key. Either one works right away.
- 2026-12-24: Works with NVDA, JAWS, Narrator and magnification on Windows. JAWS is new; older docs do not list it. VoiceOver (Mac) and Orca (Linux) stay required.
- 2026-12-24: People who use no screen reader must be able to select text and hear it.
- Web screens start from WCAG 2.2 AA ([PRD](../docs/PRD.md)).

## Always ask first

- 2026-12-24: Always stop and ask before **spending money, sending messages or deleting things**. No setting turns this off.
- The other approval rules in AGENTS.md still apply. This list adds to them.

## Models

- 2026-12-24: The person can choose a local model or bring their own key (BYOK).
- Local is the default. Never switch to a hosted model, or share more with one, without asking.
- Now: live voice needs a hosted Gemini key. Local voice conversation is a goal.

## Memory and secrets

- 2026-12-24: Sentinel remembers everything, and memory stays on the person's computer.
- 2026-12-24 (goal): Passwords, card numbers and bank details may be saved, but only in the computer's own secure storage, such as Windows Credential Manager or Mac Keychain.
- 2026-12-24 (goal): Fingerprint, face or PIN unlocks them. A spoken password is an optional extra and is never enough alone.
- They never go into normal memory, notes, logs, screenshots or `brain/`, and never to an online AI service.
- Until that storage is built, Sentinel does not save them.

## Dependencies

- Node 24 is the tested version. Exact packages are in `package-lock.json`.
- 2026-12-24: Prefer proven, highly rated, maintained open-source projects. Check the license first.
- Sentinel is Apache-2.0. Do not copy GPL or AGPL code into it.

## Security

- The server answers only on this computer (`127.0.0.1`).
- Page text, labels and model output are untrusted and never approve an action.
- Never commit keys, private data or recordings. This repository is public.
