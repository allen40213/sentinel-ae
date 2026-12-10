"""Linux native helper process (AT-SPI2 structure/actions; X11 capture/XTest input
backend; Wayland portal backend). Speaks the stdio JSON-lines helper protocol.

Run by the coordinator as a child process: `python -m sentinel_ae.helpers.linux_helper`.
Wayland and X11 are separate backends; X11 input/capture is never used on Wayland.
"""

from __future__ import annotations

import base64
import hashlib
import hmac
import io
import json
import os
import sys
import time
import traceback
from typing import Any

from ..adapters.base import normalize_role
from ..broker import ticket_mac_input
from .protocol import MAX_TICKET_LIFETIME_NS, PROTOCOL_VERSION

INTERACTIVE_ACTIONS = ("click", "press", "activate", "toggle", "jump")


def session_type() -> str:
    st = os.environ.get("XDG_SESSION_TYPE", "").lower()
    if st in ("wayland", "x11"):
        return st
    if os.environ.get("WAYLAND_DISPLAY"):
        return "wayland"
    if os.environ.get("DISPLAY"):
        return "x11"
    return "none"


# --------------------------------------------------------------------- AT-SPI
def _session_bus_available() -> bool:
    if os.environ.get("DBUS_SESSION_BUS_ADDRESS"):
        return True
    rt = os.environ.get("XDG_RUNTIME_DIR")
    return bool(rt) and os.path.exists(os.path.join(rt, "bus"))


class Atspi2:
    def __init__(self) -> None:
        self.error = ""
        self.mod = None
        if not _session_bus_available():
            # libatspi aborts the process (g_error) when no session bus exists; report instead.
            self.error = "AT-SPI unavailable: no D-Bus session bus (DBUS_SESSION_BUS_ADDRESS unset)"
            return
        try:
            import gi

            gi.require_version("Atspi", "2.0")
            from gi.repository import Atspi

            Atspi.init()
            self.mod = Atspi
            self.desktop = Atspi.get_desktop(0)
            self.desktop.get_child_count()
        except Exception as e:
            self.error = f"AT-SPI unavailable: {e}"
            self.mod = None

    @property
    def ok(self) -> bool:
        return self.mod is not None

    def apps(self) -> list[Any]:
        out = []
        for i in range(self.desktop.get_child_count()):
            try:
                a = self.desktop.get_child_at_index(i)
                if a is not None:
                    out.append(a)
            except Exception:
                continue
        return out

    def _refresh(self) -> None:
        # The helper has no running GLib main loop, so registry children-changed signals
        # would otherwise never update libatspi's cached desktop child list.
        try:
            from gi.repository import GLib

            ctx = GLib.MainContext.default()
            for _ in range(200):
                if not ctx.iteration(False):
                    break
        except Exception:
            pass

    def find_app(self, target: dict) -> Any | None:
        self._refresh()
        found = self._match(target)
        if found is None:
            try:
                self.desktop.clear_cache()
            except Exception:
                pass
            found = self._match(target)
        return found

    def _match(self, target: dict) -> Any | None:
        for a in self.apps():
            try:
                if target.get("pid"):  # pid is authoritative: never fall back to a same-named app
                    if a.get_process_id() == int(target["pid"]):
                        return a
                elif target.get("app_name") and a.get_name() == target["app_name"]:
                    return a
            except Exception:
                continue
        return None


