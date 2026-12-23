# Local development and feature behavior

## Skills and credits

Open Skills or ask Sentinel to find a skill by voice. Search queries go to skills.sh through the Vercel library. A candidate must be reviewed in Skills before installation: repository, pinned commit, complete instructions and upstream license. Installs live under ignored `data/skills/`, not global agent directories. `read_skill` exposes only enabled unchanged instructions to the agent. Supporting scripts are not executed, and existing approvals and sharing settings remain in force. Model keys are not passed to the directory or repository operations. Credits are linked from Settings/About; regenerate the locked dependency inventory and bundled notices with `npm run credits` after dependency changes.

## BYOK setup update — December 12, 2026

For a complete source-preview setup, run `npm ci`, `npm run setup`, then `npm start`. Setup downloads the local wake, meeting and speaker assets, installs Chromium and builds the UI. No creator key is supplied. Save your own key in Settings; connection checks probe text/tool requests, structured image output and a live voice handshake and remember routes for that key. Readiness means those requests succeeded, not that every task or assistive technology is certified.

Task processing has two explicit choices. **Local models on this computer** keeps the prior Ollama specialist path. **Use my API key for task assistance** sends relevant observations/screenshots, transcript excerpts and preferences to your connected provider for computer planning, meeting notes and source-verified recall. Vault passages require the separate My Sentinel sharing option. No automatic local-to-cloud fallback is added. Speech transcription and fingerprints remain local in either mode.

If the optional desktop is missing or offline, Sentinel opens a separate local Chromium session. Web search, browser observation and browser actions work there; desktop applications still require the optional Linux guest. This browser session does not provide general host control or an OS sandbox. Set `SENTINEL_BROWSER_MODE=standalone` to choose it explicitly when an old guest configuration exists. `npm run smoke:byok` exercises synthetic recall, meeting-to-Brain export and a real browser observation using your key. It does not use personal vaults or microphone audio.

The older feature descriptions below describe the local task mode where they say a specialist runs locally. The chosen task mode now determines that processing location.


Local development preview of the Sentinel Accessibility Engine. Voice-first conversation now delegates web searches and computer tasks to a dedicated Linux desktop and Chromium browser. This is an early integration, not a qualified replacement for existing assistive technology.

## Start

Requires Node24+, Docker Desktop and the existing model-service configuration. The local computer worker uses the installed Ollama model qwen3.8:27b by default; SENTINEL_COMPUTER_MODEL can select a separately tested local model.

```sh
npm install
npm run computer:start
node scripts/build-companion.mjs
npm run build
npm start
```

Open http://127.0.0.1:4317. The server binds to loopback. The saved credential stays server-side in ignored .env.local (0600); an existing key can be managed in Settings without exposing it to the browser. The responsive interface has not been deployed for public or phone access.

## Voice and the orb

The phone button starts live microphone/audio conversation. Once connected, the large call dialog closes into compact controls. A local macOS companion shows a floating, softly pulsating fog orb with labelled mute, stop-tasks and end-call buttons. Hanging up releases microphone/audio resources. Natural commands such as “can you hang up?” and “stop computer” use the direct control path.

The companion records application activation while it is running and attempts to return to the previously observed application. Exact prior-window and browser-tab restoration are not qualified. Its first launch may have no previous application history. During a call, switch to work and say “use this window” to bind the current application.

Reading another Mac application's interface requires Accessibility permission for data/SentinelContext.app, displayed as Sentinel Context in System Settings → Privacy & Security → Accessibility. The companion does not grant itself that permission. Without it, Sentinel reports the missing context. Native AX observations are bounded and stay in the local worker. Host-app input/control is not implemented.

## Dedicated computer and browser

On **Computer**, select **Check connection** to test the current workspace. After a Docker restart Sentinel tries to repair the Chromium bridge inside its running, Sentinel-owned container. If the desktop is unavailable, browser tasks can run in fresh standalone Chromium. Search tries the public result feed before opening any browser tab. These paths preserve the selected inference mode.

To return from standalone browsing to your previously configured desktop, finish or stop active work and choose **Connect desktop**. On macOS this can start Docker Desktop. It starts only the existing Sentinel container and checks its browser connection. The two browsers have separate tabs and sign-ins. Keep a record of important work before changing workspaces. An interrupted action is not replayed, and an approval cannot transfer to another page. A past failed task remains in the history after reconnection.

npm run computer:start provisions the digest-pinned Cua Linux image in container sentinel-ae-computer. It has its own Chromium profile and named home volume, no host-home/profile mounts, and loopback-only endpoints9321 and9323. Stop it with docker stop sentinel-ae-computer; the named workspace volume is retained. Starting again recreates the internal CDP bridge if needed.

