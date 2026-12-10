# ADR 0006: Stop must be reachable while the user is in the target application

Status: accepted (implementation pending)

## Problem

The navigator's Emergency stop button is always enabled, and Ctrl+Shift+S / F12 trigger it. Those
shortcuts are Qt application shortcuts. They fire only while a Sentinel window has focus. While the
user is working in the target application, the only stop path is switching back to Sentinel first.
That does not meet the PRD requirement that stop work through a remappable shortcut and the configured
assistive input method.

Global shortcuts are platform-specific. macOS and Windows offer them (Carbon `RegisterEventHotKey` or
an `NSEvent` monitor; `RegisterHotKey`). On Wayland, a global shortcut needs the xdg-desktop-portal
GlobalShortcuts interface, which the user's desktop may not provide or may refuse.

## Decision

1. Add a `global_shortcut` capability reported by each helper (`supported`/`denied`/`unavailable` with
   a reason). It is added to `CapabilityName` together with the helper changes, so reports never fail
   validation partway through.
2. Each helper registers the stop shortcut where the platform allows and sends a `stop` event to the
   coordinator, which calls `StopController.stop()` directly with no model in the path.
3. Where `global_shortcut` is not supported, Sentinel says so in plain language and offers an
   always-reachable stop: a small always-on-top stop control the user can reach with their assistive
   input method. On Wayland, closing the portal session from the system indicator also stops input.
4. A platform cannot be certified while no stop path is reachable from the target application with the
   declared assistive input method.

## Status

Not implemented. The macOS and Windows helpers can only be built and tested on those systems, and the
Wayland portal path needs a GNOME or KDE Wayland session.