class Backend:
    """Shared AT-SPI part; subclasses supply capture/input for X11 or Wayland."""

    session = "none"

    def __init__(self) -> None:
        self.atspi = Atspi2()
        self.nodes: dict[str, Any] = {}
        self.scene_revision = 0

    # ---- capabilities
    def caps(self) -> list[dict]:
        a = self.atspi.ok
        reason_a = "AT-SPI2 accessibility bus reachable" if a else self.atspi.error
        return [
            {"name": "structural_read", "status": "supported" if a else "unavailable", "reason": reason_a},
            {"name": "semantic_action", "status": "supported" if a else "unavailable",
             "reason": "AT-SPI Action/EditableText/Component" if a else self.atspi.error},
            {"name": "focus_observation", "status": "supported" if a else "unavailable",
             "reason": "polled STATE_FOCUSED (no event subscription yet)" if a else self.atspi.error},
            {"name": "user_input_observation", "status": "unavailable",
             "reason": "passive global input monitoring is not used; explicit control session + stop instead"},
            {"name": "overlay", "status": "unavailable", "reason": "no overlay; the accessible task panel is the indicator"},
            {"name": "offline_speech", "status": "unavailable", "reason": "provided by the Sentinel shell, not the helper"},
        ]

    # ---- observe
    def observe(self, target: dict, budget: dict) -> dict:
        if not self.atspi.ok:
            raise PermissionError(self.atspi.error)
        A = self.atspi.mod
        t0 = time.monotonic()
        app = self.atspi.find_app(target)
        if app is None:
            raise LookupError(f"target application {target} not found on the accessibility bus")
        max_nodes = int(budget.get("max_nodes", 1500))
        max_depth = int(budget.get("max_depth", 40))
        max_s = float(budget.get("max_ms", 2000)) / 1000
        self.scene_revision += 1
        epoch = self.scene_revision
        self.nodes = {}
        out: list[dict] = []
        truncated = False
        focused = None
        window_name = ""
        stack: list[tuple[Any, int, str | None, str]] = [(app, 0, None, "")]
        while stack:
            if len(out) >= max_nodes or time.monotonic() - t0 > max_s:
                truncated = True
                break
            acc, depth, parent, container = stack.pop()
            try:
                raw_role = acc.get_role_name()
                name = acc.get_name() or ""
                ss = acc.get_state_set()
            except Exception:
                continue
            role = normalize_role(raw_role)
            nid = f"n{epoch}-{len(out)}"
            states = []
            if ss.contains(A.StateType.FOCUSED):
                states.append("focused")
                focused = nid
            if not ss.contains(A.StateType.ENABLED) or not ss.contains(A.StateType.SENSITIVE):
                states.append("disabled")
            if not ss.contains(A.StateType.SHOWING):
                states.append("hidden")
            protected = role == "password" or ss.contains(A.StateType.SELECTABLE_TEXT) and raw_role == "password text"
            value = None
            actions: list[str] = []
            try:
                ai = acc.get_action_iface()
                if ai is not None:
                    for i in range(ai.get_n_actions()):
                        actions.append((ai.get_action_name(i) or "").lower())
            except Exception:
                pass
            try:
                if acc.get_editable_text_iface() is not None and not protected:
                    actions.append("set_value")
            except Exception:
                pass
            if role in ("textbox", "label", "status", "spinbutton", "combobox") and not protected:
                try:
                    if "Text" in acc.get_interfaces():
                        # Call through Atspi.Text: on newer libatspi the iface object is an Accessible
                        # whose get_text() is the deprecated zero-argument method.
                        value = A.Text.get_text(acc, 0, min(A.Text.get_character_count(acc), 4000))
                except Exception:
                    value = None
            if role == "label" and not name and value:
                name = value
            bounds = None
            try:
                ci = acc.get_component_iface()
                if ci is not None:
                    e = ci.get_extents(A.CoordType.SCREEN)
                    if e.width > 0 and e.height > 0:
                        bounds = {"x": e.x, "y": e.y, "w": e.width, "h": e.height, "space": "global_desktop"}
            except Exception:
                pass
            if role == "window" and not window_name:
                window_name = name
            out.append({
                "node_id": nid, "role": role, "name": name[:4000], "value": value, "source": "atspi",
                "bounds": bounds, "parent": parent, "container_name": container[:256], "states": states,
                "actions": sorted(set(actions))[:16], "sensitivity": "protected" if protected else "normal",
                "source_ref": f"atspi:{epoch}:{len(out)}:{raw_role}"[:256], "reading_index": len(out),
            })
            self.nodes[nid] = acc
            if depth >= max_depth:
                truncated = True
                continue
            next_container = name if role in ("group", "form", "panel", "window", "dialog") and name else container
            try:
                n = acc.get_child_count()
            except Exception:
                n = 0
            for i in reversed(range(min(n, 500))):
                try:
                    c = acc.get_child_at_index(i)
                except Exception:
                    c = None
                if c is not None:
                    stack.append((c, depth + 1, nid, next_container))
        try:
            pid = app.get_process_id()
        except Exception:
            pid = None
        try:
            app_name = app.get_name() or ""
        except Exception:
            app_name = ""
        age_ms = (time.monotonic() - t0) * 1000
        return {
            "os_family": "linux", "session": self.session, "backend": f"atspi+{self.session}",
            "pid": pid, "app_identity": app_name or f"pid:{pid}", "window_id": window_name[:128],
            "scene_revision": epoch, "transform_revision": 1, "transform_known": self.transform_known(),
            "permission": {"structural": "supported", "capture": self.capture_status()[0], "input": "supported"},
            "sources": ["atspi"], "nodes": out, "focused_node": focused, "truncated": truncated,
            "coverage_notes": self.coverage_notes(), "age_ms": age_ms,
        }

    def transform_known(self) -> bool:
        return False

    def coverage_notes(self) -> list[str]:
        return []

    def capture_status(self) -> tuple[str, str]:
        return "unavailable", "no capture backend"

    # ---- actions
    def semantic(self, kind: str, params: dict, acc: Any) -> str:
        if kind == "set_value":
            et = acc.get_editable_text_iface()
            if et is None:
                raise PermissionError("target has no EditableText interface")
            if not et.set_text_contents(params["value"]):
                raise RuntimeError("set_text_contents returned false")
            return "EditableText.set_text_contents"
        if kind == "focus":
            ci = acc.get_component_iface()
            if ci is None or not ci.grab_focus():
                raise RuntimeError("grab_focus failed")
            return "Component.grab_focus"
        if kind == "invoke":
            ai = acc.get_action_iface()
            if ai is None:
                raise PermissionError("target has no Action interface")
            names = [(ai.get_action_name(i) or "").lower() for i in range(ai.get_n_actions())]
            for want in INTERACTIVE_ACTIONS:
                if want in names:
                    if not ai.do_action(names.index(want)):
                        raise RuntimeError(f"do_action({want}) returned false")
                    return f"Action.{want}"
            raise PermissionError(f"no invoke-like action among {names}")
        raise PermissionError(f"{kind} is not a semantic action")

    def input_action(self, kind: str, params: dict, node: dict | None) -> str:
        raise PermissionError(f"{kind} needs a granted input backend for {self.session}")

    def release_all_input(self) -> None:
        return None

    def capture(self, target: dict) -> dict:
        raise PermissionError(self.capture_status()[1])


