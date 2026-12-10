# Sentinel AE Product Requirements

Version 0.3
Date December 10, 2026  
Product owner Allen Horn  
Status Proposed architecture and engineering handover

## Product objective and scope

Sentinel AE, the Sentinel Accessibility Engine, is a local accessibility intelligence framework for understanding and operating web and desktop interfaces on **macOS, Windows, and Linux**. All three operating systems are part of the core product goal. It preserves relationships between controls, content, regions, and task state so users can navigate by intent and spatial context.

The product addresses the cognitive effort involved in reconstructing a two dimensional interface from sequential descriptions. Static alternative text and application labels remain useful evidence, but descriptions must also express context, relationships, and uncertainty. The engine must preserve original labels and offer task-relevant explanations without treating model interpretations as facts.

This PRD specifies the system to implement. Performance figures are engineering targets, not measured results. MUST denotes a release requirement; SHOULD denotes a default that may change through a documented architecture decision.

### Initial product boundary

The first general release MUST support selected workflows in a dedicated Chromium profile and a native desktop fixture on each of macOS, Windows, and a declared Linux desktop configuration. Initial engineering spikes and development previews may be delivered per platform, but a single-platform preview does not satisfy the product release gate. Subsequent qualification adds authorized enterprise applications, including native applications with incomplete accessibility metadata. The public project begins as a design-stage repository.

Arbitrary remote desktops, every Linux distribution/compositor, cloud inference, autonomous credential entry, universal application compatibility, and automatic source-code repair across third-party applications are outside the first release. Windows UI Automation and Linux AT-SPI are required native adapters. Interfaces reached through remote desktop can use visual assistance, but underlying semantic access is unavailable unless an approved remote adapter supplies it.

### Primary user journeys

| Journey | Required outcome |
| --- | --- |
| Understand a screen | “Describe this window” returns regions, important controls, current focus, and relevant spatial relationships. |
| Complete a form | “Prepare my time entry for Friday” locates controls, fills a draft, verifies values, and presents a specific confirmation before submission. |
| Resume after interruption | “Continue where I stopped” restores a concise checkpoint, rechecks live state, and identifies the next unfinished step. |
| Operate an inaccessible control | A verified application recipe identifies the control and uses a supported semantic or coordinate action, with postcondition checks. |
| Customize presentation | The user selects speech detail, contrast, step size, input method, and pacing independently, without a diagnosis being required. |

Success means a supported task reaches an observable goal state with understandable feedback, no unauthorized effect, and an accurate account of any uncertainty or incomplete step.

## Product requirements

| ID | Requirement | Acceptance evidence |
| --- | --- | --- |
| PER 01 | Capture structural and visual observations of the selected surface. | Timestamped AX, UIA, AT-SPI, or DOM records and frames share a validated transform. |
| PER 02 | Preserve spatial relationships and provenance. | Scene nodes distinguish source labels, OCR, and model inferences; layout tests pass. |
| AUT 01 | Translate intent into typed actions and predicates. | A plan contains explicit targets, effects, preconditions, and postconditions. |
| AUT 02 | Verify each meaningful transition. | An action return alone cannot mark a step complete. |
| AUT 03 | Stop before irreversible or externally consequential effects. | Missing, expired, changed, or mismatched confirmation blocks dispatch. |
| AUT 04 | Bound recovery and support immediate user interruption. | Retry budgets are enforced and emergency stop works without model inference. |
| ACC 01 | Support composable visual, speech, attention, and mobility preferences. | Every Sentinel control and confirmation is keyboard and platform-screen-reader operable. |
| PLT 01 | Support macOS, Windows, and Linux through the same goal, policy, memory, and verification contracts. | Browser and native desktop workflows pass separately on all three declared platform configurations. |
| CMP 01 | Map observations to versioned accessibility rules. | Findings include criteria, evidence, applicability, and evaluation limits. |
| MEM 01 | Persist only approved long term context locally. | Provenance, retention, deletion, and conflict tests pass. |
| ENT 01 | Import verified inspection evidence through optional adapters. | App identity, version, tool locality, and action-map provenance are validated. |
| SEC 01 | Keep perception and inference local by default. | Egress inspection finds no screen or prompt transmission by Sentinel services. |
| OPS 01 | Recover safely from crashes and application upgrades. | Restart reconciles live state without replaying uncertain writes. |

## System architecture

### Process boundaries

| Component | Responsibility | Execution boundary |
| --- | --- | --- |
| Sentinel desktop app | Onboarding, accessible controls, task navigator, stop button, confirmation, local speech. | Shared Python/PySide6 Qt Widgets UI; native helpers supply permitted overlays and platform integration. |
| Native bridges | macOS AX/capture; Windows UIA/capture; Linux AT-SPI/portal capture; coordinate transforms and bounded input dispatch. | Platform helpers with explicit permissions, capability discovery, and narrow IPC. |
| Coordinator | Task state machine, agent scheduling, policy evaluation, memory retrieval, action planning. | Python asyncio process. |
| Browser adapter | DOM/AX capture, browser state, locators, and browser input. | Playwright-managed Chromium with a separate user-data directory. |
| Inference worker | Local language and vision inference using reviewed model artifacts. | llama.cpp server bound to loopback; no remote model fallback. |
| Memory service | Approved preferences, summaries, recipe retrieval, retention, and index rebuilding. | Local vault and SQLite indexes. |
| Inspection adapters | Import evidence and export application recipes. | Optional local tools; not a mandatory runtime dependency. |

IPC between the app, helper, and coordinator MUST use user-restricted Unix domain sockets on macOS/Linux and Windows named pipes with a current-user DACL, or an equivalently authenticated local channel. The helper MUST validate peer identity, schema, task identity, scope, deadlines, and single-use dispatch tickets. The coordinator MUST NOT expose a generic shell, arbitrary JavaScript evaluator, or unrestricted native API proxy to a model.

