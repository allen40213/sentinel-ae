"""Scripted demo on the synthetic native fixture (fake external service; no real desktop).

Shows: observe/describe -> fill fields -> exact approval challenge -> one submission ->
verified record -> emergency stop on a second task. Run:
    python scripts/demo_synthetic.py
"""

from __future__ import annotations

import tempfile
import time
from pathlib import Path

from sentinel_ae.app import Session
from sentinel_ae.planner import parse_request


def main() -> int:
    data = Path(tempfile.mkdtemp(prefix="sentinel-demo-"))
    log: list[str] = []
    sess = Session(data, "fixture-native", on_event=lambda k, p: log.append(f"{k}: {p.get('state') or p.get('decision') or ''} {p.get('reason', '')}".rstrip()))
    r, svc = sess.runner, sess.adapter.service
    print("== 1. Observe and describe")
    r.start(parse_request("describe"))
    print("\n".join("   " + x for x in r.summary))

    print("\n== 2. Fill fields, then request approval for the fake external submission")
    st = r.start(parse_request("Project=Apollo; Hours=8; Notes=Release prep; submit"))
    print(f"   state={st.value}; submissions so far={len(svc.submissions)}")
    for s in r.steps:
        print(f"   step {s.step_id}: {s.status}")
    ch = r.challenge
    print(f"   CHALLENGE action={ch.action_summary!r} target={ch.target_summary!r} record={ch.record_summary!r}")
    print(f"   values={ch.reviewed_values} digest={ch.digest[:16]}... expires_in=60s")

    print("\n== 3. Approve exactly that action -> executes once -> verify")
    st = r.decide(True)
    print(f"   state={st.value}; submissions={svc.submissions}; record={svc.records}")
    print("   " + next(x for x in r.summary if x.startswith("Record")))
    print(f"   audit chain intact: {sess.journal.verify_audit_chain()}; checkpoint: {sess.vault.load_checkpoint(r.task_id)['state']}")

    print("\n== 4. Immediate stop on a new task while it awaits confirmation")
    svc.records["TE-1001"] = "Draft"
    r.start(parse_request("Notes=Second pass; submit"))
    t0 = time.perf_counter()
    blocked_ns = r.stop("emergency stop")
    print(f"   stop: input blocked in {blocked_ns / 1e6:.3f} ms (wall {1000 * (time.perf_counter() - t0):.3f} ms); state={r.state.value}")
    print(f"   lease token after stop: {sess.broker.lease.token}; adapter cancelled: {sess.adapter.cancelled}")
    late = r.decide(True)
    print(f"   late approval after stop -> state={late.value}; total submissions={len(svc.submissions)}")
    sess.close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
