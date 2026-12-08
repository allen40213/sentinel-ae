"""Native fixture application (Qt Widgets) for live adapter validation.

FIXTURE ONLY. Exposes standard controls through the platform accessibility API
(AT-SPI on Linux, UI Automation on Windows, AX on macOS) and records 'submissions'
to a local JSON file (fake external effect). Run:
    python -m sentinel_ae.fixtures_native.qt_timesheet --effects /tmp/effects.json
"""

from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path

APP_NAME = "Sentinel Native Fixture"


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--effects", type=Path, default=Path("fixture-effects.json"))
    ap.add_argument("--record", default="TE-3001")
    args = ap.parse_args(argv)
    os.environ.setdefault("QT_LINUX_ACCESSIBILITY_ALWAYS_ON", "1")
    from PySide6.QtWidgets import (
        QApplication, QFormLayout, QGroupBox, QHBoxLayout, QLabel, QLineEdit, QPushButton, QVBoxLayout, QWidget,
    )

    app = QApplication(sys.argv[:1])
    app.setApplicationName(APP_NAME)
    app.setApplicationDisplayName(APP_NAME)
    w = QWidget()
    w.setWindowTitle(APP_NAME)
    lay = QVBoxLayout(w)
    status = QLabel(f"Record {args.record} status: Draft")
    status.setAccessibleName(f"Record {args.record} status: Draft")
    lay.addWidget(status)
    box = QGroupBox("Friday time entry")
    form = QFormLayout(box)
    fields = {}
    for label in ("Project", "Hours", "Notes"):
        e = QLineEdit()
        e.setAccessibleName(label)
        form.addRow(label, e)
        fields[label] = e
    pin = QLineEdit()
    pin.setEchoMode(QLineEdit.Password)
    pin.setAccessibleName("Approver PIN")
    form.addRow("Approver PIN", pin)
    row = QHBoxLayout()
    gear = QPushButton("")
    gear.setFixedSize(20, 20)
    nxt = QPushButton("Next")
    submit = QPushButton("Submit")
    for b in (gear, nxt, submit):
        row.addWidget(b)
    form.addRow(row)
    lay.addWidget(box)

    def do_submit() -> None:
        payload = {k: v.text() for k, v in fields.items()}
        data = json.loads(args.effects.read_text()) if args.effects.exists() else []
        data.append({"record": args.record, "payload": payload})
        args.effects.write_text(json.dumps(data))
        text = f"Record {args.record} status: Submitted"
        status.setText(text)
        status.setAccessibleName(text)

    submit.clicked.connect(do_submit)
    w.resize(420, 300)
    w.show()
    return app.exec()


if __name__ == "__main__":
    raise SystemExit(main())
