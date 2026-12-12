# ADR 0002: Optional BYOK task processing and simplified setup

Date: December 12, 2026. Status: implemented preview, with single-account/macOS synthetic verification.

The creator requested that testers obtain core Sentinel functionality with their own key without configuring multiple large local models. The existing preview required Ollama for computer planning, meeting analysis and recall, and Docker even for browser tasks. The creator authorized continuing API use while hardware work develops.

Retain local task mode as the default. Add an explicit Settings choice that uses the tester's API for task assistance, describing screen observations/screenshots, meeting excerpts and preference sharing before selection is saved. Vault sharing remains separately opt-in. Local failure never silently turns on cloud processing. Speech transcription and speaker embeddings remain local. Existing approvals, observation validation, exact-source quotations and meeting evidence validation apply to both inference paths.

Probe configured and advertised models with the current key for conversation/tool requests, reasoning, structured image output and live voice handshake. Cache successful roles under a hash of that key; preserve no raw key in SQLite. A capability check is not a quality benchmark or account entitlement guarantee. No request uses a project-wide fallback credential.

Use a fresh dedicated Chromium session when no Docker guest is configured. This supports browser observation, search and approved browser actions. Keep the optional Linux guest for desktop applications. The browser is not an OS sandbox or general native host controller. A browser runtime and local audio assets are prepared by one setup command; source users still need Node and may need OS browser libraries. A signed graphical installer remains future work.

API processing may incur charges. This change does not create multi-user hosting, account sign-in, arbitrary provider adapters, native Windows/Linux helpers, enterprise compatibility or the optional hardware. Keep these boundaries visible in documentation and UI.
