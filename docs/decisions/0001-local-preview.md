# ADR 0001: Publish the current local preview alongside the release architecture

Date: December 12, 2026. Status: accepted for documenting the existing preview, not a general-release certification.

## Context

The original PRD specifies a local Python/Qt core and native adapters for macOS, Windows and Linux. Development has produced a different, working preview: React/Vite, Node/Express/SQLite, a Swift macOS companion and a Docker Linux computer/browser. The creator authorized a configured hosted conversation service and later requested model-agnostic, primarily local portable hardware. Publishing the old requirements-only description would conceal both the progress and the remaining gaps.

## Decision

Publish the existing source and tests as a local development prototype. Preserve the original release requirements and identify these deviations:

- React/Node is the current preview stack; `requirements.in` remains historical architecture input.
- Voice/text conversation currently uses a provider-specific hosted adapter. Local meeting transcription, speaker processing, computer interpretation and vault retrieval are distinct services. There is no claim of an entirely offline conversation system or provider-neutral implementation.
- Captured conversations persist in SQLite; confirmed preferences and reviewed vault writes have separate review controls. This differs from the original approved-summary-only memory design. Forgetting an item from recall does not delete its transcript or retract information already shared.
- The macOS helper reads bounded accessibility context and displays controls. It does not supply general host input or all original native capture/OCR functionality.
- One local specialist and typed action broker exist. The complete multi-role architecture, independent predicate DSL, enterprise recipe library and skill creator remain future work.
- Model downloads, local dependencies and source bootstrap are development setup. Release packaging, signed binaries, per-platform locks, assistive-technology qualification and comprehensive offline-egress evidence remain outstanding.
- Software-first signed-in delivery is the primary next delivery direction; accounts and hosted multi-user isolation are not built. The hardware proposal is an optional parallel feasibility track; it is not an Android port or validated device.

## Consequences

README and STATUS describe observed implementation; PRD and PLATFORMS retain release targets. New features must not silently inherit a “verified” label from this preview. Hosted behavior remains visible and user configured; portable/local work must preserve service boundaries and replaceable capability adapters. Hardware estimates are dated research, not product availability or performance promises.