The Computer page exposes task progress, source links, browser regions/controls, pending actions and an optional desktop image. Browser observations retain identity, text, geometry, focus and selection. The local specialist receives current observations and bounded task history. Screenshots are not sent to the hosted voice model.

### Visible web searches

During a call say “Search the web for W3C Web Accessibility Initiative.” Sentinel opens a separate Chromium window on the computer running the local server, requests full screen and visits a matching public result. Its temporary profile is separate from your personal browser and the Linux desktop. In **Computer**, the **Search and open** form and numbered results offer keyboard access to the same workflow.

Ask “Open result two”, “Read the headings on this page” or “Select the filter.” You can include the next step with the original search. The specialist uses the visible tab and checks the page after acting. Plain links use checked direct navigation. For controls that need approval, listen to the exact action and say “approve action” or “reject action”. Say “stop computer” to stop the task. Closing a tab invalidates its references. A new search may replace the previous idle search tab. Save unfinished work before changing results.

Use public search terms only. Sentinel tries Bing’s public feed, then DuckDuckGo and Bing result pages, then an English Wikipedia reference search if necessary. It filters out weak matches, but relevance is not guaranteed. No additional search API key is needed. Search snippets are separate from observed page content. A graphical desktop and the installed Playwright Chromium browser are required for the visible window. Some systems may allow windowed mode only. If the window or site cannot open, Sentinel reports the limitation and offers available sources. A site may require manual sign-in or verification.

Run `node scripts/smoke-visible-search.mjs` on a graphical desktop to exercise the browser with intercepted fixture pages and an in-memory store. Add `--local-model` to exercise the local specialist. The test acts on synthetic controls only.

## Action handling

A single queue serializes computer tasks. The worker has typed browser, desktop and workspace-file actions, without an arbitrary shell tool. Interactive controls and native input require an expiring approval bound to the proposed action and observed target. Approvals can be reviewed in Computer or accepted with the exact spoken command after presentation. Model tools cannot approve their own actions. New workspace files are read back for verification. Browser click dispatch alone is not treated as proof of a business outcome.

Stop cancels model planning and prevents subsequent dispatch. Restart pauses uncertain tasks instead of replaying them. Public URL checks block private-network destinations and credential-bearing URLs. These checks and Docker isolation are an early implementation, not a security certification.

## My Sentinel and Obsidian memory

Open **My Sentinel** for a voice-led introduction, confirmed access preferences, conversation recall, and an optional vault connection. “Get to know me” starts a conversation that asks one question at a time and proposes preferences for review. Confirmed preferences are available to the conversation agent and local computer specialist; this does not yet implement custom screen-reader reading order or assistive-device drivers.

Captured Sentinel messages persist in the local SQLite store and are indexed across chats and calls, including messages outside the live model's recent-context window. The user-authorized planning summary in `work/planning-memory.md (a private, optional local file)` was imported with `node scripts/import-planning.mjs`; it is explicitly labeled as a summary, not a complete external-chat transcript. Other applications' conversations are not automatically imported. Retrieval distinguishes user statements from assistant claims. My Sentinel allows individual messages to be excluded from future recall; this retains their original transcripts and cannot erase context already delivered to an active model session.

The Obsidian adapter reads only selected Markdown folders and the managed output folder. Choose the vault using the macOS folder chooser or enter an absolute path, then explicitly connect the chosen scope. No Obsidian plugin, account or API key is required. Hidden files, symlinks, hard-linked files, attachments and notes over 256 KB are excluded. Scanning is bounded to 2,000 notes, 24 MB, 10,000 directory entries and 16 levels; incomplete coverage is reported. File edits, renames and deletions refresh every ten seconds and before recall. Disconnect clears the vault retrieval index without deleting notes. The index is in-memory and rebuilt from durable sources on restart.

“Find passages” uses local SQLite full-text matching with word stems, **not semantic embeddings**. “Find an answer locally” uses the installed local model (default `qwen3.8:27b`, override `SENTINEL_MEMORY_MODEL`) to select quotations from retrieved passages. Every returned quotation must exactly match its cited source; otherwise it is omitted. This constrains invented text but does not prove that a source is correct or complete. It cannot find uncaptured material or guarantee recall when the wording differs substantially. If the local model is unavailable, source passages remain usable.

Vault passages stay local by default. A separate explicit setting allows requested passages to be returned to the existing hosted voice/text service. Conversations and confirmed My Sentinel preferences use the already-connected conversation service. Revoking vault sharing prevents new vault retrieval through its tools; it cannot retract previously shared content or conversation copies. API keys and runtime credentials stay outside vault notes.

