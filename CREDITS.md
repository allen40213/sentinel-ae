# Credits and acknowledgements

Sentinel AE grows from a blind/low-vision creator's need to work, learn and participate in a visual world. Its purpose is to help people bridge access gaps with tools that understand context and act on their behalf. Open-source contributors make much of that work possible. We credit that work here and keep its licenses intact.

Sentinel's original code and documentation use Apache 2.0. Third-party projects, model weights, optional runtimes and hardware retain their own terms. Credit is not a claim that another project created or endorsed Sentinel. Public reference does not mean its implementation is bundled.

## Access checks

[Deque Systems and the axe-core contributors](https://github.com/dequelabs/axe-core) provide the web accessibility rules engine. Sentinel uses version 4.11.1 under MPL 2.0 for local checks of its own interface and its dedicated Chromium browser. Sentinel adds a task-oriented reading view, workaround suggestions and separately reviewed reporting. See the [license collection](public/third-party-licenses.txt) and [Access help guide](docs/ACCESS-HELP.md).

## Vercel Labs Skills: discovery adapted for Sentinel

[Vercel Labs Skills](https://github.com/vercel-labs/skills), by Vercel Labs and its contributors, is the open agent skills CLI/library and is licensed under [MIT](https://github.com/vercel-labs/skills/blob/main/LICENSE). Sentinel depends on the pinned `skills` package, version **1.10.1**. Its copyright and license text are preserved in the [third-party license collection](public/third-party-licenses.txt). This is a dependency integration, not a claim of authorship over their project.

Sentinel uses the library's `searchSkills`, `resolveSource` and `installSkills` APIs. The upstream project supplies discovery and installation. Sentinel supplies:

- Voice/text tools to find skills, list reviewed skills and read a selected skill for a task.
- A keyboard-accessible Skills view to inspect the repository, popularity signals, pinned commit, full instructions and upstream license before installation.
- Installation scoped to Sentinel's private data folder; no global coding-agent installation.
- Exact reviewed-instruction checks, original source/license retention, enable/disable controls and read-time change detection.
- Use through Sentinel's existing tools, sharing settings and action approvals. Imported scripts are not executed; skills requiring unavailable software or connectors do not automatically gain that functionality.

The upstream `find-skills` skill is available for review from `vercel-labs/skills`. It is not silently installed or represented as an original Sentinel skill. Each subsequently installed skill carries its own source, commit and license in the app. Sentinel's scoped `tar` dependency override is version 8.1.5 to avoid advisories in the published Skills package's older archive dependency; this does not modify the upstream source.

## Software used in the preview

The complete locked runtime/development/transitive inventory is in [DEPENDENCIES](docs/DEPENDENCIES.md), with [full installed-package license and notice texts](public/third-party-licenses.txt). Key integrations include:

| Project | How Sentinel uses it |
| --- | --- |
| [React](https://github.com/facebook/react) and React DOM | Accessible application views, state and controls. |
| [Vite](https://github.com/vitejs/vite) and [Vite React plugin](https://github.com/vitejs/vite-plugin-react) | Development server and production UI build. |
| [Express](https://github.com/expressjs/express) | Local API and serving the interface. |
| [Zod](https://github.com/colinhacks/zod) | Validation of tool arguments, actions and structured evidence. |
| [Lucide](https://github.com/lucide-icons/lucide) | Interface icons, paired with labels/access names. |
| [react-markdown](https://github.com/remarkjs/react-markdown) and its dependencies | Rendering conversations, notes and reviewed skill instructions. |
| [Playwright](https://github.com/microsoft/playwright) | Dedicated browser automation, real UI captures and browser verification. |
| [CUA](https://github.com/trycua/cua) | Optional dedicated Linux computer runtime and input/capture client; the guest image is pinned in `scripts/computer-start.mjs`. |
| [Google Gen AI SDK](https://github.com/googleapis/js-genai) | Server-side live conversation connection with each installation's own key. Hosted task requests also use the provider API directly. |
| [Transformers.js](https://github.com/huggingface/transformers.js) and [ONNX Runtime](https://github.com/microsoft/onnxruntime) | Local speech, segmentation and speaker-vector inference. |
| [ws](https://github.com/websockets/ws) | Local browser-to-server voice transport. |
| [Node.js](https://github.com/nodejs/node) and [SQLite](https://sqlite.org/) | Server runtime, built-in SQLite persistence and local retrieval. |
| [Ollama](https://github.com/ollama/ollama) | Optional local specialist inference in local task mode. |
| [TypeScript](https://github.com/microsoft/TypeScript), [tsx](https://github.com/privatenumber/tsx), [DefinitelyTyped](https://github.com/DefinitelyTyped/DefinitelyTyped) | Development tools and types. |

Playwright installs Chromium/Chrome for Testing under that browser's own licenses and notices. Node, Swift/macOS frameworks, Docker and the optional guest's operating-system components are separately installed dependencies, not relicensed Sentinel code. The container and browser distributions retain their component notices. Microsoft Bing's public RSS results and public search pages provide source metadata; fetched web pages remain their publishers' content.

## Downloaded local models

The preparation scripts pin revisions and retain each model card alongside its assets. Model files are downloaded by the tester and are excluded from this source repository. Model terms are separate from Sentinel's software license.

| Source and contributors | Adaptation/use | Pinned revision or selection |
| --- | --- | --- |
| [OpenAI Whisper](https://github.com/openai/whisper), converted by [Xenova / Hugging Face](https://huggingface.co/Xenova/whisper-tiny.en) | Quantized English speech for local wake/hands-free recognition; model card declares Apache 2.0 for this converted artifact. | `79fb389fc764e7c395bd330e9531d9d32ada7049` |
| [Xenova/whisper-base.en](https://huggingface.co/Xenova/whisper-base.en), based on OpenAI Whisper | Local meeting transcription; converted artifact card declares Apache 2.0. Original Whisper code retains its own MIT license. | `95bf40a508535962c6483ead40270b2e32267508` |
| [onnx-community/pyannote-segmentation-3.0](https://huggingface.co/onnx-community/pyannote-segmentation-3.0), based on [pyannote.audio](https://github.com/pyannote/pyannote-audio) | Local speech-turn/overlap segmentation; mirror's card declares MIT. | `733a93b6473d019a773298e08cefa686894b1854` |
| [Xenova/wavlm-base-plus-sv](https://huggingface.co/Xenova/wavlm-base-plus-sv), based on Microsoft's [WavLM / UniLM](https://github.com/microsoft/unilm/tree/master/wavlm) | Local speaker embeddings, tentative matching and opt-in named profiles. The downloaded card does not declare a license field; consult the upstream model's terms before redistributing weights. | `e61029603001bd11295c36d878698708bf59190f` |
| [Qwen](https://github.com/QwenLM) via Ollama | Configurable local computer/meeting/recall specialist; current code default is `qwen3.8:27b`. Users install a model separately. Its applicable model license depends on the actual selected artifact. | Environment-configurable; not bundled |

## Research and optional hardware references

The following inform proposals or comparisons; their code/weights are not currently bundled into Sentinel's runtime:

- [Sipeed NanoKVM-USB](https://github.com/sipeed/NanoKVM-USB) and [NanoKVM](https://github.com/sipeed/NanoKVM): capture, HID, packaging and optional bridge research.
- [Desk Buddy](https://github.com/deskbuddy-app/desk-buddy): research into reusing an e-reader as a companion display, not a claim of an onboard LLM.
- [llama.cpp](https://github.com/ggml-org/llama.cpp) and [llama-cpp-python](https://github.com/abetlen/llama-cpp-python): local multimodal runtime/build references.
- [LiquidAI LFM3-Omni](https://huggingface.co/LiquidAI/LFM3-Omni-2B) and [MiniCPM-o](https://huggingface.co/openbmb/MiniCPM-o-4_5): candidate-model and duplex-feasibility research, with their respective model terms.
- [sherpa-onnx](https://github.com/k2-fsa/sherpa-onnx): Android/offline speech research.
- [Browser Use](https://github.com/browser-use/browser-use): browser-agent reference in the original architecture research.

Additional standards, provider documentation and component sources remain linked where used in [REFERENCES](docs/REFERENCES.md), [HARDWARE](docs/HARDWARE.md) and the design documents. Thank you to these projects' authors and maintainers. Contributions that introduce another project must update these credits, dependency locks and applicable notices; credit should describe the actual use, not imply untested integration.