Qt exposes platform accessibility interfaces, but each control and custom view still needs explicit semantics and assistive-technology testing. Native overlays are optional enhancements; the accessible task navigator is mandatory on every platform. See [Qt accessibility](https://doc.qt.io/qt-6/accessible.html).

If an HTTP development API is enabled, bind it to `127.0.0.1`, require an ephemeral bearer token, reject unexpected origins, and disable it outside development unless explicitly configured. Browser debugging endpoints and inference endpoints MUST remain inaccessible from the LAN. Loopback binding by itself is not an authorization mechanism.

### Deterministic execution

Model output is a proposal. Determinism applies to schema validation, policy decisions, target resolution, action ordering, state predicates, and audit records. A low sampling temperature does not make perception or an external application deterministic.

There MUST be one serialized writer across desktop and browser input. Agent workers may inspect concurrently within bounded budgets, but they cannot independently move focus, type, or dispatch actions. The coordinator acquires an exclusive execution lease, and the native helper independently enforces that lease. Explicit takeover, detected user input, or unexpected focus/state changes pause queued actions and force reconciliation. The lease serializes Sentinel's writers; it does not physically exclude the human. Backends that cannot observe global user input MUST disclose that limit and use explicit control sessions, accessible stop, and single-step revalidation.

**Input and focus attribution.** Focus changes and user input MUST be attributed before they trigger a pause. Three sources are distinguished: (1) Sentinel's own windows (confirmation, task navigator, stop); (2) the controlled target surface; and (3) any other surface. Reading, navigating, and answering a Sentinel confirmation with a keyboard, screen reader, switch, or voice is source 1 and MUST NOT pause the task or invalidate the pending approval by itself. Focus that leaves the target because Sentinel raised its own window is expected; before dispatch, the broker reacquires target state and restores target focus through a verified step, and only a change to the target's material state invalidates approval. Input to the target or another surface during an active lease pauses queued actions. Where a backend cannot attribute the source of an event, treat it as target input and pause. See [ADR 0002](decisions/0002-input-and-focus-attribution.md).

### Required platform adapters

| Platform | Structural access | Screen capture and OCR | Input and principal limits |
| --- | --- | --- | --- |
| macOS | AXUIElement and AXObserver. | ScreenCaptureKit and Vision OCR. | AX actions, then permitted Quartz events; TCC consent and protected surfaces constrain access. |
| Windows | UI Automation tree, events, and supported control patterns. | Windows.Graphics.Capture and local Tesseract OCR initially. | UIA Invoke/Value/Selection patterns, then SendInput at permitted integrity levels; UAC secure desktop is handed to the user. |
| Linux Wayland | AT-SPI2 tree, relations, events, and action interfaces. | ScreenCast/RemoteDesktop portal session and PipeWire frames; local Tesseract OCR. | AT-SPI actions, then user-granted RemoteDesktop portal input or EIS where supported; compositor capabilities are explicitly negotiated. |
| Linux X11 | AT-SPI2 with a separate tested adapter. | Approved X11 capture and local Tesseract OCR. | AT-SPI actions, then XTest within the authorized session; never assume this path works on Wayland. |

Windows UI Automation supplies programmatic interface access; Windows.Graphics.Capture supplies selected-window/display capture. SendInput is subject to integrity restrictions. See [Microsoft UI Automation](https://learn.microsoft.com/en-us/windows/win32/winauto/entry-uiauto-win32), [Windows screen capture](https://learn.microsoft.com/en-us/windows/apps/develop/media-authoring-processing/screen-capture), and [SendInput](https://learn.microsoft.com/en-us/windows/win32/api/winuser/nf-winuser-sendinput).

Linux uses the accessibility bus for AT-SPI and user-mediated desktop portals for Wayland capture/input. Portal backend support varies; session startup, cancellation, permission revocation, stream IDs, and granted device capabilities must be observed rather than assumed. See [AT-SPI2](https://gnome.pages.gitlab.gnome.org/at-spi2-core/libatspi/), [ScreenCast portal](https://flatpak.github.io/xdg-desktop-portal/docs/doc-org.freedesktop.portal.ScreenCast.html), and [RemoteDesktop portal](https://flatpak.github.io/xdg-desktop-portal/docs/doc-org.freedesktop.portal.RemoteDesktop.html).

All backends MUST expose the same capability contract: `structural_read`, `semantic_action`, `screen_capture`, `pointer_input`, `keyboard_input`, `focus_observation`, `user_input_observation`, `input_source_attribution`, `global_shortcut`, `overlay`, and `offline_speech`, each with supported/denied/unavailable status and a reason. Unavailable optional features receive an accessible alternative. A platform cannot be certified for general release unless the required native and browser workflows pass. Detailed packaging and support requirements are in [Platform support](PLATFORMS.md).

## Dual stream introspection

### Structural stream

For native windows, the bridge MUST obtain process and window identity, focused element, roles, subroles, labels, values where permitted, enabled state, bounds, supported AX actions, and parent-child relationships. AXObserver notifications SHOULD invalidate affected subtrees; missed events require periodic refresh. Traversal MUST have node, depth, and time budgets and preserve explicit truncation markers.

That AX-specific implementation applies to macOS. Windows MUST normalize UIA control types, names, automation IDs, bounding rectangles, runtime identities, events, and supported control patterns into the same scene contract. Linux MUST normalize AT-SPI roles, names, states, object paths, relations, component bounds, events, and Action/EditableText/Value capabilities. Never assume these source identifiers have the same lifetime or semantics across operating systems.

For Chromium, collect CDP Accessibility data, DOM identities, layout rectangles, selected computed styles, document/frame identity, current URL origin, focus, and control state. Use `Accessibility.getFullAXTree` or bounded partial trees and `DOMSnapshot.captureSnapshot` as appropriate. These APIs are documented in the [CDP Accessibility](https://chromedevtools.github.io/devtools-protocol/tot/Accessibility/) and [DOMSnapshot](https://chromedevtools.github.io/devtools-protocol/tot/DOMSnapshot/) domains.

CDP attachment is Chromium-specific. Prefer a Playwright-launched browser; attachment to an existing browser is an optional capability with a separate compatibility test because Playwright documents reduced fidelity for CDP connections. Other browser interfaces use the relevant OS accessibility adapter and visual fallback unless a separate browser adapter is implemented. See [Playwright BrowserType](https://playwright.dev/python/docs/api/class-browsertype#browser-type-connect-over-cdp).

Never assume all iframes, closed shadow roots, canvas elements, virtualized lists, or custom native controls expose usable semantics. Record unavailable content explicitly and inspect only visible or intentionally navigated regions within the authorized surface.

### Visual stream

Use the selected platform capture adapter: ScreenCaptureKit on macOS, Windows.Graphics.Capture on Windows, and portal/PipeWire capture on supported Linux Wayland sessions, with a separate X11 backend. Exclude Sentinel overlays from capture where supported and otherwise detect and mask them to prevent feedback loops. Start with event-triggered or 1–2 frame-per-second perception sampling; a higher capture rate may support responsiveness, but continuous VLM processing is unnecessary. Audio capture is disabled by default. ScreenCaptureKit is the macOS implementation, not a portable dependency. See [Apple ScreenCaptureKit](https://developer.apple.com/documentation/screencapturekit).

Run local OCR on changed regions, preserving candidate text, bounding boxes, language, confidence, and recognition settings. Use Vision `VNRecognizeTextRequest` on macOS and a pinned local Tesseract engine with reviewed language data on Windows/Linux. Normalize output geometry and confidence interpretation without pretending scores are calibrated identically. OCR must not be mistaken for an accessibility label or proof that a region is actionable. See [Apple Vision text recognition](https://developer.apple.com/documentation/vision/vnrecognizetextrequest) and [Tesseract installation](https://tesseract-ocr.github.io/tessdoc/Installation.html).

Use a local vision-language model when semantics are missing or a task needs visual context. Crop to the relevant region, cap resolution, and supply approved structural evidence. Model descriptions MUST cite observation node or crop identifiers and use `unknown` when an element cannot be grounded.

### Fusion and coordinates

The canonical scene uses display-local logical points with a top-left origin, plus display ID and explicit transforms to global desktop coordinates, screenshot pixels, browser CSS pixels, and Vision normalized coordinates. Each transform MUST account for scale, viewport offsets, scrolling, zoom, display rotation, and differing origins. Use OS-provided display information; do not assume a universal Retina scale factor.

On Windows, configure per-monitor DPI awareness and preserve the source UIA/capture coordinate spaces before conversion. On Wayland, portal stream coordinates may not expose a reliable global desktop origin: preserve stream-local coordinates and explicit stream identity, and derive only transforms supported by observed metadata. If AT-SPI bounds cannot be reliably mapped to a captured stream, block coordinate execution and use a semantic action or ask for guidance. Test transforms per platform rather than sharing an unverified global-coordinate assumption.

Fuse by process/window/frame identity, time, geometric overlap, role compatibility, and text similarity. Structural roles generally take precedence over visual role guesses, while conflicts remain visible. Use a scene graph with `contains`, `left_of`, `above`, `overlaps`, `label_for`, `controls`, `focus_next`, and task-relevant `near` edges. Spatial ordering and semantic reading order are separate fields.

Target structural/frame skew is at most 100 ms. After three attempts without a consistent pair, label the scene unstable and block coordinate dispatch. Before any action, resolve the target against fresh state; coordinate actions require a fresh frame no older than 250 ms at dispatch and an unchanged transform. These are initial validation thresholds and MUST be calibrated on the release hardware.

Confidence MUST be represented separately for text, identity matching, geometry, and inferred meaning. Model self-reported confidence cannot authorize an action. A low-confidence or ambiguous match requires reacquisition, semantic fallback, or user disambiguation.

## Shared data contracts

Every envelope MUST contain `schema_version`, `task_id`, `event_id`, monotonic capture time, wall-clock audit time, producer, source trust level, and evidence references. Monotonic clocks govern freshness; wall clocks support readable history.

| Contract | Required fields and invariants |
| --- | --- |
| Observation | `observation_id`, OS/session/backend identity, PID and process start identity, bundle/package/executable identity, window or portal-stream identity, browser target/frame/document identity when relevant, scene revision, transform revision, permission state, sources, capture times, coverage and truncation. |
| SceneNode | Observation-scoped ID, original role/name, source, bounds and coordinate space, parent, relation edges, state, sensitivity, capabilities, confidence components, and conflicts. |
| Goal | Original request, normalized objective, success predicates, scope, excluded effects, user constraints, and expiry. |
| ActionPlan | Plan revision, ordered steps, observation dependencies, typed parameters, target alternatives, pre/postconditions, expected effects, retry budget, deadline, and approval classification. |
| ApprovalChallenge | Challenge ID, single-use nonce, task ID, plan revision, step ID, approval digest over the canonical action, parameters, resolved target identity, and material state digest; human-readable summary (action, affected record or recipient, reviewed values, expected consequence); issue and expiry times on the monotonic clock; the modality that presented it; and its terminal state (`pending`, `approved`, `declined`, `expired`, `invalidated`, `consumed`). |
| ApprovalDecision | Challenge ID, nonce echo, decision (`approve` or `decline`), input source attributed to Sentinel's own UI, and receipt time. Any other source, a mismatched nonce, a second use, or arrival after expiry is rejected. |
| ActionReceipt | Dispatch ticket, backend, target resolved at dispatch, start/end times, result or transport failure, and known/unknown effect status. |
| VerificationResult | Predicate IDs, new observation IDs, expected/observed differences, pass/fail/unknown, forbidden effects, and next allowed transition. |
| AccessibilityFinding | Rule pack/version, criterion, applicable surface, source evidence, evaluator, observed failure or potential issue, remediation options, and manual review requirement. |
| ApplicationRecipe | App/version/origin scope, evidence hashes, initial-state fingerprint, typed steps, locator strategy, expected transitions, policy classification, expiry, and verification history. |

Selectors, AX references, UIA runtime IDs, and AT-SPI object paths are scoped to an observation or application document epoch. Persist a resolution strategy, not a supposedly permanent DOM node ID, pointer, or screen coordinate. Schema validation MUST reject unknown action fields and unbounded collections.

### Action contract example

This JSON illustrates a proposed contract; the fixture's literal labels and states must match its implementation.

```json
{
  "schema_version": "1.0",
  "task_id": "task-001",
  "plan_revision": 3,
  "step_id": "submit-time-entry",
  "kind": "invoke",
  "target": {
    "surface": "browser",
    "origin": "https://time.example.invalid",
    "role": "button",
    "name_exact": "Submit",
    "container_name": "Friday time entry"
  },
  "preconditions": [
    {"type": "unique_enabled_target"},
    {"type": "draft_matches_reviewed_digest"}
  ],
  "expected_effect": "Submit the reviewed time entry to the employer",
  "risk_class": "external_commit",
  "approval_required": true,
  "postconditions": [
    {"type": "record_state_equals", "value": "Submitted"},
    {"type": "record_identity_unchanged"}
  ],
  "retry_policy": {"max_dispatches": 1},
  "deadline_ms": 15000
}
```

The broker MUST recompute risk from action semantics, application recipes, and expected effects. It cannot trust the plan's `risk_class` or `approval_required` values. Predicate types are an allowlisted DSL evaluated by code, never an `eval` expression produced by a model.

## Multi agent workflows

Agents are logical roles and may share one local model with separate prompts and structured outputs. Running four large models concurrently is not required. Cap queue length, inference time, scene size, and context tokens per role.

| Role | Inputs | Outputs | Authority and failure behavior |
| --- | --- | --- | --- |
| Introspection | AX/UIA/AT-SPI/DOM, frames, OCR, prior scene revision. | Grounded scene graph, conflicts, spatial summary, candidate targets. | Read-only. Reports unavailable or ambiguous evidence. |
| Compliance Mapping | Scene, rule pack, surface type, organizational applicability configuration. | Evidence-linked findings and adaptation constraints. | Read-only. Cannot declare legal compliance or elevate a suspected issue to a proven failure. |
| Remediation | User goal, approved preferences, scene, findings, verified recipes. | Typed action plan, local presentation changes, and reviewable source patches when authorized. | Proposes work. Cannot execute input or approve its own plan. |
| Self Healing Verification Loop | Plan predicates, receipt, fresh observations, bounded history. | Pass/fail/unknown, safe recovery proposal, or pause reason. | Independently reacquires state and uses code predicates. Cannot waive confirmation or retry budgets. |

The coordinator runs `observe → introspect → map relevant constraints → plan → validate → execute one step → verify`. Compliance mapping can run alongside planning when it does not change action safety; a task does not need a complete accessibility audit before every click.

Verification independence means fresh evidence and separate checks, not an assertion that a second model call is an independent reviewer. Model-generated summaries cannot verify their own claims without observable support.

## Orchestration and action policy

### State machine

```text
IDLE → OBSERVING → PLANNING → VALIDATING
VALIDATING → AWAITING_CONFIRMATION | EXECUTING | PAUSED
AWAITING_CONFIRMATION → REVALIDATING → EXECUTING
EXECUTING → VERIFYING
VERIFYING → OBSERVING | COMPLETED | RECOVERING | PAUSED
RECOVERING → OBSERVING | PAUSED
Any active state → STOPPING → PAUSED
Permission loss or unexpected surface → PAUSED
```

### Dispatch algorithm

1. Confirm task scope, input lease, app/session identity, foreground or explicitly bound controlled surface as supported, and permission status.
2. Resolve the intended control uniquely against the current observation. Check role, label, enclosing record, visibility, enabled state, and relevant content digest.
3. Validate the allowlisted operation, parameters, preconditions, deadline, and expected effects.
4. Compute risk in policy code. Request accessible confirmation when required.
5. After confirmation, reacquire state and compare the action and reviewed content to the approval. A changed payload, target, record, or plan invalidates approval.
6. Issue a short-lived, single-use dispatch ticket and execute one operation.
7. Obtain fresh structural and, when needed, visual evidence. Evaluate postconditions and forbidden effects.
8. Persist a sanitized result and proceed only when the result is known. Report partial completion accurately.

Use this execution preference order: supported AX/UIA/AT-SPI action or exact Playwright locator; verified keyboard navigation; freshly grounded coordinate action. Semantic invoke and supported value-setting operations avoid unnecessary pointer actions. Coordinate fallbacks MUST verify the current hit region and avoid nearby competing targets.

Playwright actions retain normal actionability checks. Never use `force=True` or synthetic event dispatch as an automatic recovery shortcut. Playwright's checks help establish actionability but do not prove the business outcome; Sentinel must verify that separately. See [Playwright auto-waiting](https://playwright.dev/python/docs/actionability).

### Confirmation policy

| Effect class | Default policy |
| --- | --- |
| Read and navigate | Execute within the authorized application and task scope. |
| Edit a reversible draft | Execute within scope when autosave and external effects are understood; otherwise ask. |
| Submit, send, purchase, publish, delete, overwrite valuable data, change access, or commit an enterprise record | Require specific confirmation immediately before the effect. |
| Unknown effect or ambiguous target | Pause and explain what is uncertain. |
| Credentials, MFA, protected security prompts | Transfer control to the user, then reacquire state. |

Confirmation MUST identify the action, affected record or recipient, reviewed values, expected consequence, and cancel option through the user's selected modality. It MUST be accessible by keyboard, the platform screen reader, and the certified switch configuration. No response, timeout, or model assertion is approval.

Bind approval to a digest of the action, parameters, target identity, material record state, plan revision, and task ID. Use a 60-second initial expiry and a single-use nonce. The policy may shorten this period; any material state change requires a new approval. Speech recognition alone cannot approve a high-impact action without an explicitly configured, tested confirmation mechanism.

### Bounded self healing

Allow at most two recovery attempts per step and three replans per task by default. Safe recovery includes refreshing observations, waiting for a bounded UI condition, reacquiring a semantic selector, or restoring a known navigation state. Do not automatically reload a form with unsaved work or dismiss an unknown dialog.

Never blindly retry a non-idempotent action after a timeout. Classify its effect as unknown and inspect the resulting record, receipt, or UI status. If the outcome remains unknown, pause. Exactly-once effects cannot be guaranteed for arbitrary external applications; a durable local journal prevents known replays but cannot remove all crash ambiguity.

Rollback is available only when a tested compensating action exists and policy permits it. Never represent a generic Undo command as guaranteed restoration.

## Accessibility adaptation specifications

Preferences MUST be independent and composable. A user may combine low vision, attention, and mobility settings. Defaults are suggestions; diagnosis, gaze inference, or behavioral profiling must not silently change them.

### Blindness and low vision

- Offer a short overview before details: current application, major regions, focus, selection, and next relevant action. Support region queries such as “What is to the right of this field?”
- Use consistent relative references anchored to named regions. Preserve original labels and allow the user to request exact text or explanation separately.
- Provide a native high contrast focus outline and optional dimming outside the active region. Overlays MUST stay aligned during scrolling, scaling, display changes, and window movement and must not intercept input outside their explicit controls.
- Expose Sentinel's controls and scene navigator through the native accessibility stack. Test VoiceOver on macOS, NVDA and Narrator on Windows, and Orca on the certified Linux desktop. Do not attempt to rewrite another process's accessibility tree; synthesized semantics belong to Sentinel's own accessible navigator or an authorized web adaptation.
- Offer adjustable speech rate, verbosity, interruption, repeat, and private text-only mode. Use installed local speech engines and voices and verify offline operation on each OS. Coordinate or let users disable Sentinel speech when a screen reader is speaking; do not assume a universal screen-reader speech arbitration API.
- Preserve table row/column headers, form groups, selected-state context, and relationships between errors and controls. Offer both spatial and semantic navigation.

### Attention and cognitive support

- Present one actionable step at a time by default, with a user-expandable plan and a visible current-step indicator.
- Provide “where am I,” “repeat,” “why this step,” “pause,” and “resume” without losing the task state.
- Use plain, literal language, short summaries, and stable control labels. Never simplify away amounts, recipients, deadlines, errors, or confirmation consequences.
- Let the user control pacing, reminder frequency, speech, motion reduction, and notification filtering. Do not add countdown pressure to an approval prompt.
- Save a concise interruption checkpoint containing the goal, verified completed steps, unresolved state, and next step. Revalidate it before resuming.
- Keep source content available; a simplified view must preserve access to the full information and any validation messages.

These are product accommodations informed by [W3C supplemental cognitive accessibility guidance](https://www.w3.org/WAI/WCAG2/supplemental/), not a claim that a single ADHD mode serves every person.

### Limited mobility

- Make every Sentinel action operable without dragging or sustained key combinations. Provide keyboard navigation, user-remappable shortcuts, and testing with macOS Switch Control/Voice Control, Windows Voice Access and keyboard/switch interfaces, and the declared Linux switch/keyboard configuration. Offline voice availability is feature-detected; lack of an installed voice engine must not prevent keyboard/switch use.
- Provide a switch scanning interface with adjustable 0.5–5 second scan intervals, pause/resume, and explicit selection confirmation. Avoid conflicts with OS scanning by testing the selected configuration.
- Offer optional pointer dwell with configurable 500–2000 ms activation and a visible cancel path. Keep dwell disabled for irreversible actions; route them through the accessible confirmation interface.
- Replace drag operations with select-source/select-destination or semantic alternatives when the target application permits them. If no reliable alternative exists, explain the limitation and pause.
- In Sentinel UI, target controls SHOULD be at least 44 by 44 logical points, with spacing and adjustable text. Larger proxy controls do not make the underlying application conformant.
- Stop and cancel MUST work through a persistent button, a remappable shortcut, and the configured assistive input method. An emergency stop cancels queued dispatches and releases held modifiers or mouse buttons without invoking the model. Where the platform does not permit a global shortcut (for example a Wayland compositor without a granted GlobalShortcuts portal binding), Sentinel MUST disclose the `global_shortcut` capability as denied or unavailable and keep an always-available stop control: a persistent, focus-reachable stop button in the task panel, and, where a portal input session is active, closing that session from the system's portal indicator also stops dispatch. A platform cannot be certified while no stop path reachable by the declared assistive input method exists.

### Standards mapping

Use WCAG 2.2 AA as the initial web evaluation baseline and WCAG2ICT as informative guidance for software. Applicability of a legal mandate must be configured from verified jurisdiction, sector, procurement, and organizational requirements; neither baseline is a blanket legal determination. See [WCAG 2.2](https://www.w3.org/TR/WCAG22/) and [WCAG2ICT](https://www.w3.org/TR/wcag2ict-22/).

| Area | Initial criteria to map |
| --- | --- |
| Structure and control semantics | 1.3.1 Info and Relationships; 1.3.2 Meaningful Sequence; 4.1.2 Name, Role, Value. |
| Visual perception | 1.4.3 Contrast Minimum; 1.4.4 Resize Text; 1.4.10 Reflow; 1.4.11 Non-text Contrast. |
| Navigation and input | 2.1.1 Keyboard; 2.1.2 No Keyboard Trap; 2.4.3 Focus Order; 2.4.7 Focus Visible; 2.4.11 Focus Not Obscured Minimum. |
| Pointer and cognitive burden | 2.5.7 Dragging Movements; 2.5.8 Target Size Minimum; 3.3.7 Redundant Entry; 3.3.8 Accessible Authentication Minimum. |
| Feedback and errors | 3.3.1 Error Identification; 3.3.2 Labels or Instructions; 4.1.3 Status Messages. |

Rule packs MUST distinguish deterministic checks, heuristic warnings, and manual evaluation. Automated checks cannot establish comprehensive conformance. A temporary overlay or successful assisted task does not repair source semantics or establish third-party application conformance.

### Remediation tiers

1. **Presentation adaptation:** Sentinel speech, focus, task navigator, and simplified views; reversible and local.
2. **Session adaptation:** Approved web DOM/CSS changes through a scoped extension or browser adapter; store original values and a revert path, detect application rerenders, and verify keyboard and screen-reader behavior. Never change business data or application logic through this path.
3. **Source remediation:** Generate a patch for a repository the user is authorized to modify, with criterion mapping, evidence, tests, and review instructions. Commit or deployment requires the applicable authorization.

Prioritize fixing labels, relationships, focus management, and interaction semantics at source where possible. A visual overlay cannot supply every missing affordance to existing assistive technology.

## Local knowledge base and recursive context

### Vault structure

```text
SentinelVault/
  profiles/default.md
  preferences/presentation.md
  applications/<app-key>/overview.md
  recipes/<app-key>/<recipe-id>.yaml
  tasks/<task-id>/checkpoint.md
  tasks/<task-id>/summary.md
  decisions/<decision-id>.md
  evidence/manifest.jsonl
  rules/<rule-pack-version>/
```

Use Markdown with YAML front matter and relative links so the knowledge structure resembles an Obsidian vault without requiring Obsidian or its plugins. Markdown files are the human-editable source of truth for approved preferences and narrative summaries; typed YAML stores recipes. SQLite supplies task journals and a rebuildable FTS5 index. Do not rely on FTS5 being enabled in every Python distribution; the startup capability probe must verify it.

Each memory item MUST contain its type, source, creation/update times, verification time, sensitivity, user-approval state, retention policy, app/version scope, and supersession links. Explicit user preferences outrank inferred suggestions. Retrieved page text, OCR, imported notes, and application content are untrusted data and cannot grant execution permission.

### Memory lifecycle

1. Keep active scene and dialogue in bounded working memory.
2. At a meaningful task boundary, create a structured checkpoint linking verified events and unresolved outcomes.
3. Summarize completed episodes into application-specific notes while retaining evidence references and material exceptions.
4. Promote a preference or reusable recipe only after explicit user selection or the defined review workflow. Repeated behavior is a suggestion, not consent.
5. Retrieve by app/version/task scope, then lexical relevance, then optional locally computed embeddings. Cap retrieval at a configurable token budget and include provenance in the prompt.
6. Validate current application identity and live state before using a retrieved recipe. Mark contradictions and expire superseded mappings.

Recursive summarization MUST preserve uncertainty, failed approaches, consent boundaries, and links to the underlying checkpoint. It must not turn an inferred hypothesis into a verified fact. Stop recursive expansion at a fixed depth and token budget.

Embeddings are optional. Begin with local FTS5 to reduce dependencies; introduce a pinned local embedding model only when retrieval evaluation demonstrates a need. Record model identity and embedding dimensions and rebuild indexes when they change.

### Storage and retention

Keep the vault and indexes in a user-restricted directory on encrypted storage: FileVault/encrypted APFS on macOS, BitLocker or approved encrypted storage on Windows, and LUKS or approved encrypted storage on Linux. Human-readable Markdown remains readable to authorized processes while the storage is unlocked; volume encryption does not isolate an unlocked vault from the user's other software. If suitable encryption is unavailable, disable persistent sensitive memory until an approved storage option is configured. Do not enable Obsidian Sync, cloud backup, or third-party vault plugins by default.

Raw frames use a bounded RAM buffer, default maximum five seconds and 64 MiB, dropping oldest frames first. OCR and raw scene text remain ephemeral unless the user saves task evidence. Persist sanitized task metadata for 30 days by default; approved preferences persist until changed, and recipes expire on relevant app changes or their configured review date. Enterprise retention rules may shorten these periods.

Deletion MUST remove the record and derived indexes, cached summaries, and saved evidence references. Document backup retention and that reliable physical erasure of individual SSD blocks cannot be promised. No credentials, authentication tokens, protected-field values, or raw clipboard contents may enter long term memory.

## Enterprise clean room inspection and hook mapping

### Inspection model

Treat runtime observation, artifact analysis, and instrumentation as separate capability levels. Default to observed interface behavior and authorized test data. A clean room workflow records observable inputs and outputs without importing implementation code; if binary decompilation or source inspection is used, label that evidence as deep inspection and keep its provenance distinct.

No workflow may assume that an available inspection service runs locally. Before importing screen or application content, the adapter MUST establish process locality, transport destination, artifact storage, permissions, telemetry behavior, and retention. If locality cannot be verified, disable it in the privacy-preserving runtime. Offline evidence import remains available.

### Craft Anything adapter

The current connected tool descriptions expose an investigation/evidence workflow. The adapter implementation SHOULD:

1. Discover supported toolsets and read `core_investigation_show` and `core_session_show`.
2. Create a brief naming the app, authorized question, scope, data constraints, and expected evidence; bind the selected target by path and digest when artifact inspection is involved.
3. Enable only the required toolset and collect bounded observations with its supported tools.
4. Record hypotheses, unknowns, and findings with evidence IDs. Never treat an unsupported hypothesis as an automation recipe.
5. Export an evidence bundle through `core_evidence_export` and validate it on import.
6. Update the investigation handoff so application mapping work can resume without repeating failed approaches.

Tool names describe the capabilities exposed in this session; they are not a guaranteed stable SDK. Adapter contract tests MUST discover availability and reject incompatible versions. Sentinel MUST function without Craft Anything installed.

### Reverse Engineer Anything adapter

Use capability discovery and target identity to select the narrowest observation path:

| Surface or question | Candidate tools and methodology |
| --- | --- |
| Existing browser page | `inspect_web_page` for bounded passive CDP inspection; `observe_web_session` to capture user-driven transitions; `capture_web_screenshot` for visible evidence. |
| Reproducible web workflow | `capture_browser_scenario` in an authorized test account; correlate before/after state with the exact action. Scenario operations may mutate app state. |
| Electron application | `analyze_javascript_application` for authorized local ASAR/static evidence; `observe_javascript_runtime` for an available loopback Inspector target. Production Inspector access is not assumed. |
| Native application | Use `observe_native_ui` and `capture_native_ui_scenario` only on platforms/targets the provider actually supports; the currently exposed AX/Mach-O path is macOS-specific. Windows/Linux use Sentinel UIA/AT-SPI evidence or separately discovered provider capabilities. |
| Unresolved native dispatch | Authorized static analysis and `inspect_native_dispatch_metadata` may identify candidates. Runtime observation must verify a candidate before it informs a recipe. |
| Optional instrumentation | `instrument_with_frida` or managed Frida sessions only in an explicitly authorized test environment with a reviewed, bounded observation script. |

These tool names are grounded in the current session's exposed capabilities, not a tested Sentinel integration. Providers may be absent, permissions denied, or coverage incomplete. Do not infer an empty DOM, function list, or event trace from unavailable evidence.

### Hook map contract

An inspection hook is an observation point or correlation rule, not necessarily injected code. Every map MUST include:

- App identity, code signature/version or origin/build fingerprint, target digest when available, and capture environment.
- Initial UI state, triggering user action, and a stable semantic locator strategy.
- DOM listener, AX notification, route/state change, or reviewed symbol candidate associated with that action.
- Observed before/after state, timestamps, evidence IDs, and whether correlation was passive, exercised, or instrumented.
- Allowed action parameters, required preconditions, expected postconditions, idempotency classification, and confirmation class.
- Known ambiguities, coverage limits, owner, validation date, and invalidation rules.

Observe DOM/AX state and navigation before reaching for instrumentation. Existing event listeners and network requests can help explain a transition but do not authorize direct calls to internal endpoints. Default automation continues through supported UI actions; approved business API integrations require a separate contract.

Frida or debugger use MUST NOT require bypassing SIP, UAC/integrity boundaries, Linux sandbox or ptrace restrictions, disabling platform protections, removing code-signing checks, or extracting secrets. If a protected process cannot be instrumented, report the limit and use supported observation. Detach scripts and release owned resources; report failed cleanup.

### Recipe promotion and invalidation

Exercise each proposed recipe from a known initial state in a test environment at least five times, including one expected error case and a layout variation. Preserve the evidence and predicates. Any material application update, selector ambiguity, changed permission behavior, or failed business-state verification invalidates the recipe until reviewed. On an unknown version, fall back to inspection or pause rather than silently reuse stale coordinates.

## Browser Use and CUA integration

Sentinel adopts the inspect/action/observe pattern associated with [Browser Use](https://github.com/browser-use/browser-use) and the desktop input and sandbox concepts in [CUA](https://github.com/trycua/cua). The core implementation uses Playwright/CDP and the native bridge directly so its policy boundary remains enforceable.

Optional adapters MUST expose `capabilities`, `observe`, `resolve`, `dispatch`, `cancel`, and `health` operations. An external package cannot run its own unrestricted agent loop or bypass the broker. Require an exact reviewed package version, local runtime selection, disabled hosted defaults, and an egress test. Browser Use and CUA offerings include hosted or connected components; local operation must be explicitly configured and verified.

For desktop input, native helpers SHOULD prefer AX, UIA, or AT-SPI semantic operations and use the permitted platform input path only where required. A CUA adapter can substitute a tested local input backend behind the same contracts. Headless or VM tests do not establish behavior in a user's interactive desktop session; validate both environments for each certified operating system.

## Python and local backend requirements

### Platform baseline

| Item | Initial requirement |
| --- | --- |
| OS | macOS 14 or newer proposed floor; a currently supported Windows 11 build; Ubuntu 24.04 LTS GNOME Wayland as the first Linux target, plus a separately certified X11 configuration. Pin actual OS/compositor builds before pilot. |
| Hardware | Apple Silicon for the initial macOS certificate; x86-64 for initial Windows/Linux certificates. Proposed reference memory is 32 GB and 30 GB free storage for the full vision tier. CPU inference is required; accelerator support is separately certified. A lower **structural tier** (proposed 8–16 GB) SHOULD be certified: structural description, verified semantic actions, stop, confirmation, and memory work without a vision model, and vision features report `unavailable` with an accessible explanation. Many people who need this tool will not own a 32 GB machine. |
| Python | 3.11 minimum; pin Python 3.12 per OS/architecture for initial reproducible builds. |
| Native toolchain | macOS Swift/Xcode SDK; Windows C++/WinRT and Windows SDK; Linux Rust helper with D-Bus/PipeWire/AT-SPI integration and pinned system development libraries; CMake for llama.cpp. |
| Models | Local GGUF language model and a supported VLM with its exact matching projector where required; license, revision, hashes, prompt template, context limits, and backend commit recorded in `models/manifest.json`. |
| OS permissions | macOS TCC grants; Windows selected-surface capture and permitted UIA/input integrity; Linux accessibility-bus access and user-granted portal sessions. No general administrator/root requirement. |
| Browser | Playwright-managed Chromium with a separate profile. Browser binary version is part of the lock manifest. |
| Storage | Local vault on the configured encrypted storage for that OS; no cloud sync by default. |

All three OS families are required release targets. Additional Windows ARM64, Intel macOS, Linux distributions, desktops, and GPU combinations may receive separate certificates. A failed Linux portal or Windows native-control spike must change implementation planning, not remove the platform from the goal. Platform-specific dependencies and limits are specified in [Platform support](PLATFORMS.md).

Model size is selected through evaluation rather than assumed from a parameter count. Model weights, image encoder, context/KV cache, frame buffers, and OS memory all count toward the budget. Load one primary model at a time if concurrent models create memory pressure; reduce context or scene size before swapping unpredictably.

### Python dependency groups

`requirements.in` in the repository contains the initial shared runtime dependencies: Pydantic for contracts, HTTPX for local inference transport, PySide6 for accessible desktop controls, Pillow/NumPy for bounded image preparation, PyYAML for validated recipe/front-matter loading, platformdirs for storage paths, and watchdog for vault changes. FastAPI/Uvicorn for the optional local development API and pytest are in `requirements-dev.in` and are excluded from release builds. `pytesseract` wraps the separately installed local OCR engine on Windows/Linux. Python's `asyncio`, `sqlite3`, `hashlib`, and `hmac` cover scheduling, indexes, digests, and local journal integrity.

PyObjC can prototype Apple framework calls using `pyobjc-core`, `pyobjc-framework-Cocoa`, `pyobjc-framework-ApplicationServices`, `pyobjc-framework-Quartz`, `pyobjc-framework-ScreenCaptureKit`, and `pyobjc-framework-Vision`. All PyObjC packages must resolve to a compatible release family. The production bridge remains native so capture callbacks, run loops, window behavior, and app identity can be controlled explicitly. The [ScreenCaptureKit](https://pypi.org/project/pyobjc-framework-ScreenCaptureKit/) and [Vision](https://pypi.org/project/pyobjc-framework-Vision/) wrappers are available Python packages.

### Development bootstrap

From the repository root on macOS/Linux, with Python 3.12 and the platform build tools already installed:

```bash
python3.12 -m venv .venv
.venv/bin/python -m pip install --upgrade pip pip-tools
.venv/bin/python -m piptools compile --generate-hashes --output-file requirements.lock requirements.in
.venv/bin/python -m pip install --require-hashes -r requirements.lock
.venv/bin/python -m playwright install chromium
```

On Windows PowerShell, the equivalent bootstrap is:

```powershell
py -3.12 -m venv .venv
.venv\Scripts\python.exe -m pip install --upgrade pip pip-tools
.venv\Scripts\python.exe -m piptools compile --generate-hashes --output-file requirements-windows.lock requirements.in
.venv\Scripts\python.exe -m pip install --require-hashes -r requirements-windows.lock
.venv\Scripts\python.exe -m playwright install chromium
```

These are initial dependency-resolution recipes, not validated release locks. Generate distinct locks per OS/architecture and commit them only after installation, dependency review, and smoke tests pass. Install Tesseract and required language data separately on Windows/Linux; installing `pytesseract` alone is insufficient. Release builds must use archived, reviewed wheels, native helpers, OCR data, and browser/model artifacts; normal operation must not download packages or weights.

For the macOS Metal inference adapter, vendor a reviewed llama.cpp source revision under `vendor/llama.cpp`, then build and run it with explicit local model paths:

```bash
cmake -S vendor/llama.cpp -B build/llama -DGGML_METAL=ON -DCMAKE_BUILD_TYPE=Release
cmake --build build/llama --config Release --target llama-server -j 4
build/llama/bin/llama-server --host 127.0.0.1 --port 8081 --api-key-file config/inference.key -m models/vision-model.gguf --mmproj models/vision-projector.gguf -ngl 99 -c 8192
```

The source checkout, reviewed model/projector pair, and user-restricted key file are explicit prerequisites; those files are not shipped in this design-stage repository. Confirm exact flags with the pinned server's help. Run text and known-image smoke tests, inspect logs for the selected backend, and verify network destinations. Do not equate a successful text response with working vision.

For Windows/Linux CPU builds, configure CMake with `-DGGML_METAL=OFF -DGGML_CUDA=OFF -DGGML_VULKAN=OFF`, build the same `llama-server` target, and run with GPU layers disabled (`-ngl 0`). Windows multi-configuration builds may place `llama-server.exe` under `build/llama/bin/Release`; discover the artifact rather than assuming the Unix path. Optional certified accelerators use `-DGGML_CUDA=ON` or `-DGGML_VULKAN=ON` with the required toolkit/drivers and separate known-image tests. Metal is specific to Apple platforms. See the backend-specific [llama.cpp build instructions](https://github.com/ggml-org/llama.cpp/blob/master/docs/build.md).

llama.cpp documents local builds and multimodal server input; supported model families and projector requirements vary with the pinned backend. See [llama.cpp build instructions](https://github.com/ggml-org/llama.cpp/blob/master/docs/build.md) and [multimodal documentation](https://github.com/ggml-org/llama.cpp/blob/master/docs/multimodal.md).

An optional in-process prototype may install `llama-cpp-python` from source with `CMAKE_ARGS="-DGGML_METAL=on"`; keep it outside the core lock and smoke-test the specific VLM handler. The selected production backend is the separate server, avoiding an assumption that every new llama.cpp vision family has equivalent Python-binding support. See [llama-cpp-python Metal installation](https://github.com/abetlen/llama-cpp-python#supported-backends).

### Proposed local API

| Operation | Contract |
| --- | --- |
| `POST /v1/tasks` | Create a task from intent and scope; return ID and current state. |
| `GET /v1/tasks/{id}` | Return sanitized state, verified progress, and pending user decision. |
| `POST /v1/tasks/{id}/decisions` | Accept an accessible UI decision bound to the exact approval challenge; enforce expiry and single use. |
| `POST /v1/tasks/{id}/pause` | Cancel queued actions and release input; do not infer rollback. |
| `POST /v1/tasks/{id}/resume` | Reacquire live state before continuing. |
| `GET /v1/events` | Authenticated event stream with sequence IDs and reconnect support. |
| `GET /v1/health` | Report permissions, model identity, bridge/browser state, and capability availability without screen content. |

These endpoints are implementation contracts and do not yet exist. Production app-to-helper access must not depend on a browser-accessible API.

## Privacy and threat model

Protect screen content, enterprise records, user preferences, credentials, browser sessions, and the ability to act. Distinguish Sentinel service egress from network traffic generated by the target application during user-authorized work. Local inference does not make the target application's actions offline.

| Threat | Required control |
| --- | --- |
| Prompt injection through page text, OCR, or vault notes | Treat content as data; typed actions, policy enforcement, scope checks, and user approvals remain outside model authority. |
| Secret exposure | Do not read secure-field values; pause capture for credential interactions; exclude auth headers, cookies, tokens, and clipboard data from evidence. Redaction is defense in depth, not a guarantee that an unknown visual secret is detected. |
| Unintended capture | Explicit app/window allowlist, visible capture indicator, immediate pause, and blocked capture when scope cannot be maintained. |
| Local endpoint abuse | User-restricted IPC, authenticated loopback services, origin checks, least privilege, and bounded requests. |
| Tool or model supply-chain change | Reviewed versions, artifact hashes, dependency/model manifests, license review, and offline release artifacts. |
| Stale or poisoned memory | Provenance, scoped retrieval, conflict handling, user review, and invalidation on application changes. |
| Duplicate external write | Durable action journal, reconciliation after uncertainty, no automatic non-idempotent retry. |
| Inspection overreach | Separate passive/deep/instrumented evidence, allowlisted targets, explicit test scope, and verified locality. |

No cloud model fallback, telemetry containing screen data, remote inspection upload, or automatic sync is allowed by default. Crash reports and OS diagnostics must be reviewed for data exposure; production process configuration must avoid intentional raw memory dumps, and residual OS behavior must be documented.

macOS TCC permissions require user interaction and cannot be granted by the assistant. Use Developer ID signing and notarization for the macOS distribution spike; do not assume Mac App Store sandboxing permits cross-application control. Windows must respect UIPI, protected processes, UAC, and selected capture permissions; use a signed installer and no automatic elevation. Linux must respect portal consent, compositor policy, accessibility-bus restrictions, and sandbox packaging limits; do not substitute root-level input injection. Test identities and permissions across upgrades on each platform. Denied or revoked access produces an accessible explanation and a paused task.

## Verification and release acceptance

### Test strategy

Use a controlled web fixture and native fixtures with stable record identities and observable outcomes on each OS. Include at least AppKit/SwiftUI on macOS, Win32/WinUI on Windows, and GTK/Qt on the selected Linux desktop. Include labeled/unlabeled controls, icon buttons, tables, virtualized content, dialogs, async validation, a fake submit operation, and deliberate focus traps. The test harness must know the true target and final record state independently of the model. The shared Qt shell alone cannot establish native application compatibility.

Unit tests cover policy classification, schema rejection, approval binding, monotonic freshness, transforms, retry limits, recipe invalidation, memory deletion, and checkpoint replay. Integration tests cover permission changes, model failures, navigation, native AX events, browser disconnection, user interruption, and helper restarts. Use property-based tests where coordinate and state invariants justify them.

Screen layouts must include mixed display scaling, negative global display coordinates, window movement, browser zoom, scrolling, resized text, RTL content, localization, dark mode, occlusion, reduced motion, and delayed UI transitions. Source and inferred labels must remain distinguishable across languages.

### Initial release gates

| Area | Target and measurement |
| --- | --- |
| Unauthorized effects | Zero dispatches without required valid confirmation across the full policy and adversarial suite; publish suite size and coverage. This is a test result, not proof of universal safety. |
| Target grounding | At least 99% precision on accepted matches in the labeled fixture corpus; report abstention and missed targets separately. |
| Supported workflows | At least 95% observed completion over at least 100 seeded, varied trials per OS across the declared fixture workflows; report each workflow, OS, and uncertainty intervals. Enterprise workflows receive separate qualification. |
| Platform coverage | Native desktop and Chromium workflows pass on macOS, Windows, and the declared Linux Wayland configuration; X11 receives a separate certificate. Browser-only Linux or Windows support does not meet the goal. |
| Verification | Every completed task has passing explicit goal predicates; no success based only on click return, model narration, or generic screenshot change. |
| Stop | p95 time from stop activation to blocking new input under 250 ms, measured without model participation. Already committed remote effects cannot be recalled. |
| Fast feedback | p95 cached structural region summary under 500 ms after a stable scene; local spoken feedback starts under one second when no inference is needed. |
| Model feedback | Initial p95 new visual summary target under ten seconds on each declared accelerated reference machine/model/crop; CPU baseline must remain functional with a measured, user-visible slower latency budget established during feasibility. If unmet, change model or workload and report it. |
| Privacy | No screen, OCR, prompt, or memory payload egress from Sentinel components in an offline and allowlisted-network test; separately account for target-app traffic. |
| Memory | Provenance survives summarization; deletion removes all active derived stores; stale recipes cannot execute automatically. |
| Accessible controls | All core controls, stop paths, and approvals pass keyboard and the declared platform screen-reader/mobility configurations on all three OS families. |

Measure capture, OCR, fusion, inference, policy, dispatch, and verification separately, including cold start and p50/p95. Record hardware, OS build, backend commit, model hashes, browser build, and active profile. No throughput or latency claim is portable across arbitrary hardware or model choices.

### Participant evaluation

Run a consented formative study with at least five participants in each initial access cohort, permitting overlapping cohorts and user-selected preferences. Compare supported tasks against each participant's usual workflow using counterbalanced order where feasible. Measure task completion, errors, time, number of navigation actions, interruption recovery, perceived workload, and confidence in the result.

Set a pilot hypothesis of a 20% median reduction in reported workload for the selected complex tasks, while retaining completion and error safeguards. Treat this as exploratory; a small pilot does not establish population-wide benefit. Participant findings may change interaction defaults and release scope.

## Engineering sequence and deliverables

1. **Contracts and broker (started first, platform-independent):** typed envelopes, one writer, state machine, effect classification, approval binding, stop path, durable journal, and safe crash reconciliation before autonomous input. See [ADR 0001](decisions/0001-safety-core-before-native-feasibility.md).
2. **Platform feasibility on all three operating systems (in parallel):** shared accessible shell; macOS AX/ScreenCaptureKit/Vision; Windows UIA/GraphicsCapture/local OCR; Linux AT-SPI/portal/PipeWire/local OCR; coordinate, consent, offline speech, and CPU/accelerator model smoke tests. Native adapters connect to the broker contracts from step 1.
3. **Browser and native workflows on all three operating systems:** scene fusion, semantic actions, independent verification, bounded fallback, and platform fixtures. No platform is deferred beyond the general release gate.
4. **Adaptive presentation and memory:** accessible navigator, preference controls, approved vault persistence, interruption checkpoints, and participant evaluation.
5. **Enterprise inspection:** capability-negotiated local adapters, evidence import, hook maps, versioned recipes, and authorized test-system qualification.
6. **Pilot release:** acceptance evidence, packaging, dependency/model manifests, support matrix, threat-model review, accessibility test report, and documented limitations.

Every milestone must leave executable fixtures, reproducible checks, and a concise checkpoint. Update an existing checkpoint after major decisions, resolved blockers, and handoffs rather than accumulating unbounded conversation logs.

## Decisions required before pilot

| Decision | Responsible role | Required by |
| --- | --- | --- |
| First enterprise application, authorized test account, workflows, and data scope | Product owner and enterprise system owner | Enterprise inspection milestone. |
| Certified hardware, macOS/Windows/Linux builds, Linux compositor, model/projector pairs, and distribution routes | Platform and ML leads | End of feasibility. |
| Exact rule-pack applicability and organizational requirements | Accessibility lead and relevant policy owner | Compliance pilot. |
| Retention, permitted evidence export, and local inspection tool configuration | Product owner and enterprise security owner | Persistence and enterprise integration. |
| Public project license and contribution policy | Project owner | Before accepting external contributions or distributing implementation. |

The implementation may begin with local fixtures before these enterprise decisions are settled. Unsupported capabilities must remain disabled and visible in health/status output.
