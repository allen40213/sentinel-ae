# What Sentinel can learn from the open Skydive projects

Researched December 23, 2026. OpenAI's Skydive is a voice-and-screen agent for the desktop. A wave of open-source versions appeared from December 14, 2026.

**The test for every idea:** does it help a disabled person understand, act or stay in control, on the device and in the way that suits them? Computer use comes first; voice and presentation support it.

## What was and was not checked

- GitHub returned 1,386 repositories with "skydive" in the name. Many are empty, unrelated or a few hours old, so this is a selection, not all of them.
- The README files of 23 projects were read, mostly the opening part. Features marked **code read** were also confirmed in part of the project's source. Everything else is the project's own claim.
- Nothing was installed or run. Speed and success figures are not repeated here as facts, because the projects measured themselves.
- Most of these projects are about a week old and change daily. Recheck before using any of them.

## Where Sentinel stands

Sentinel already binds approvals to the exact action, expires them, runs one action at a time, and controls its own Chromium browser and optional Docker desktop.

The main gap is that **Sentinel cannot act in the user's own Mac apps**. `native/ContextOrb.swift` reads the screen through macOS Accessibility and can bring a window forward, but it has no press, type or select action. Browser scrolling and key presses also report "dispatched" without checking what changed.

## Best features, in build order

| Order | Feature | Learn from | Evidence | Why it helps Sentinel's users |
| --- | --- | --- | --- | --- |
| 1 | Act on real app controls by name and role, through the operating system's accessibility layer | Valen-Team/open-skydive (Apache-2.0), Mars-CRM-Agent/OpenSkydive (MIT) | Code read: macOS control roles and password-field detection in `desktop/ax-macos.mjs` | Works in the apps people already use, and uses the same information a screen reader does |
| 2 | Check before "done": look again after acting, then have a second request judge the result against the original request | Mars-CRM-Agent/OpenSkydive (MIT) | Code read: `src/agent/verify.js` | A blind user cannot glance at the screen to catch a false "done" |
| 3 | Refuse stale targets: if a list item changed since it was read, do not press it | Mars-CRM-Agent/OpenSkydive (MIT), saadkamal/opensky (MIT) | Code read: `AXActions+Stale.swift`; `app/controls/guard.js` in part | Prevents acting on the wrong message, file or person |
| 4 | Instant takeover: the user's own mouse or keyboard pauses the agent, which needs a fresh look before it resumes | simplexai-labs/linger-skydive (MIT) | Code read: `Takeover.swift` | Control returns at once. Needs an adjustable setting so tremor or switch input does not cause constant pauses |
| 5 | Work in the background without moving the pointer or keyboard focus | Mars-CRM-Agent/OpenSkydive (MIT), walidboulanouar/freefall (MIT) | Code read in part: `InputGate.swift` | Moving focus throws a screen reader user off their place |
| 6 | Speak through the user's own screen reader | sinabahram/nvda-skydive-bridge (MIT) | README | Keeps the user's chosen voice and speed, and avoids two voices at once |
| 7 | Guide mode: explain and point, never act | nafisfaysal/OpenSkydive (MIT), Anil-matcha/open-skydive (MIT) | README | Some people want help understanding, not someone doing it for them. Needs a spoken version, since pointing is visual |
| 8 | Simple commands run on the device, with no model | loperdev/wingsuit (MIT), shreyvaughn/osmodive (MIT) | README | Faster and private, and still works when credits run out |
| 9 | Read one section at a time, replay it, and review choices before submitting | StarLight1212/open-skydive-mobile (MIT) | README | Built for blind and low-vision users; supports memory and pacing |
| 10 | Change your mind mid-task: cancel only the unfinished step | UllrAI/OpenSkydive (Apache-2.0), EschatiaLabs/localdive | README | Speaking a correction should not mean starting over |

## Do not copy

- **Acting without asking by default.** Jiwa's hands-free mode says it can press Send or buy without asking. This breaks Sentinel's approval rules.
- **Visual-only feedback** such as glows, ripples and flying pointers, unless the same information is spoken and available to a screen reader.
- **Escape twice as the only way to stop.** Stop must also work by voice, switch and a single accessible control.
- **Screenshots alone.** Use control names first and pictures when names are missing.

## Using their code

Prefer learning the approach and writing it to Sentinel's own contracts. If code is copied, check the license of that exact file, keep the notice, and add it to `CREDITS.md`. FangKuaiAAA/DSDiveX is GPL-3.0 and Skyvern is AGPL-3.0, so do not copy from either into this Apache-2.0 project.
