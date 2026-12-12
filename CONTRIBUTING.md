# Help build Sentinel AE

Sentinel is an accessibility tool that meets people where they are. The goal is practical access: understanding a screen, choosing what to hear, acting on a task, remembering training and asking useful questions. Contributions should help solve those problems. We welcome better ideas, including ideas that replace parts of this proposal.

People with lived accessibility experience are design partners. You do not need to write code to contribute. Describe the task you want to complete, where access breaks down, and what a successful experience would be. Do not include private work screens, credentials, recordings or other people's personal information.

## Test with your own key

You can test the current software without buying Sentinel hardware. Follow the [BYOK setup steps](README.md#test-with-your-own-api-key), using your own supported API key and provider account. The current conversation adapter supports Gemini keys; other providers need adapter work. `npm run setup` prepares local speech and the dedicated browser. Choose API task assistance in Settings to avoid Ollama; the optional Docker desktop remains separate. Hosted usage is subject to your provider's limits and charges. Keep your key and personal test data out of public reports.

## Start with the evidence

Read [current status](docs/STATUS.md), [product direction](docs/PRODUCT-DIRECTION.md), [software delivery](docs/SOFTWARE-DELIVERY.md) and [design direction](docs/DESIGN.md). This repository contains a local development prototype. A screenshot demonstrates the interface, not working hardware or a live agent connection. The screenshot data is synthetic. Hardware compatibility, full-duplex local inference, sign-in and complete cross-platform access remain open work.

Use [GitHub issues](https://github.com/allen40213/sentinel-ae/issues) to propose an idea, report an access barrier or share a reproducible experiment. A short plain-language description is enough; the templates are optional. We are especially looking for:

- Contextual screen reading with user-selected content and reading order.
- Reliable voice interruption and stop, with affordable local inference and replaceable models.
- Smaller capture/HID hardware and practical enclosure designs, including cheaper reused components.
- Permission-aware native access on macOS, Windows and Linux, with tested screen reader and mobility workflows.
- Meeting clarification, uncertain speaker attribution, corrections and source-linked memory.
- Repeatable skills, orchestration and useful external-tool connections.

For experiments, distinguish a proposal, a simulation and an actual test. Include equipment/software versions, setup, steps, observed results, limitations and total cost where known. Do not describe an estimate as a measurement or a dependency's advertised feature as verified Sentinel behavior.

## Code and design changes

Follow [AGENTS.md](AGENTS.md) and [local development](docs/LOCAL-DEVELOPMENT.md). Keep changes focused, explain the user-visible outcome and record appropriate verification. Run `npm test` and `npm run build` for application changes. Include keyboard and assistive-technology observations where relevant; passing unit tests does not establish accessibility. Never use personal vaults or real meeting recordings in public fixtures.

Send a pull request with the problem, proposed behavior, evidence and remaining limits. Discuss major architecture changes in an issue first when useful, so collaborators can compare approaches before investing substantial work. Discussion should be respectful, specific and directed toward solutions. There is no requirement to disclose a diagnosis or justify an access need.

## License

Sentinel's original code and documentation are licensed under [Apache 2.0](LICENSE). Intentionally submitted contributions are covered by the license's contribution terms unless explicitly stated otherwise. Contribute only material you have permission to submit, preserve third-party notices and identify dependencies or assets with separate terms. Downloaded models and referenced hardware projects retain their own licenses; this repository does not relicense them.