class X11Backend(Backend):
    session = "x11"

    def __init__(self) -> None:
        super().__init__()
        self.xdisplay = None
        self.xtest = False
        self.xerr = ""
        try:
            from Xlib import display as xd

            self.xdisplay = xd.Display()
            self.xtest = bool(self.xdisplay.has_extension("XTEST"))
            if not self.xtest:
                self.xerr = "X server lacks the XTEST extension"
        except Exception as e:
            self.xerr = f"cannot open X display: {e}"

    def transform_known(self) -> bool:
        # X11 AT-SPI screen extents and root-window capture share the root coordinate space (scale 1).
        return self.xdisplay is not None

    def capture_status(self) -> tuple[str, str]:
        try:
            from PIL import features

            if self.xdisplay is not None and features.check_feature("xcb"):
                return "supported", "X11 root-window capture via Pillow/XCB within the session"
            return "unavailable", self.xerr or "Pillow built without XCB"
        except Exception as e:
            return "unavailable", str(e)

    def caps(self) -> list[dict]:
        cs = self.capture_status()
        inp = "supported" if self.xtest else "unavailable"
        return super().caps() + [
            {"name": "screen_capture", "status": cs[0], "reason": cs[1]},
            {"name": "pointer_input", "status": inp, "reason": "XTest within the authorized X11 session" if self.xtest else self.xerr},
            {"name": "keyboard_input", "status": inp, "reason": "XTest within the authorized X11 session" if self.xtest else self.xerr},
        ]

    def capture(self, target: dict) -> dict:
        from PIL import ImageGrab

        bbox = target.get("bbox")
        t0 = time.monotonic()
        img = ImageGrab.grab(bbox=tuple(bbox) if bbox else None, xdisplay=None)
        buf = io.BytesIO()
        img.save(buf, format="PNG")
        return {"png_b64": base64.b64encode(buf.getvalue()).decode(), "width": img.width, "height": img.height,
                "scale": 1.0, "origin": list(bbox[:2]) if bbox else [0, 0], "age_ms": (time.monotonic() - t0) * 1000}

    def _keycode(self, keysym_name: str) -> int:
        from Xlib import XK

        assert self.xdisplay is not None
        return self.xdisplay.keysym_to_keycode(XK.string_to_keysym(keysym_name))

    def input_action(self, kind: str, params: dict, node: dict | None) -> str:
        if not self.xtest or self.xdisplay is None:
            raise PermissionError(self.xerr or "XTest unavailable")
        from Xlib import X
        from Xlib.ext import xtest

        d = self.xdisplay
        if kind == "key":
            key = params["key"]
            mods, base = [], key
            if key.startswith("Shift+"):
                mods, base = ["Shift_L"], key.split("+", 1)[1]
            sym = {"Enter": "Return", "Space": "space", "PageUp": "Prior", "PageDown": "Next"}.get(base, base)
            for m in mods:
                xtest.fake_input(d, X.KeyPress, self._keycode(m))
            kc = self._keycode(sym)
            xtest.fake_input(d, X.KeyPress, kc)
            xtest.fake_input(d, X.KeyRelease, kc)
            for m in reversed(mods):
                xtest.fake_input(d, X.KeyRelease, self._keycode(m))
            d.sync()
            return f"XTest key {key}"
        if kind == "coordinate_click":
            if node is None or not node.get("bounds"):
                raise PermissionError("no grounded bounds")
            b = node["bounds"]
            x, y = int(b["x"] + b["w"] / 2), int(b["y"] + b["h"] / 2)
            xtest.fake_input(d, X.MotionNotify, x=x, y=y)
            xtest.fake_input(d, X.ButtonPress, 1)
            xtest.fake_input(d, X.ButtonRelease, 1)
            d.sync()
            return f"XTest click at {x},{y}"
        raise PermissionError(f"unsupported input {kind}")

    def release_all_input(self) -> None:
        if not self.xtest or self.xdisplay is None:
            return
        from Xlib import X
        from Xlib.ext import xtest

        for sym in ("Shift_L", "Shift_R", "Control_L", "Control_R", "Alt_L", "Alt_R", "Super_L", "Super_R"):
            kc = self._keycode(sym)
            if kc:
                xtest.fake_input(self.xdisplay, X.KeyRelease, kc)
        for btn in (1, 2, 3):
            xtest.fake_input(self.xdisplay, X.ButtonRelease, btn)
        self.xdisplay.sync()


