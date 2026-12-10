"""Durable action journal. Write intent before dispatch, outcome after.

After a crash, any entry with intent but no known outcome is UNKNOWN and must
be reconciled against live state. The journal never replays a write.
"""

from __future__ import annotations

import sqlite3
from dataclasses import dataclass
from pathlib import Path

from .contracts import EffectStatus

_SCHEMA = """
CREATE TABLE IF NOT EXISTS actions (
    ticket_id TEXT PRIMARY KEY,
    task_id TEXT NOT NULL,
    step_id TEXT NOT NULL,
    digest TEXT NOT NULL,
    idempotent INTEGER NOT NULL,
    effect TEXT NOT NULL,
    wall_intent REAL NOT NULL,
    wall_outcome REAL,
    detail TEXT NOT NULL DEFAULT ''
);
CREATE INDEX IF NOT EXISTS actions_task ON actions(task_id, step_id);
"""


@dataclass(frozen=True)
class JournalEntry:
    ticket_id: str
    task_id: str
    step_id: str
    digest: str
    idempotent: bool
    effect: EffectStatus
    detail: str


class ActionJournal:
    def __init__(self, path: str | Path = ":memory:") -> None:
        self._db = sqlite3.connect(str(path), isolation_level=None, check_same_thread=False)
        self._db.execute("PRAGMA journal_mode=WAL")
        self._db.execute("PRAGMA synchronous=FULL")
        self._db.executescript(_SCHEMA)

    def record_intent(
        self, ticket_id: str, task_id: str, step_id: str, digest: str, idempotent: bool, wall: float
    ) -> None:
        # Intent is durable before any input leaves the process. Until the
        # outcome is written, the effect is UNKNOWN.
        self._db.execute(
            "INSERT INTO actions (ticket_id, task_id, step_id, digest, idempotent, effect, wall_intent)"
            " VALUES (?, ?, ?, ?, ?, ?, ?)",
            (ticket_id, task_id, step_id, digest, int(idempotent), EffectStatus.UNKNOWN.value, wall),
        )

    def record_outcome(self, ticket_id: str, effect: EffectStatus, wall: float, detail: str = "") -> None:
        cur = self._db.execute(
            "UPDATE actions SET effect = ?, wall_outcome = ?, detail = ? WHERE ticket_id = ?",
            (effect.value, wall, detail[:4096], ticket_id),
        )
        if cur.rowcount != 1:
            raise KeyError(ticket_id)

    def unresolved(self) -> list[JournalEntry]:
        """Entries whose outcome is unknown. Reconcile these; never replay them."""
        return [self._row(r) for r in self._db.execute(
            "SELECT ticket_id, task_id, step_id, digest, idempotent, effect, detail FROM actions"
            " WHERE effect = ? ORDER BY wall_intent",
            (EffectStatus.UNKNOWN.value,),
        )]

    def prior_dispatch(self, task_id: str, step_id: str, digest: str) -> JournalEntry | None:
        """Most recent dispatch of the same approved step, if any."""
        r = self._db.execute(
            "SELECT ticket_id, task_id, step_id, digest, idempotent, effect, detail FROM actions"
            " WHERE task_id = ? AND step_id = ? AND digest = ? ORDER BY wall_intent DESC LIMIT 1",
            (task_id, step_id, digest),
        ).fetchone()
        return self._row(r) if r else None

    def close(self) -> None:
        self._db.close()

    @staticmethod
    def _row(r: tuple) -> JournalEntry:
        return JournalEntry(r[0], r[1], r[2], r[3], bool(r[4]), EffectStatus(r[5]), r[6])
