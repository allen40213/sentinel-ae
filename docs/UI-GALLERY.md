# UI gallery

Captured December 12, 2026 from the production build of the actual React interface. All notes, preferences, speaker names and meeting content are synthetic fixtures. The conversation service and computer are disconnected; microphone and model inference are unused. These are screenshots, not design mockups or live capability demonstrations.

## Talk on desktop

![Talk page with a fog-like orb, large phone control, microphone-off message, hands-free option and optional written conversation.](images/talk-desktop.png)

Voice is the primary action. Text and transcript are available as alternatives. The unconnected status is intentional: the documentation fixture contains no API key.

## My Sentinel

![My Sentinel introduces the accessibility purpose and provides conversation recall, confirmed preferences and vault controls.](images/my-sentinel.png)

The introduction and preferences describe how the person wants to work. The capture uses an isolated temporary vault, not a personal vault.

## Brain

![Brain graph connects demonstration preferences, training procedures, questions and meeting notes. Filters and an accessible connection list accompany the visual graph.](images/brain.png)

Edges represent explicit Markdown/wiki links. Graph position and color do not establish semantic understanding. The connection list provides another route through the notes.

## Meetings and training

![Ended demonstration meeting with confirmed example speaker Alex, draft notes and the question: You mentioned earlier that I should send an incomplete application back. Which channel should I use?](images/meetings.png)

The question links to the exact synthetic transcript passage. This fixture seeds draft analysis to demonstrate the UI; it does not measure model accuracy or real speaker recognition. The meeting export is generated through the actual local vault service.

## Dedicated computer

![Computer panel with task and context controls, showing that no computer is connected in this documentation session.](images/computer.png)

This screenshot demonstrates the interface and honest unavailable state. It is not evidence of a live browser task or host control.

## Narrow/mobile layout

<img src="images/talk-mobile.png" width="390" alt="390-pixel-wide Talk layout with compact navigation, the orb, Call Sentinel and microphone-off status." />

Responsive layout only. Native desktop services, public deployment and standalone mobile operation are not established by this image.

## Reproduce the images

```sh
npm ci
npm run build
npx playwright install chromium
npm run docs:screenshots
```

Alternatively, use an installed Chrome browser with `SENTINEL_DOCS_BROWSER=chrome npm run docs:screenshots`. The capture script starts a disposable loopback server, seeds a temporary SQLite database and Markdown vault, blocks external browser requests, renders the real UI, captures eight PNGs and removes its temporary data. It does not load `.env.local`, access the user's microphone or start the dedicated computer. Source: [capture-docs.mjs](../scripts/capture-docs.mjs).

## BYOK task setup

![Settings with a password API-key field, task-processing choice, explicit explanation of screen/transcript sharing and model-readiness checks.](images/settings-byok.png)

Actual Settings UI with synthetic, unconfigured state. The API task option is selected for illustration and has not been saved in this fixture. No key or account is present; no connection readiness is simulated. The speech asset indicators reflect the preparation files on the capture machine.

## Skills and attribution

![Sentinel Skills view with voice discovery, a search form, source review controls, installed-skill area and explicit Vercel Labs Skills attribution.](images/skills.png)

Actual UI in an empty synthetic installation. No directory search, repository download or skill installation takes place during this screenshot capture. The separate live smoke test verified the real Vercel library with a temporary reviewed installation.
