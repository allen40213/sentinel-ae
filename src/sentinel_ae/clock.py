"""Monotonic and wall clocks. Monotonic time governs freshness; wall time is audit only."""

from __future__ import annotations

import time
from datetime import datetime, timezone


class Clock:
    def monotonic_ns(self) -> int:
        return time.monotonic_ns()

    def wall(self) -> datetime:
        return datetime.now(timezone.utc)


class FakeClock(Clock):
    """Deterministic clock for tests and fixtures."""

    def __init__(self, start_ns: int = 1_000_000_000) -> None:
        self.now_ns = start_ns

    def monotonic_ns(self) -> int:
        return self.now_ns

    def advance_ms(self, ms: float) -> None:
        self.now_ns += int(ms * 1_000_000)


SYSTEM_CLOCK = Clock()
