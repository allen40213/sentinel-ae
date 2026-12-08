# Sentinel AE development preview: setup and run

This is a **development preview**, not a release. It runs the shared Python coordinator,
the model-free policy broker, the accessible Qt task navigator, synthetic native and web
fixtures with fake external effects, the Playwright Chromium adapter, and the Linux AT-SPI2
helper. The macOS and Windows helpers are source-complete but have not been built or run on
their target operating systems. See [STATUS.md](STATUS.md) for the per-OS matrix.

## 1. Install

Requires Python 3.11+ (3.11 and 3.12 tested on Linux). [uv](https://docs.astral.sh/uv/) is optional.

```bash
git clone https://github.com/allen40213/sentinel-ae && cd sentinel-ae
python3.11 -m venv .venv
# pick the lock for your platform (hash-pinned):
#   requirements/lock-linux-x86_64-py311.txt   requirements/lock-linux-aarch64-py311.txt
#   requirements/lock-macos-arm64-py311.txt    requirements/lock-macos-x86_64-py311.txt
#   requirements/lock-windows-x86_64-py311.txt
.venv/bin/pip install --require-hashes -r requirements/lock-linux-x86_64-py311.txt
.venv/bin/pip install --no-deps -e .
.venv/bin/python -m playwright install chromium     # browser surface and web fixture
```

Linux native support additionally needs system packages (Ubuntu/Debian names):

```bash
sudo apt-get install gir1.2-atspi-2.0 at-spi2-core libgirepository1.0-dev libcairo2-dev pkg-config tesseract-ocr tesseract-ocr-eng
.venv/bin/pip install --require-hashes -r requirements/lock-linux-x86_64-py311.txt   # includes PyGObject, python-xlib, jeepney
```

Native helpers (build on the target OS):

```bash
swift build -c release --package-path native/macos                                   # macOS 14+, Xcode 15+
cmake -S native/windows -B native/windows/build && cmake --build native/windows/build --config Release   # Windows 10/11, VS 2022, Windows SDK
```

## 2. Launch the preview

```bash
.venv/bin/sentinel-ae                                   # accessible Qt navigator on the synthetic native fixture
.venv/bin/sentinel-ae ui --surface fixture-web          # same UI against the local web fixture in Chromium
.venv/bin/sentinel-ae capabilities --surface native     # permission/capability states of this machine's native helper
```

In the navigator: type a request such as `Project=Apollo; Hours=8; submit` (or `describe`) and
press Enter. Sentinel observes the fixture, fills the fields, and then shows the exact
confirmation (action, target, record, reviewed values, consequence). Approve with the
**Approve exact action** button; decline sends nothing.

| Key | Action |
| --- | --- |
| `F12` or `Ctrl+Shift+S` | Emergency stop (first control in tab order; does not use a model) |
| `Ctrl+Shift+P` | Pause |
| `Tab` / `Shift+Tab` | Move between controls; every control has an accessible name and description |

Headless runs:

```bash
.venv/bin/sentinel-ae run --surface fixture-native --request "describe"
.venv/bin/sentinel-ae run --surface fixture-native --request "Project=Apollo; Hours=8; submit" --approve
.venv/bin/sentinel-ae run --surface fixture-web    --request "Project=Apollo; Hours=8; submit" --approve
.venv/bin/python scripts/demo_synthetic.py              # observe -> fill -> exact approval -> one submit -> verify -> stop
```

`--approve` is accepted only for fixture surfaces. On real surfaces the CLI asks interactively
(type `approve`) and declines when stdin is not a terminal.

Live Linux native fixture (Qt app observed through AT-SPI2 and the X11 backend):

```bash
scripts/linux-atspi-session.sh bash -c '
  .venv/bin/python -m sentinel_ae.fixtures_native.qt_timesheet --effects /tmp/effects.json & sleep 3
  .venv/bin/sentinel-ae run --surface native --target "Sentinel Native Fixture" --request "Project=Apollo; Hours=8; submit"'
```

## 3. Tests

```bash
QT_QPA_PLATFORM=offscreen .venv/bin/python -m pytest -q                       # unit, policy, workflow, UI, browser
SENTINEL_LIVE_ATSPI=1 scripts/linux-atspi-session.sh .venv/bin/python -m pytest -q -m atspi   # live AT-SPI2/X11 (Linux, display required)
```

## 4. Local inference, OCR, data

- Local inference is **unavailable** until you provide `models/manifest.json` (see
  `models/manifest.example.json` format in docs/PRD.md), the artifacts it names, a local API key file,
  and a llama.cpp server on a loopback address. Non-loopback URLs are refused; there is no hosted fallback.
  The deterministic planner works without a model.
- OCR uses the local Tesseract binary on Linux, Vision on macOS, and Windows.Media.Ocr on Windows.
  OCR text is evidence only and is never an action target by itself.
- Data lives in the platform user data directory (`SentinelAE`): action journal (SQLite WAL),
  Markdown/YAML vault (preferences, checkpoints), Chromium profile. Frames stay in a bounded RAM buffer.
  Use `--data-dir` to choose another location. Sensitive memory stays off unless disk encryption is verified.
