"""One serialized writer, single-use dispatch tickets, input attribution, and
the model-free stop path.

The lease serializes Sentinel's writers; it does not physically exclude the
human. Native helpers enforce the same lease independently.
"""

from __future__ import annotations

import secrets
import threading
from dataclasses import dataclass, field
from enum import Enum
from typing import Callable

from .clock import Clock

TICKET_TTL_S = 2.0


class LeaseError(Exception):
    pass


class InputSource(str, Enum):
    """ADR 0002. Unattributable events must be reported as TARGET."""

    SENTINEL_UI = "sentinel_ui"
    TARGET = "target"
    OTHER = "other"


@dataclass
class Ticket:
    ticket_id: str
    task_id: str
    step_id: str
    expires_at: float
    used: bool = False


@dataclass
class _Holder:
    task_id: str
    tickets: dict[str, Ticket] = field(default_factory=dict)


class ExecutionLease:
    def __init__(self, clock: Clock, ticket_ttl_s: float = TICKET_TTL_S) -> None:
        self._clock = clock
        self._ttl = ticket_ttl_s
        self._lock = threading.Lock()
        self._holder: _Holder | None = None
        self._paused_reason: str | None = None
        self._stopped = threading.Event()
        self._release_inputs: list[Callable[[], None]] = []

    # --- lease ---------------------------------------------------------
    def acquire(self, task_id: str) -> None:
        with self._lock:
            if self._stopped.is_set():
                raise LeaseError("stopped; clear the stop before starting again")
            if self._holder and self._holder.task_id != task_id:
                raise LeaseError("another task holds the input lease")
            if self._holder is None:
                self._holder = _Holder(task_id)
            self._paused_reason = None

    def release(self, task_id: str) -> None:
        with self._lock:
            if self._holder and self._holder.task_id == task_id:
                self._holder = None

    @property
    def holder(self) -> str | None:
        return self._holder.task_id if self._holder else None

    @property
    def paused_reason(self) -> str | None:
        return self._paused_reason

    # --- tickets -------------------------------------------------------
    def issue_ticket(self, task_id: str, step_id: str) -> Ticket:
        with self._lock:
            self._check_can_write(task_id)
            t = Ticket(
                ticket_id=secrets.token_hex(8),
                task_id=task_id,
                step_id=step_id,
                expires_at=self._clock.monotonic() + self._ttl,
            )
            assert self._holder is not None
            self._holder.tickets[t.ticket_id] = t
            return t

    def redeem(self, ticket_id: str, task_id: str) -> Ticket:
        """Native helpers call this immediately before sending input."""
        with self._lock:
            self._check_can_write(task_id)
            assert self._holder is not None
            t = self._holder.tickets.pop(ticket_id, None)
            if t is None or t.used:
                raise LeaseError("ticket unknown or already used")
            if self._clock.monotonic() >= t.expires_at:
                raise LeaseError("ticket expired")
            t.used = True
            return t

    def _check_can_write(self, task_id: str) -> None:
        if self._stopped.is_set():
            raise LeaseError("stopped")
        if self._paused_reason:
            raise LeaseError(f"paused: {self._paused_reason}")
        if not self._holder or self._holder.task_id != task_id:
            raise LeaseError("task does not hold the input lease")

    # --- input attribution (ADR 0002) ---------------------------------
    def on_user_input(self, source: InputSource) -> bool:
        """Report a user input or focus event. Returns True if it paused."""
        if source == InputSource.SENTINEL_UI:
            return False
        with self._lock:
            if self._holder is None:
                return False
            self._paused_reason = f"user input on {source.value} surface"
            self._holder.tickets.clear()
            return True

    def pause(self, reason: str) -> None:
        with self._lock:
            self._paused_reason = reason
            if self._holder:
                self._holder.tickets.clear()

    # --- stop ----------------------------------------------------------
    def on_stop_release_inputs(self, fn: Callable[[], None]) -> None:
        """Register a backend hook that releases held keys and buttons."""
        self._release_inputs.append(fn)

    def stop(self) -> list[str]:
        """Emergency stop. No model, no network, no waiting on inference.

        Blocks new input first, then cancels outstanding tickets, then asks
        every backend to release held modifiers and buttons. Returns any
        release failures so they can be reported; it never raises.
        """
        self._stopped.set()  # checked by every write path; set before taking the lock
        with self._lock:
            if self._holder:
                self._holder.tickets.clear()
            self._paused_reason = "stopped by user"
        failures: list[str] = []
        for fn in self._release_inputs:
            try:
                fn()
            except Exception as exc:  # noqa: BLE001 - stop must not raise
                failures.append(f"{getattr(fn, '__name__', 'release')}: {exc}")
        return failures

    @property
    def stopped(self) -> bool:
        return self._stopped.is_set()

    def clear_stop(self) -> None:
        """Explicit user action. Resuming still requires fresh observation."""
        self._stopped.clear()