class WaylandBackend(Backend):
    """Portal-mediated capture/input. Sessions require interactive user consent and
    are not started implicitly. AT-SPI geometry is not mapped to portal streams
    without evidence, so coordinate input stays blocked (transform_known=False)."""

    session = "wayland"

    def __init__(self) -> None:
        super().__init__()
        self.portal = probe_portals()

    def coverage_notes(self) -> list[str]:
        return ["Wayland: AT-SPI bounds are not mapped to a portal stream; coordinate actions are blocked."]

    def capture_status(self) -> tuple[str, str]:
        v = self.portal.get("ScreenCast")
        if v:
            return "denied", f"ScreenCast portal v{v} present; a user-consented session has not been started"
        return "unavailable", self.portal.get("error", "ScreenCast portal not found")

    def caps(self) -> list[dict]:
        cs = self.capture_status()
        rd = self.portal.get("RemoteDesktop")
        inp_reason = (f"RemoteDesktop portal v{rd} present; input requires a user-granted session (not started)"
                      if rd else self.portal.get("error", "RemoteDesktop portal not found"))
        return super().caps() + [
            {"name": "screen_capture", "status": cs[0], "reason": cs[1]},
            {"name": "pointer_input", "status": "denied" if rd else "unavailable", "reason": inp_reason},
            {"name": "keyboard_input", "status": "denied" if rd else "unavailable", "reason": inp_reason},
        ]


def probe_portals() -> dict:
    """Read portal interface versions over the session bus (no session is created)."""
    try:
        from jeepney import DBusAddress, Properties
        from jeepney.io.blocking import open_dbus_connection

        conn = open_dbus_connection(bus="SESSION")
        out: dict[str, Any] = {}
        for iface in ("ScreenCast", "RemoteDesktop"):
            addr = DBusAddress("/org/freedesktop/portal/desktop", bus_name="org.freedesktop.portal.Desktop",
                               interface=f"org.freedesktop.portal.{iface}")
            try:
                reply = conn.send_and_get_reply(Properties(addr).get("version"), timeout=2)
                out[iface] = int(reply.body[0][1])
            except Exception as e:
                out.setdefault("error", f"{iface} portal: {type(e).__name__}")
        conn.close()
        return out
    except Exception as e:
        return {"error": f"session bus unavailable: {type(e).__name__}"}


