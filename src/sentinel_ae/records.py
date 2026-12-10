"""Record probe: observes record identity/state from on-screen text, independently of
any backend. Fixtures render 'Record <id> status: <state>'; recipes may supply others."""

from __future__ import annotations

import re

RECORD_PATTERN = re.compile(r"^Record\s+([A-Z]{2,5}-\d{1,8})\s+status:\s+([A-Za-z ]{1,32})$")


def probe_records(texts: list[str], pattern: re.Pattern[str] = RECORD_PATTERN) -> dict[str, str]:
    out: dict[str, str] = {}
    for t in texts:
        m = pattern.match((t or "").strip())
        if m:
            out[m.group(1)] = m.group(2).strip()
    return out
