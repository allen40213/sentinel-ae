"""Bounded in-RAM frame buffer (default 5 s / 64 MiB, oldest dropped first).
Frames are never written to disk unless the user exports evidence explicitly."""

from __future__ import annotations

import threading
from collections import deque
from dataclasses import dataclass

from .clock import SYSTEM_CLOCK, Clock


@dataclass(frozen=True)
class Frame:
    monotonic_ns: int
    width: int
    height: int
    data: bytes  # encoded PNG or raw RGBA
    source: str  # e.g. x11, screencapturekit, wgc, portal:<stream>
    transform_revision: int = 0


class FrameBuffer:
    def __init__(self, max_seconds: float = 5.0, max_bytes: int = 64 * 1024 * 1024, clock: Clock = SYSTEM_CLOCK) -> None:
        self.max_ns = int(max_seconds * 1e9)
        self.max_bytes = max_bytes
        self.clock = clock
        self._frames: deque[Frame] = deque()
        self._bytes = 0
        self._lock = threading.Lock()

    def push(self, f: Frame) -> None:
        if len(f.data) > self.max_bytes:
            raise ValueError("frame larger than buffer budget")
        with self._lock:
            self._frames.append(f)
            self._bytes += len(f.data)
            self._trim()

    def _trim(self) -> None:
        now = self.clock.monotonic_ns()
        while self._frames and (self._bytes > self.max_bytes or now - self._frames[0].monotonic_ns > self.max_ns):
            old = self._frames.popleft()
            self._bytes -= len(old.data)

    def latest(self) -> Frame | None:
        with self._lock:
            self._trim()
            return self._frames[-1] if self._frames else None

    def clear(self) -> None:
        with self._lock:
            self._frames.clear()
            self._bytes = 0

    @property
    def size_bytes(self) -> int:
        return self._bytes

    def __len__(self) -> int:
        return len(self._frames)