# --------------------------------------------------------------------- server
class Helper:
    def __init__(self) -> None:
        st = session_type()
        self.backend: Backend = WaylandBackend() if st == "wayland" else X11Backend() if st == "x11" else Backend()
        self.key: bytes | None = None
        self.lease: tuple[str, int] | None = None
        self.used: set[str] = set()

    def report(self) -> dict:
        caps = {c["name"]: c for c in self.backend.caps()}
        for n in ("screen_capture", "pointer_input", "keyboard_input"):
            caps.setdefault(n, {"name": n, "status": "unavailable", "reason": "no display session"})
        return {"backend": f"linux-{self.backend.session}", "os_family": "linux", "session": self.backend.session,
                "is_fixture": False, "capabilities": [dict(c, validated_on_target=False) for c in caps.values()]}

    def verify_ticket(self, t: dict) -> None:
        if self.key is None:
            raise PermissionError("no session key")
        expected = hmac.new(self.key, ticket_mac_input(t).encode(), hashlib.sha256).hexdigest()
        if not hmac.compare_digest(expected, str(t.get("mac", ""))):
            raise PermissionError("ticket MAC invalid")
        if self.lease is None or (t["lease_token"], int(t["lease_epoch"])) != self.lease:
            raise PermissionError("lease revoked or not current in helper")
        if int(t["expires_ns"]) - int(t["issued_ns"]) > MAX_TICKET_LIFETIME_NS:
            raise PermissionError("ticket lifetime exceeds helper bound")
        if t["ticket_id"] in self.used:
            raise PermissionError("ticket already used")
        self.used.add(t["ticket_id"])

    def handle(self, msg: dict) -> dict:
        op = msg.get("op")
        if op == "hello":
            if int(msg.get("protocol", 0)) != PROTOCOL_VERSION:
                raise ValueError("protocol mismatch")
            self.key = bytes.fromhex(msg["key"])
            return {"helper": f"linux-{self.backend.session}", "version": PROTOCOL_VERSION, "os": "linux", "session": self.backend.session}
        if self.key is None:
            raise PermissionError("hello required")
        if op == "capabilities":
            return {"report": self.report()}
        if op == "observe":
            return {"observation": self.backend.observe(msg.get("target", {}), msg.get("budget", {}))}
        if op == "lease":
            self.lease = (str(msg["token"]), int(msg["epoch"]))
            return {}
        if op == "revoke":
            self.lease = None
            return {}
        if op == "release_all_input":
            self.backend.release_all_input()
            return {}
        if op == "capture":
            return self.backend.capture(msg.get("target", {}))
        if op == "dispatch":
            self.verify_ticket(msg["ticket"])
            if int(msg.get("scene_revision", -1)) != self.backend.scene_revision:
                raise PermissionError("node belongs to an older observation epoch")
            kind, params = msg["step"]["kind"], msg["step"].get("params", {})
            acc = self.backend.nodes.get(msg["node_id"])
            if acc is None:
                raise PermissionError("unknown node for this epoch")
            if kind in ("set_value", "focus", "invoke"):
                detail = self.backend.semantic(kind, params, acc)
            elif kind in ("key", "coordinate_click"):
                node = None
                if kind == "coordinate_click":
                    ci = acc.get_component_iface()
                    e = ci.get_extents(self.backend.atspi.mod.CoordType.SCREEN) if ci else None
                    node = {"bounds": {"x": e.x, "y": e.y, "w": e.width, "h": e.height}} if e else None
                else:
                    self.backend.semantic("focus", {}, acc)
                detail = self.backend.input_action(kind, params, node)
            else:
                raise PermissionError(f"op kind {kind} not allowlisted")
            return {"receipt": {"result": "dispatched", "effect": "known_ok", "detail": detail}}
        if op == "shutdown":
            return {"bye": True}
        raise ValueError(f"unknown op {op!r}")


def main() -> int:
    h = Helper()
    for line in sys.stdin:
        try:
            msg = json.loads(line)
        except json.JSONDecodeError:
            continue
        rid = msg.get("id")
        try:
            body = h.handle(msg)
            resp = {"id": rid, "ok": True, **body}
        except Exception as e:
            resp = {"id": rid, "ok": False, "error": f"{type(e).__name__}: {e}"[:500]}
            if os.environ.get("SENTINEL_HELPER_DEBUG"):
                traceback.print_exc(file=sys.stderr)
        sys.stdout.write(json.dumps(resp) + "\n")
        sys.stdout.flush()
        if msg.get("op") == "shutdown":
            break
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