The agent can propose new Markdown notes and access preferences, but has no approval tool. Review using My Sentinel, or say “save preference”, “save note”, or “reject memory” after the proposal is presented in the same voice call. Spoken approval is bound to the latest presented proposal for two minutes. Note proposals expire after fifteen minutes. Writes are restricted to the configured output folder, verify source versions, use a cooperating-writer lock and verify saved content. Existing-note updates retain a sibling `.sentinel-revision` file containing the previous content. Those revisions are not indexed and remain in the vault for manual recovery. Local malicious filesystem races and noncooperating editors are not a qualified security boundary.

My Sentinel export is a reviewed Markdown snapshot. Changes made to it in Obsidian become searchable, but do not silently activate preferences. Review and update the confirmed profile separately. Executable skills, automated training recording, Gmail, and a full plugin marketplace remain future work.

Optional live voice integration test (synthetic memory only, no microphone or personal vault):

```sh
node --env-file-if-exists=.env.local scripts/smoke-memory-voice.mjs
```

## Verified scope and limits

### Vault Brain

The **Brain** page visualizes the connected Obsidian vault locally. Nodes represent indexed notes; edges represent explicit wiki or Markdown links. Common inline/frontmatter tags can be enabled as separate nodes. Unresolved or ambiguous targets are distinguished from real notes. Search, folder filters, zoom/pan, a one-to-three-step neighborhood and an accessible connection list provide equivalent ways to explore. Selecting a note reveals incoming links, outgoing links and an option to read it locally or open it in Obsidian. Position and color are navigation aids, not evidence of semantic understanding.

Layout computation runs in a browser worker. At most 600 filtered nodes are drawn at once; the UI reports truncation and search can find other notes. Server graph limits are 3,000 total nodes and 12,000 edges, in addition to existing vault scan limits. Graph parsing supports common Markdown/wiki syntax, not every Obsidian plugin extension or arbitrary YAML. Graph data refreshes on entry and when Refresh graph is pressed. The original notes are never modified by graph exploration. Remote images are not loaded by vault-note previews.

