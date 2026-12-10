"""Command-line entry point: `sentinel-ae` (Qt shell) or `sentinel-ae run ...` (headless)."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from . import PREVIEW_LABEL, __version__
from .app import SURFACES, Session, default_data_dir
from .planner import parse_request
from .state_machine import TaskState


def _caps(sess: Session) -> None:
    rep = sess.capabilities()
    print(f"backend={rep.backend} os={rep.os_family} session={rep.session} fixture={rep.is_fixture}")
    for c in rep.capabilities:
        print(f"  {c.name.value:24} {c.status.value:12} {c.reason}")
    for n, s, r in sess.extra_status():
        print(f"  {n:24} {s:12} {r}")


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="sentinel-ae", description=f"Sentinel AE {__version__} - {PREVIEW_LABEL}")
    ap.add_argument("--data-dir", type=Path, default=None)
    sub = ap.add_subparsers(dest="cmd")
    ui = sub.add_parser("ui", help="accessible Qt task navigator (default)")
    ui.add_argument("--surface", choices=SURFACES, default="fixture-native")
    ui.add_argument("--target", default="")
    cp = sub.add_parser("capabilities", help="print capability/permission states")
    cp.add_argument("--surface", choices=SURFACES, default="native")
    cp.add_argument("--target", default="")
    run = sub.add_parser("run", help="run a task headless (fixtures/browser/native)")
    run.add_argument("--surface", choices=SURFACES, default="fixture-native")
    run.add_argument("--target", default="")
    run.add_argument("--request", required=True)
    run.add_argument("--approve", action="store_true", help="fixtures only: approve the exact challenge shown (otherwise an interactive prompt, or decline)")
    run.add_argument("--headed", action="store_true")
    run.add_argument("--json", action="store_true")
    args = ap.parse_args(argv)
    data_dir = args.data_dir or default_data_dir()

    if args.cmd in (None, "ui"):
        from .ui.main_window import run_ui

        return run_ui(data_dir, getattr(args, "surface", "fixture-native"), getattr(args, "target", ""))

    if args.cmd == "capabilities":
        target = args.target or ("sentinel-probe" if args.surface == "native" else "")
        sess = Session(data_dir, args.surface, target)
        try:
            _caps(sess)
        finally:
            sess.close()
        return 0

    sess = Session(data_dir, args.surface, args.target, headless=not args.headed)
    try:
        st = sess.runner.start(parse_request(args.request))
        print(f"[{st.value}] {sess.runner.message}")
        for line in sess.runner.summary:
            print("  " + line)
        if st == TaskState.AWAITING_CONFIRMATION and sess.runner.challenge:
            ch = sess.runner.challenge
            print("CONFIRMATION REQUIRED")
            print(f"  action: {ch.action_summary}\n  target: {ch.target_summary}\n  record: {ch.record_summary}")
            print(f"  values: {json.dumps(ch.reviewed_values)}\n  consequence: {ch.consequence}")
            if args.approve:
                if not sess.adapter.is_fixture:
                    print("--approve is only accepted for fixture surfaces; real surfaces need an interactive decision.")
                    approved, modality = False, "keyboard"
                else:
                    approved, modality = True, "test"
            elif sys.stdin.isatty():
                approved = input("Approve exactly this action? Type 'approve' to confirm: ").strip().lower() == "approve"
                modality = "keyboard"
            else:
                approved, modality = False, "keyboard"
            st = sess.runner.decide(approved, modality=modality)
            print(f"[{st.value}] {sess.runner.message}")
        for s in sess.runner.steps:
            print(f"  step {s.step_id}: {s.status} {s.note}")
        if args.json:
            print(json.dumps({"state": st.value, "message": sess.runner.message,
                              "steps": [s.__dict__ for s in sess.runner.steps]}))
        return 0 if st == TaskState.COMPLETED else 2
    finally:
        sess.close()


if __name__ == "__main__":
    sys.exit(main())
