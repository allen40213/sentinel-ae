"""Common adapter contract: capabilities, observe, resolve (broker), dispatch, cancel, health."""

from __future__ import annotations

import platform
from abc import ABC, abstractmethod

from ..contracts import (
    ActionReceipt,
    ActionStep,
    Capability,
    CapabilityName,
    CapabilityReport,
    CapabilityStatus,
    DispatchTicket,
    Observation,
    SceneNode,
    Surface,
)

ROLE_ALIASES = {
    # AT-SPI
    "push button": "button", "text": "textbox", "entry": "textbox", "password text": "password",
    "check box": "checkbox", "radio button": "radio", "combo box": "combobox", "spin button": "spinbutton",
    "label": "label", "frame": "window", "filler": "group", "panel": "group", "table cell": "cell",
    "status bar": "status", "page tab": "tab", "page tab list": "tablist", "menu item": "menuitem",
    # UIA
    "edit": "textbox", "uia.button": "button", "document": "document", "pane": "group",
    # AX (macOS)
    "axbutton": "button", "axtextfield": "textbox", "axsecuretextfield": "password", "axstatictext": "label",
    "axwindow": "window", "axgroup": "group", "axcheckbox": "checkbox", "axtextarea": "textbox",
    "axcombobox": "combobox", "axtable": "table", "axrow": "row", "axcell": "cell",
    # Chromium AX
    "statictext": "label", "generic": "group", "rootwebarea": "document", "labeltext": "label",
}


def normalize_role(raw: str) -> str:
    r = (raw or "").strip().lower()
    return ROLE_ALIASES.get(r, r)


def current_os_family() -> str:
    s = platform.system()
    return {"Darwin": "macos", "Windows": "windows", "Linux": "linux"}.get(s, "unknown")


def cap(name: CapabilityName, status: CapabilityStatus, reason: str, validated: bool = False) -> Capability:
    return Capability(name=name, status=status, reason=reason, validated_on_target=validated)


def all_unavailable(reason: str) -> list[Capability]:
    return [cap(n, CapabilityStatus.UNAVAILABLE, reason) for n in CapabilityName]


class SurfaceAdapter(ABC):
    name: str = "adapter"
    surface: Surface = Surface.NATIVE
    is_fixture: bool = False

    @abstractmethod
    def capabilities(self) -> CapabilityReport: ...

    @abstractmethod
    def observe(self, task_id: str) -> Observation: ...

    @abstractmethod
    def dispatch(self, ticket: DispatchTicket, step: ActionStep, node: SceneNode) -> ActionReceipt:
        """Must verify the ticket independently (TicketVerifier/helper) before any effect."""

    def cancel(self) -> None:  # stop queued work
        return None

    def release_all_input(self) -> None:  # release held modifiers/buttons
        return None

    def health(self) -> dict:
        rep = self.capabilities()
        return {"backend": rep.backend, "fixture": rep.is_fixture, "capabilities": {c.name.value: c.status.value for c in rep.capabilities}}

    def close(self) -> None:
        return None
