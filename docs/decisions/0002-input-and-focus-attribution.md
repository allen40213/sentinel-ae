# ADR 0002: Attribute input and focus before pausing

Status: Accepted  
Date: December 10, 2026

## Context

The PRD said detected user input and unexpected focus changes pause queued actions. It also requires an accessible confirmation before consequential effects. Read literally, these conflict: raising the confirmation moves focus away from the target, and a screen-reader or switch user must press keys to read and answer it. Approving an action would pause the task it approves.

## Decision

Every focus change and input event is attributed to one of three sources before it is acted on:

1. **Sentinel UI**: confirmation, task navigator, stop control.
2. **Target surface**: the window or browser page under the active lease.
3. **Other surface**: anything else.

Rules:

- Sentinel UI input never pauses a task by itself and never invalidates a pending approval by itself.
- Focus leaving the target because Sentinel raised its own window is expected. Before dispatch, the broker reacquires target state and restores target focus as a verified step.
- Approval is invalidated only by a change to the bound digest: action, parameters, target identity, material record state, plan revision, or task.
- Target or other-surface input during an active lease pauses queued actions.
- If a backend cannot attribute an event, it is treated as target input and the task pauses. A new capability, `input_source_attribution`, reports this per platform.

## Consequences

- Assistive technology users can review and answer confirmations at their own pace.
- Platforms that cannot attribute input pause more often; that is disclosed, not hidden.
- Implemented in `src/sentinel_ae/core/lease.py` (`InputSource`) and tested in `tests/test_lease.py`.
