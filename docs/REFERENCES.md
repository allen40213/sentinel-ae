# Sentinel AE Integration References

Primary sources supporting platform choices and standards. The PRD contains Sentinel-specific requirements; these references do not imply an implemented integration or product endorsement.

| Reference | Engineering use |
| --- | --- |
| [Apple AXUIElement](https://developer.apple.com/documentation/applicationservices/axuielement) | Native accessibility objects and supported actions. |
| [Apple ScreenCaptureKit](https://developer.apple.com/documentation/screencapturekit) | Selected surface capture and stream configuration. |
| [Apple Vision text recognition](https://developer.apple.com/documentation/vision/vnrecognizetextrequest) | Local OCR requests and recognition observations. |
| [Microsoft UI Automation](https://learn.microsoft.com/en-us/windows/win32/winauto/entry-uiauto-win32) | Windows accessibility tree, events, and control patterns. |
| [Windows screen capture](https://learn.microsoft.com/en-us/windows/apps/develop/media-authoring-processing/screen-capture) | Windows.Graphics.Capture and selected-surface capture. |
| [Windows SendInput](https://learn.microsoft.com/en-us/windows/win32/api/winuser/nf-winuser-sendinput) | Input dispatch and integrity restrictions. |
| [AT-SPI2](https://gnome.pages.gitlab.gnome.org/at-spi2-core/libatspi/) | Linux accessibility interfaces. |
| [ScreenCast portal](https://flatpak.github.io/xdg-desktop-portal/docs/doc-org.freedesktop.portal.ScreenCast.html) | User-mediated Linux capture and PipeWire streams. |
| [RemoteDesktop portal](https://flatpak.github.io/xdg-desktop-portal/docs/doc-org.freedesktop.portal.RemoteDesktop.html) | Granted input capabilities and combined capture sessions. |
| [Qt accessibility](https://doc.qt.io/qt-6/accessible.html) | Shared UI accessibility and platform integration. |
| [Tesseract installation](https://tesseract-ocr.github.io/tessdoc/Installation.html) | Local OCR engine and language-data requirements. |
| [CDP Accessibility](https://chromedevtools.github.io/devtools-protocol/tot/Accessibility/) | Browser AX structure. |
| [CDP DOMSnapshot](https://chromedevtools.github.io/devtools-protocol/tot/DOMSnapshot/) | DOM layout and selected computed styles. |
| [Playwright auto-waiting](https://playwright.dev/python/docs/actionability) | Actionability checks and their limits. |
| [Playwright CDP connection](https://playwright.dev/python/docs/api/class-browsertype#browser-type-connect-over-cdp) | Chromium attachment and fidelity limitations. |
| [llama.cpp build instructions](https://github.com/ggml-org/llama.cpp/blob/master/docs/build.md) | Local inference build. |
| [llama.cpp multimodal](https://github.com/ggml-org/llama.cpp/blob/master/docs/multimodal.md) | Supported multimodal inputs and model/projector requirements. |
| [llama-cpp-python](https://github.com/abetlen/llama-cpp-python) | Optional Python binding and Metal build configuration. |
| [PyObjC ScreenCaptureKit](https://pypi.org/project/pyobjc-framework-ScreenCaptureKit/) | Prototype framework wrapper. |
| [PyObjC Vision](https://pypi.org/project/pyobjc-framework-Vision/) | Prototype OCR wrapper. |
| [Browser Use](https://github.com/browser-use/browser-use) | Browser agent patterns and optional adapter discovery. |
| [CUA](https://github.com/trycua/cua) | Desktop input, sandbox, and evaluation concepts. |
| [WCAG 2.2](https://www.w3.org/TR/WCAG22/) | Initial web evaluation baseline. |
| [WCAG2ICT](https://www.w3.org/TR/wcag2ict-22/) | Informative application of WCAG concepts to non-web software. |
| [W3C supplemental guidance](https://www.w3.org/WAI/WCAG2/supplemental/) | Cognitive accessibility patterns beyond WCAG conformance. |

## Inspection tool provenance

Craft Anything and Reverse Engineer Anything workflows in the PRD are based on tool descriptions exposed in the connected authoring session on December 7, 2026. No target application was inspected to write this PRD. The future adapters must discover installed capabilities, validate the exact version and locality, and run contract tests rather than assuming these names form a stable public API.