Voice discussion of graph connections uses `vault_connections` and requires the same explicit hosted-sharing setting as vault search. The visual graph, list and note reader work with sharing off. This is Sentinel's graph implementation; it does not embed or change Obsidian's graph plugin. Format references: [Obsidian graph view](https://obsidian.md/help/plugins/graph) and [internal links](https://obsidian.md/help/links).

Verified on Apple Silicon macOS27.2 with Docker29.9.2 and guest Chromium156: real browser search with source links, live voice invoking search and receiving completion, local specialist page interpretation, guest file write/read-back, call minimization, native orb accessibility labels and native end-call control. Unit tests cover approvals, expiry/stale targets, cancellation, restart reconciliation, URL restrictions, task scoping and voice delegation.

Citrix, host application control, exact prior-window restoration, other operating systems, switch access, wake reliability and full VoiceOver/NVDA/Orca interoperability are not qualified. The original cross-platform PRD remains the product target. There is currently one local computer specialist, not the full set of PRD agent roles or a verified application-recipe library. Local app hosting does not make the hosted voice/text model offline; conversations, approved memory and requested task summaries still reach the connected model service.

```sh
npm test
npm run build
```

Source: server/computer.mjs (worker/broker), server/computer-tools.mjs (shared voice/text tools), server/voice.mjs, server/context.mjs, native/ContextOrb.swift, src/ComputerPanel.jsx, src/SentinelOrb.jsx and src/sentinel.css. Data and companion credentials remain under ignored data/. See [current product direction](PRODUCT-DIRECTION.md) and [prototype status](STATUS.md). Local work/ checkpoints are not published.

## Meetings & training

Open **Meetings**, prepare local speech once per page session, choose **Microphone / room audio** or **Shared tab audio**, and press **Start listening**. Shared audio depends on the browser/source; a source without an audio track is rejected. Tab capture processes audio only, although the browser requires selecting a video source too. It does not capture your microphone simultaneously. End any Sentinel voice call first. Wake detection is suspended while a meeting captures audio.

The dedicated English Whisper base model transcribes locally in a worker. Audio lives only in a bounded in-memory queue and is discarded after transcription. The local Ollama model (`SENTINEL_MEETING_MODEL`, default `qwen3.8:27b`) extracts notes, material ambiguities and first-person questions with exact transcript quotations. Later answers are marked **Possible answer** for review. Question invitations trigger the selected visible/screen-reader notice, optional tone or spoken cue; Sentinel never automatically speaks your question into the meeting. Processing is near-live, with chunking and model latency, not guaranteed instant recognition or complete detection. Names, numbers, overlapping speakers and critical instructions need review. Speaker names are suggested only with evidence and require confirmation; uncertain attribution remains labeled.

Optional microphone commands: “Sentinel pause notes,” “Sentinel stop notes,” “Sentinel read my question,” and “Sentinel next question.” Commands must occupy a recognized utterance by themselves; anyone near the microphone can trigger them. Pause releases the source; use the Resume button because a paused microphone cannot hear commands. Closing/reloading stops capture. Previously delivered text survives, but unprocessed in-memory audio can be lost on abrupt page closure. The server pauses orphaned sessions. A bounded backlog automatically pauses listening instead of silently dropping queued passages. Read-aloud uses an available local browser voice; the screen reader is the fallback.

**End meeting & save** stores the notes, clarification questions, possible/confirmed answers, gaps and full transcript as linked Markdown files under the connected vault’s `Sentinel/Meetings` folder, linked to `Sentinel/Meeting index`. They appear in Brain after refreshing its graph and in local vault recall. No existing note is overwritten; revised exports create new copies. If a vault save fails, the SQLite meeting remains available with a retry control. Hosted vault sharing stays governed by My Sentinel’s setting. Without a connected vault, meetings remain local until you connect and save them. Transcript corrections invalidate affected suggestions and allow reanalysis. Existing transcripts may be imported without audio; their time labels indicate passage order, not original timestamps.

Set up model assets with `npm run prepare:meeting`, then rebuild. Assets are pinned and use local ONNX runtime files; there is no hosted transcription fallback. `npm test` covers lifecycle/evidence/export behavior. `node scripts/smoke-meeting.mjs` uses synthetic macOS speech, local recognition and the actual local analyst in a temporary vault; it does not access the microphone or your real vault.

### Speaker fingerprints and names

**Track who is speaking** is enabled by default for new audio meetings. `npm run prepare:speakers` downloads pinned open models to `data/models` (not public assets): [pyannote segmentation 3.0 ONNX](https://huggingface.co/onnx-community/pyannote-segmentation-3.0) for turn/overlap detection and [WavLM speaker verification ONNX](https://huggingface.co/Xenova/wavlm-base-plus-sv) for 512-dimensional voice embeddings. These run in a native Node worker on this computer. The browser sends short PCM chunks only to Sentinel’s loopback server, then transcribes the attributed turns locally. No speaker audio or embedding goes to a hosted model. If tracking fails, text is preserved with unidentified speakers.

The **Who’s speaking** panel shows stable meeting labels and tentative name clues from explicit introductions or a direct hand-off followed by a response. Ordinary name mentions do not name a voice. Suggestions require confirmation; you can rename/clear a name or correct a passage’s speaker. With spoken controls enabled, “Sentinel, name speaker two David” confirms a name. This is a narrow command, not a general interpretation of meeting speech. Names and attribution appear in transcript/source citations and Brain exports; fingerprints never do.

Meeting fingerprints stay in server RAM, are compared only inside that meeting, and disappear on server restart or session eviction. This can create new anonymous labels when resuming after a restart. **Remember across meetings** requires a confirmed name, clear speech and an explicit permission checkbox. It stores a local biometric profile in the private SQLite database. Future matches remain tentative. **Forget voice** removes its embedding from active profile matching and removes unconfirmed suggestions derived from it; historical confirmed names remain. It is not a secure erasure of filesystem backups or database journals. Database/WAL/SHM permissions are restricted to the local account.

Similarity thresholds are conservative heuristics, not calibrated identity probabilities. Brief speech, noise, changing microphones, similar voices and overlap can produce unknown or split labels. The segmentation model represents up to three local speakers/two overlapping voices per short chunk; larger groups and real workplace audio require qualification. Names are not proof of role or authority. Speech and notes are reviewable drafts. Native inference requires the local Node app even when opening the UI on another device.

Verification: `npm test`; `node scripts/smoke-speakers.mjs` checks actual embeddings and alternating public sample voices in temporary files; `node scripts/meeting-ui-fixture.mjs --speakers` serves an isolated synthetic two-voice UI on port4318, with generated audio substituted for the microphone and a disposable vault. Never use this fixture as a real recording surface.

### Sentinel’s identity

`server/identity.mjs` supplies stable purpose instructions to every text and voice session, independently of memory retrieval. Sentinel is an accessibility tool **for those with limited abilities—a tool that meets them where they are**, following the creator’s preferred wording and each individual’s own terminology. Its purpose is to help people understand, remember and act within systems that would otherwise exclude them, while honestly distinguishing its mission from currently working capabilities. My Sentinel’s introduction reflects that purpose.
