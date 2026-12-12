# Optional portable Sentinel: proposed low-cost prototype

**Software is now the primary delivery direction.** A signed-in app on existing devices is intended to reduce end-user cost; this hardware remains an optional, unvalidated compatibility path. See [software delivery](SOFTWARE-DELIVERY.md).

Research checked December 12, 2026. This is an engineering proposal, not a hardware-tested product or purchase instruction.

## Smaller companion option

If AI processing runs in Sentinel software on an existing computer, an optional accessory can focus on microphone/speech, tactile stop and a small display or orb. This could be a smaller form factor than the standalone tablet; dimensions, parts and price have not been selected. It depends on the paired processing device and is not the same as housing a full local LLM. See the [three delivery options](SOFTWARE-DELIVERY.md#three-delivery-options).

The bill of materials below applies only to the **standalone tablet research track**, not to this smaller companion.

See the [compact KVM and industrial design brief](DESIGN.md) for the smaller bridge direction, physical constraints and open contributor questions.

## Proposed signal path

```mermaid
flowchart LR
    Target[Target computer] -->|HDMI screen and audio| KVM[Hardware KVM bridge]
    KVM -->|USB capture| Tablet[Battery-powered tablet]
    Tablet -->|Keyboard and mouse commands| KVM
    KVM -->|USB HID| Target
    Mic[Tablet microphone] --> Listen[Independent local listening worker]
    Listen --> Brain[Replaceable local model and orchestrator]
    Tablet --> Brain
    Brain --> Speak[Speech output]
    Brain <--> Memory[My Sentinel and local Brain memory]
    Brain -->|Optional explicit fallback| API[External model service]
```

This is the proposed portable architecture. The current desktop preview has different runtime boundaries; see [STATUS](STATUS.md) and [ADR 0001](decisions/0001-local-preview.md).

## Hardware-track proposal

If pursuing the optional device, prototype an 8 GB physical-RAM Android mini-tablet with a small local multimodal model and a USB video/audio/HID bridge. Reuse a suitable tablet when available. Use the Headwolf FPad5 as the currently priced new-device baseline. Do not buy an e-reader or a 2–3 GB tablet to run the complete system. The target is approximately $190–230 before tax, shipping, cellular service, and target-specific adapters. This is a planning allowance; hub compatibility and final checkout prices are unresolved.

The user requires model independence, battery portability, their own compute/browser, contextual screen reading, hands-free operation, persistent memory, and computer control without installing Sentinel on the target computer. They prefer a small screen and suggested repurposing a Kindle or smaller tablet. Do not substitute a remote server as the accepted architecture.

## Bill of materials

| Part | Evidence and cost | Qualification still needed |
| --- | --- | --- |
| Headwolf FPad5 | Official page lists $129.99, in stock; 8.4-inch, G99, 8 GB actual RAM plus 8 GB virtual, battery, cameras, dual-SIM 4G. | Sustained inference, exact delivered storage/radio variant, US carrier acceptance, concurrent USB host/audio/charging. |
| Sipeed NanoKVM-USB | Official repository lists $39.90/$49.90. HDMI capture, loop-through, USB keyboard/mouse; guide confirms video/audio transport. | Actual seller stock/landed price, USB 2 compatibility at chosen capture mode, native Android integration. Its supplied browser client requires desktop Chrome. |
| USB-C OTG hub, appropriate short cables/mounting | $20–50 engineering allowance, not a selected or verified kit. | Host/charging concurrency and physical fit. Target-specific video adapters may add cost. |
| Tablet audio, battery, Wi-Fi | Reused built-in components, included in tablet price. | Echo cancellation, battery runtime, microphone capture alongside USB audio. |

Sources: [tablet](https://headwolf-official.myshopify.com/products/headwolf%C2%AE-fpad-5), [KVM hardware/software](https://github.com/sipeed/NanoKVM-USB), [KVM audio/video guide](https://wiki.sipeed.com/hardware/en/kvm/NanoKVM_USB/quick_start.html).

The tablet page currently describes 256 GB storage whereas earlier research found 128 GB descriptions. Exact variant needs confirmation; do not treat either as guaranteed. Virtual RAM is storage-backed and does not replace physical RAM.

## Local brain and voice

The best new lead is LiquidAI LFM3-Omni-2B: image, video, audio and text input, speech/text output, and spoken tool requests. Its Q4_K_M backbone is listed at 1.1 GB; the Q4_K_M projector is 292 MB and Q8_0 projector 507 MB. These are file sizes, not working RAM or latency measurements. It has local llama.cpp support. It uses the LFM license, not Apache/MIT; retain replaceable model adapters.

Sources: [model](https://huggingface.co/LiquidAI/LFM3-Omni-2B), [files](https://huggingface.co/LiquidAI/LFM3-Omni-2B-GGUF/tree/main), [local runtime](https://huggingface.co/LiquidAI/LFM3-Omni-2B-GGUF).

Critical distinction: the documented LFM3 realtime conversation uses turns and supports response cancellation. That is not evidence of a native full-duplex model processing new speech inside the same generation. True native omni full duplex is documented for MiniCPM-o 4.5, but its published optimized setup calls for M4 Max with at least 24 GB RAM or Nvidia GPU with at least 12 GB GPU memory. That published route does not qualify the cheap tablet.

Sources: [realtime semantics](https://github.com/ggml-org/llama.cpp/blob/master/tools/server/README.md), [MiniCPM requirements](https://huggingface.co/openbmb/MiniCPM-o-4_5).

Proposed economical implementation: a continuously running local audio worker captures and transcribes the user while the multimodal worker generates speech or inspects a screen. Voice activity and echo cancellation identify interruptions; immediately flush audio playback, cancel generation, cancel pending actions, and process the correction. Track which spoken content was actually played. Small acknowledgements should not automatically terminate every response. Capture incoming speech throughout, including slow reasoning. This is a composed, interruptible voice system; do not advertise it as a proven native full-duplex LLM.

Offline speech building blocks exist in [sherpa-onnx Android](https://k2-fsa.github.io/sherpa/onnx/android/prebuilt-apk.html). This is a candidate architecture, not a benchmark on G99. Model replacement must preserve modality, interruption, tool-call and accessibility behavior; an OpenAI-compatible endpoint alone is insufficient.

## Eyes, ears, hands and context

- Eyes: capture the target's mirrored display over HDMI. Maintain a recent-frame buffer; run local OCR/change detection and inspect relevant crops. Keep screen coordinates and timestamps attached to observations. Re-observe before acting when the screen changes. Tablet camera is optional for physical surroundings.
- Ears: retain separate tablet-microphone and computer-audio streams. Route target meeting sound through HDMI, or explicitly configure an alternate capture path if it is sent only to a headset. Playback echo must not become user commands. Preserve transcripts, speaker corrections and meeting questions in local memory.
- Hands: send actual USB HID keyboard/mouse input through the bridge. Use observe-act-verify steps. A stop command cancels future queued actions and releases held keys/buttons; already delivered input cannot be undone by cancellation.
- Brain: keep My Sentinel preferences, conversations, training, meeting notes and first-person clarification questions on disk. Retrieve relevant passages rather than loading all history into model context. Obsidian Markdown and graph links remain portable.
- Orchestrator and skills: schedule research, reading and action roles through the same small model where practical. Keep audio/stop processing independent. Repeatable skills use explicit steps and observable outcomes; unsupported requests remain explicit. Complex novel planning may need a larger optional local/remote model.
- Own browser: runs on Sentinel's tablet. Target-computer control is a separate capture/HID channel; no requirement to install Sentinel on the employer computer.

Android needs a native foreground service, local inference bindings, UVC/UAC capture and serial/HID control adapters. The existing desktop Node services and hosted voice do not become Android-local automatically. Start with CPU inference; do not budget speed based on an unsupported Mali/NPU backend.

A generic USB-C charging/data port does not expose the target display. This budget bridge uses target HDMI plus USB. A one-cable target connection requires compatible video-capable USB-C hardware.

## Alternatives examined

- Kindle Desk Buddy demonstrates repurposing an e-reader as an interface with a companion computer, not hosting this whole workload. [Project](https://github.com/deskbuddy-app/desk-buddy).
- NanoKVM Go is a different device with local network/MCP control, two-way audio and USB-C DisplayPort capture. It could avoid the tablet's direct USB integration and supply the desired small display, but its 256/512 MB RAM does not host Sentinel's LLM. Price/stock evidence was inconsistent, so it is not included in the cheap BOM. [Official specifications](https://wiki.sipeed.com/hardware/en/kvm/NanoKVM_Go/introduction.html).
- Adafruit 4669 capture adapter is listed in stock at $19.95; its manual specifies HDMI audio and video. It still needs a separate HID bridge and hub, so savings over NanoKVM-USB are unproven. [Product](https://www.adafruit.com/product/4669).
- CH9329 plus USB-UART supplies hardware keyboard/mouse input; useful for a later custom bridge, with extra assembly/integration. [Guide](https://sjmf.github.io/kvm-serial/CH9329_GUIDE/).
- A community LFM3 voice assistant calls itself full-duplex; its README is not proof of native simultaneous model processing or tablet performance. Primary runtime semantics take precedence.

## Acceptance measurements before calling the design successful

These are proposed targets, not achieved results:

1. Offline: downloaded models, network disabled, complete screen reading, voice interruption, a saved skill and memory recall. No hosted inference calls.
2. Interruptibility: measure from detected speech to audible playback stop; aim below 300 ms. No queued click or held key after stop. Capture the whole correction while vision is busy.
3. Responsiveness: measure median and p95 first-audio latency; target typical short replies within 2 seconds after speech ends. Report slow cases and false interruptions.
4. Context/action: blinded fixture set of dialogs, menus, dense text, layout changes and Citrix-like remote screens; exact text checks and verified action outcomes. No extrapolation from one demo to every Citrix deployment.
5. Concurrent operation: screen, target audio, mic, speech, memory writes and charging together for at least an hour, recording memory peaks, heat, disconnects and battery drain.
6. Accessibility: voice-only onboarding and stop/recovery, screen-reader controls, first-person ambiguity questions, and individually chosen reading order. No essential touch-only step after setup.
7. Choose the exact tablet/hub only after this qualification. No available physical device was tested during this research; this is the remaining empirical blocker.
