#!/usr/bin/env bash
# Run a command inside a private D-Bus session with the AT-SPI bus started.
# For headless CI/dev hosts that have an X server (DISPLAY) but no desktop session.
# Usage: scripts/linux-atspi-session.sh <command...>
set -euo pipefail
if [[ -z "${DBUS_SESSION_BUS_ADDRESS:-}" || "${SENTINEL_FORCE_PRIVATE_BUS:-0}" == "1" ]]; then
  exec dbus-run-session -- "$0" "$@"
fi
LAUNCHER=""
for c in /usr/libexec/at-spi-bus-launcher /usr/lib/at-spi2-core/at-spi-bus-launcher; do
  [[ -x "$c" ]] && LAUNCHER="$c" && break
done
if [[ -z "$LAUNCHER" ]]; then echo "at-spi-bus-launcher not found (install at-spi2-core)" >&2; exit 3; fi
"$LAUNCHER" --launch-immediately &
LPID=$!
trap 'kill $LPID 2>/dev/null || true' EXIT
for _ in $(seq 1 50); do
  if dbus-send --session --dest=org.a11y.Bus --print-reply /org/a11y/bus org.a11y.Bus.GetAddress >/dev/null 2>&1; then break; fi
  sleep 0.1
done
gsettings set org.gnome.desktop.interface toolkit-accessibility true 2>/dev/null || true
export QT_LINUX_ACCESSIBILITY_ALWAYS_ON=1 QT_ACCESSIBILITY=1 NO_AT_BRIDGE=0
"$@"
