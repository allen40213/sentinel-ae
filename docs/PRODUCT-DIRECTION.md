# Current product direction

Updated December 12, 2026. These requirements extend the original PRD. They describe the intended product; consult [STATUS](STATUS.md) for implemented scope.

## Purpose and individual access

Sentinel is an accessibility tool for those with limited abilities—a tool that meets them where they are. It should support visual, auditory, mobility and cognitive access needs without requiring a diagnosis. Respect each person's own terminology. The goal is participation in work, learning and everyday life, including systems that offer inadequate accessibility.

## Voice and context

Voice is a primary interaction, with equivalent text and assistive-input paths. The desired interface uses a glowing, softly pulsating fog orb with reduced-motion support, explicit microphone state and accessible stop/end controls. When connected, compact controls should leave the user's work visible. Preserve the current work context and disclose when window or screen access is unavailable.

Contextual reading should let each person choose what is read and in what order: overview, errors, task-relevant controls, exact text or spatial relationships. Preferences must remain editable during use. A stored preference is not sufficient evidence that the renderer follows it.

## My Sentinel and Brain

Onboarding introduces Sentinel's purpose, describes only connected capabilities, and asks one question at a time. My Sentinel records confirmed access preferences and relevant context from captured conversations. Approved imports of external planning must retain provenance and distinguish summaries from complete transcripts.

The Brain connects a selected Obsidian vault, preferences, conversations, training and meeting records. The graph needs a useful nonvisual equivalent. Recall should answer a question or recover a step without forcing a person to scrub recordings or navigate a notebook manually; preserve source evidence and uncertainty.

## Meetings and learning

Capture authorized meeting audio, produce notes and identify missing steps, ambiguity, contradictions and capture gaps. When a facilitator invites questions, surface relevant first-person drafts, for example: “You mentioned earlier that I should send the application back. Which channel should I use?” Keep user control over asking the question. Preserve answers and unresolved gaps in linked Brain records.

Speaker attribution should separate voices, recognize explicit introductions or direct hand-offs as tentative clues, and allow confirmation/correction. A name merely mentioned in conversation is not a speaker identity. Cross-meeting fingerprints require explicit permission and local storage.

## Action, skills and plugins

Sentinel needs its own computer/browser and an orchestrator that delegates bounded tasks to specialist roles. Roles can share one loaded model. A skill creator should turn reviewed demonstrations/workflows into repeatable steps with verified outcomes. Plugins connect external services such as email; skills describe how to use those connections. No service is advertised as available before it is connected and tested.

Computer control requires fresh observations, observable outcomes and an immediate stop path. Native host control, Citrix and enterprise workflows need application-specific qualification; the product must state limits without pretending a screenshot or successful click proves completion.

## Software-first access and affordability

Prioritize a signed-in application on devices people already own. Account sign-in, secure multi-user hosting and cross-device access remain planned. Use a permitted local companion for native screen/input capability; browser sign-in alone does not supply it. Offer software-only, a smaller paired companion, and standalone portable AI options. A smaller companion can offload processing to an existing computer; a self-contained device needs its own compute. Dedicated hardware is optional for compatible situations where a software-only route is insufficient. Preserve the no-host-install route as a separate requirement for restricted computers. See [software delivery](SOFTWARE-DELIVERY.md).

## Optional portable hardware and models

The device should be small, battery powered, affordable and reusable where possible. Small tablets and repurposed hardware are candidates; a costly literal phone is not the default. It needs a screen, microphone/speech output, internet/data capability, actual target-screen capture and keyboard/mouse control, with no Sentinel installation on the target computer.

Prefer local inference and model-neutral capability adapters. Optional external inference should be explicit and cost-bounded. The user requested a “multi duplex LLM”: simultaneous listening, screen awareness, speech and natural interruption are the interaction goal. Native full-duplex models and composed interruptible systems must be evaluated and labeled separately. See [hardware](HARDWARE.md).
