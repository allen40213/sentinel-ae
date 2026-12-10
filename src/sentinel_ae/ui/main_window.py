"""Accessible keyboard-operable task navigator (PySide6 / Qt Widgets).

Every control has an explicit accessible name and description, a mnemonic or
shortcut, and a logical tab order. Task work runs on one worker thread (so the
browser adapter stays thread-affine); Stop and Pause run on the UI thread and
call the broker's StopController directly, without waiting for the worker.
"""

from __future__ import annotations

import concurrent.futures
from pathlib import Path
from typing import Any

from PySide6.QtCore import QObject, Qt, Signal
from PySide6.QtGui import QAction, QFont, QKeySequence, QShortcut
from PySide6.QtWidgets import (
    QApplication,
    QCheckBox,
    QComboBox,
    QFormLayout,
    QGroupBox,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QLineEdit,
    QListWidget,
    QMainWindow,
    QMessageBox,
    QPlainTextEdit,
    QPushButton,
    QSpinBox,
    QTableWidget,
    QTableWidgetItem,
    QTabWidget,
    QVBoxLayout,
    QWidget,
)

from .. import PREVIEW_LABEL, __version__
from ..app import SURFACES, Session
from ..planner import parse_request
from ..state_machine import TaskState

DEFAULT_PREFS = {"speak": False, "font_point_size": 11, "verbosity": "normal"}


def _name(w: QWidget, name: str, desc: str = "") -> QWidget:
    w.setAccessibleName(name)
    if desc:
        w.setAccessibleDescription(desc)
        w.setToolTip(desc)
    return w


class Bridge(QObject):
    event = Signal(str, object)


class MainWindow(QMainWindow):
    def __init__(self, data_dir: Path, surface: str = "fixture-native", target: str = "") -> None:
        super().__init__()
        self.data_dir = data_dir
        self.bridge = Bridge()
        self.bridge.event.connect(self._on_event)
        self.pool = concurrent.futures.ThreadPoolExecutor(max_workers=1, thread_name_prefix="sentinel-task")
        self.session: Session | None = None
        self.setWindowTitle(f"Sentinel AE {__version__} - {PREVIEW_LABEL}")
        self._build(surface, target)
        self._open_session()

    # ------------------------------------------------------------------ layout
    def _build(self, surface: str, target: str) -> None:
        root = QWidget()
        lay = QVBoxLayout(root)

        banner = QLabel(f"{PREVIEW_LABEL}. Fixtures are test surfaces, not platform support.")
        _name(banner, "Preview notice")
        lay.addWidget(banner)

        # Control strip: stop is always first and always enabled.
        strip = QHBoxLayout()
        self.stop_btn = QPushButton("&Emergency stop")
        _name(self.stop_btn, "Emergency stop", "Stops all Sentinel input immediately. Shortcut Ctrl+Shift+S or F12.")
        self.stop_btn.setMinimumHeight(44)
        self.pause_btn = QPushButton("&Pause")
        _name(self.pause_btn, "Pause task", "Pauses before the next action and releases control. Shortcut Ctrl+Shift+P.")
        self.resume_btn = QPushButton("Res&ume")
        _name(self.resume_btn, "Resume task", "Re-inspects the live screen, then continues.")
        self.notapplied_btn = QPushButton("Confirm &not applied")
        _name(self.notapplied_btn, "Confirm not applied",
              "After you checked the record yourself: the uncertain change did not apply. Sentinel will not resend it without new approval.")
        for b in (self.stop_btn, self.pause_btn, self.resume_btn, self.notapplied_btn):
            strip.addWidget(b)
        lay.addLayout(strip)
        self.stop_btn.clicked.connect(self.emergency_stop)
        self.pause_btn.clicked.connect(self.pause)
        self.resume_btn.clicked.connect(self.resume)
        self.notapplied_btn.clicked.connect(self.confirm_not_applied)
        for seq in ("Ctrl+Shift+S", "F12"):
            sc = QShortcut(QKeySequence(seq), self)
            sc.setContext(Qt.ApplicationShortcut)
            sc.activated.connect(self.emergency_stop)
        sc = QShortcut(QKeySequence("Ctrl+Shift+P"), self)
        sc.setContext(Qt.ApplicationShortcut)
        sc.activated.connect(self.pause)

        self.state_label = QLabel("State: idle")
        _name(self.state_label, "Task state")
        self.message = QLabel("")
        self.message.setWordWrap(True)
        _name(self.message, "Task message", "Latest status, blocked reason or result.")
        self.message.setTextInteractionFlags(Qt.TextSelectableByKeyboard | Qt.TextSelectableByMouse)
        self.message.setFocusPolicy(Qt.StrongFocus)
        lay.addWidget(self.state_label)
        lay.addWidget(self.message)

        # Task setup
        form_box = QGroupBox("Task")
        form = QFormLayout(form_box)
        self.surface = QComboBox()
        for k, v in SURFACES.items():
            self.surface.addItem(v, k)
        self.surface.setCurrentIndex(list(SURFACES).index(surface))
        _name(self.surface, "Target surface", "Which authorized window or fixture Sentinel may observe and act in.")
        self.target = QLineEdit(target)
        _name(self.target, "Target application or URL", "Application name or process id for native; URL for browser.")
        self.connect_btn = QPushButton("&Connect target")
        _name(self.connect_btn, "Connect target", "Opens the selected surface and refreshes capability states.")
        self.connect_btn.clicked.connect(self._open_session)
        self.request = QLineEdit()
        self.request.setPlaceholderText("e.g. Project=Apollo; Hours=8; Notes=Release prep; submit   or   describe")
        _name(self.request, "Task request", "What you want done. 'describe' reads the window; Field=value pairs fill fields.")
        self.start_btn = QPushButton("&Start task")
        _name(self.start_btn, "Start task")
        self.start_btn.clicked.connect(self.start_task)
        self.request.returnPressed.connect(self.start_task)
        lbl_s, lbl_t, lbl_r = QLabel("Sur&face"), QLabel("&Target"), QLabel("&Request")
        lbl_s.setBuddy(self.surface)
        lbl_t.setBuddy(self.target)
        lbl_r.setBuddy(self.request)
        form.addRow(lbl_s, self.surface)
        form.addRow(lbl_t, self.target)
        form.addRow("", self.connect_btn)
        form.addRow(lbl_r, self.request)
        form.addRow("", self.start_btn)
        lay.addWidget(form_box)

        # Confirmation panel (hidden unless a challenge is pending)
        self.confirm_box = QGroupBox("Confirmation required")
        _name(self.confirm_box, "Confirmation required")
        cl = QVBoxLayout(self.confirm_box)
        self.confirm_text = QPlainTextEdit()
        self.confirm_text.setReadOnly(True)
        _name(self.confirm_text, "Action to review", "Exact action, target, record, values and consequence.")
        self.approve_btn = QPushButton("&Approve this exact action")
        _name(self.approve_btn, "Approve this exact action", "Approves only what is shown. Any change requires new approval.")
        self.decline_btn = QPushButton("&Cancel action")
        _name(self.decline_btn, "Cancel action", "Nothing is sent.")
        row = QHBoxLayout()
        row.addWidget(self.approve_btn)
        row.addWidget(self.decline_btn)
        cl.addWidget(self.confirm_text)
        cl.addLayout(row)
        self.approve_btn.clicked.connect(lambda: self.decide(True))
        self.decline_btn.clicked.connect(lambda: self.decide(False))
        self.confirm_box.setVisible(False)
        lay.addWidget(self.confirm_box)

        # Tabs
        self.tabs = QTabWidget()
        _name(self.tabs, "Details")
        self.steps = QListWidget()
        _name(self.steps, "Steps", "Planned steps with verified, awaiting, blocked or unknown status.")
        self.observation = QListWidget()
        _name(self.observation, "Observation", "Grounded spatial description of the authorized window, with sources.")
        self.caps = QTableWidget(0, 3)
        self.caps.setHorizontalHeaderLabels(["Capability", "Status", "Reason"])
        self.caps.horizontalHeader().setSectionResizeMode(2, QHeaderView.Stretch)
        self.caps.setEditTriggers(QTableWidget.NoEditTriggers)
        _name(self.caps, "Capabilities and permissions", "Supported, denied or unavailable, with the reason.")
        self.checkpoints = QListWidget()
        _name(self.checkpoints, "Saved checkpoints", "Local task checkpoints; live state is re-inspected before resuming.")
        self.delete_ckpt_btn = QPushButton("&Delete selected checkpoint")
        _name(self.delete_ckpt_btn, "Delete selected checkpoint", "Removes the note, its index entry and evidence references.")
        self.delete_ckpt_btn.clicked.connect(self.delete_checkpoint)
        ck = QWidget()
        ckl = QVBoxLayout(ck)
        ckl.addWidget(self.checkpoints)
        ckl.addWidget(self.delete_ckpt_btn)
        self.audit = QListWidget()
        _name(self.audit, "Activity log", "Authorizations, receipts and verification results.")

        prefs = QWidget()
        pl = QFormLayout(prefs)
        self.speak_cb = QCheckBox("Speak status with an offline voice")
        _name(self.speak_cb, "Speak status", "Uses an installed local speech engine only.")
        self.font_spin = QSpinBox()
        self.font_spin.setRange(8, 32)
        _name(self.font_spin, "Text size in points")
        self.verbosity = QComboBox()
        self.verbosity.addItems(["brief", "normal", "detailed"])
        _name(self.verbosity, "Description verbosity")
        self.save_prefs_btn = QPushButton("Save &preferences")
        _name(self.save_prefs_btn, "Save preferences", "Saved locally as an editable Markdown note.")
        self.save_prefs_btn.clicked.connect(self.save_prefs)
        pl.addRow(self.speak_cb)
        pl.addRow("Text size", self.font_spin)
        pl.addRow("Verbosity", self.verbosity)
        pl.addRow(self.save_prefs_btn)

        for w, t in ((self.steps, "Ste&ps"), (self.observation, "&Observation"), (self.caps, "Capa&bilities"),
                     (ck, "Chec&kpoints"), (self.audit, "Acti&vity"), (prefs, "Pre&ferences")):
            self.tabs.addTab(w, t)
        lay.addWidget(self.tabs, 1)
        self.setCentralWidget(root)

        quit_act = QAction("&Quit", self)
        quit_act.setShortcut(QKeySequence.Quit)
        quit_act.triggered.connect(self.close)
        self.menuBar().addMenu("&File").addAction(quit_act)

        QWidget.setTabOrder(self.stop_btn, self.pause_btn)
        QWidget.setTabOrder(self.pause_btn, self.resume_btn)
        QWidget.setTabOrder(self.resume_btn, self.notapplied_btn)
        QWidget.setTabOrder(self.notapplied_btn, self.message)
        QWidget.setTabOrder(self.message, self.surface)
        self.resize(900, 760)

    # ------------------------------------------------------------------ session
    def _open_session(self) -> None:
        if self.session is not None:
            old = self.session
            self.pool.submit(old.close).result(timeout=30)
            self.session = None
        surface = self.surface.currentData()
        try:
            self.session = self.pool.submit(
                Session, self.data_dir, surface, self.target.text().strip(), False,
                lambda k, p: self.bridge.event.emit(k, p),
            ).result(timeout=60)
        except Exception as e:
            self._say(f"Could not open {SURFACES[surface]}: {e}")
            self._set_caps(None)
            return
        if self.session.recovered:
            self._say(f"Recovered after restart: {len(self.session.recovered)} interrupted action(s) marked unknown; they will not be retried.")
        self._load_prefs()
        self._refresh_caps()
        self._refresh_checkpoints()
        self._update_buttons()

    def _refresh_caps(self) -> None:
        if not self.session:
            return
        try:
            rep = self.pool.submit(self.session.capabilities).result(timeout=30)
        except Exception as e:
            self._say(f"Capability probe failed: {e}")
            return
        rows = [(c.name.value, c.status.value, c.reason) for c in rep.capabilities] + self.session.extra_status()
        rows.insert(0, ("backend", "fixture" if rep.is_fixture else "native/browser", f"{rep.backend} on {rep.os_family} {rep.session}"))
        self._set_caps(rows)

    def _set_caps(self, rows: list[tuple[str, str, str]] | None) -> None:
        rows = rows or []
        self.caps.setRowCount(len(rows))
        for i, r in enumerate(rows):
            for j, v in enumerate(r):
                self.caps.setItem(i, j, QTableWidgetItem(v))

    # ------------------------------------------------------------------ actions
    def start_task(self) -> None:
        if not self.session:
            self._say("No target connected.")
            return
        req = self.request.text().strip()
        self.steps.clear()
        self.observation.clear()
        self.pool.submit(self._guard, self.session.runner.start, parse_request(req))
        self._update_buttons(busy=True)

    def decide(self, approved: bool) -> None:
        if self.session:
            self.confirm_box.setVisible(False)
            self.pool.submit(self._guard, self.session.runner.decide, approved, "keyboard")

    def emergency_stop(self) -> None:
        if self.session:
            ns = self.session.runner.stop("emergency stop")
            self.confirm_box.setVisible(False)
            self._say(f"Emergency stop. Input blocked in {ns / 1e6:.2f} ms. Nothing further will be sent.")
            self._update_buttons()

    def pause(self) -> None:
        if self.session:
            self.session.runner.pause("paused by you")
            self.confirm_box.setVisible(False)
            self._say("Paused. Control is yours.")

    def resume(self) -> None:
        if self.session:
            self.pool.submit(self._guard, self.session.runner.resume)

    def confirm_not_applied(self) -> None:
        if not self.session:
            return
        r = QMessageBox.question(self, "Confirm not applied",
                                 "Have you checked the record yourself and confirmed the uncertain change did NOT apply?")
        if r == QMessageBox.Yes and self.session.runner.confirm_not_applied():
            self._say("Recorded. The change may be attempted again only with fresh approval.")

    def _guard(self, fn: Any, *a: Any) -> None:
        try:
            fn(*a)
        except Exception as e:
            self.bridge.event.emit("warning", {"message": f"{type(e).__name__}: {e}"})
        finally:
            self.bridge.event.emit("idle", {})

    # ------------------------------------------------------------------ events
    def _on_event(self, kind: str, p: dict) -> None:
        if kind == "state":
            self.state_label.setText(f"State: {p['state'].lower().replace('_', ' ')}")
            if p.get("reason"):
                self._say(p["reason"])
            if p["state"] in ("PAUSED", "COMPLETED", "AWAITING_CONFIRMATION"):
                self._refresh_checkpoints()
        elif kind == "observation":
            self.observation.clear()
            self.observation.addItems(p["summary"])
        elif kind == "plan":
            self._render_steps(p["steps"])
        elif kind == "step":
            self._render_steps(self.session.runner.steps if self.session else [])
        elif kind == "challenge":
            ch = p["challenge"]
            vals = "\n".join(f"  {k}: {v}" for k, v in ch.reviewed_values.items())
            self.confirm_text.setPlainText(
                f"Action: {ch.action_summary}\nTarget: {ch.target_summary}\nRecord: {ch.record_summary}\n"
                f"Values:\n{vals}\nConsequence: {ch.consequence}\n\n"
                "Approval covers exactly this. If the screen, target or values change, Sentinel will ask again."
            )
            self.confirm_box.setVisible(True)
            self.confirm_text.setFocus()
            self._say("Confirmation required. Review the action, then choose Approve or Cancel.")
        elif kind in ("authorization", "receipt", "verification"):
            self.audit.addItem(self._audit_line(kind, p))
        elif kind == "warning":
            self._say(p["message"])
        elif kind == "idle":
            pass
        self._update_buttons()

    @staticmethod
    def _audit_line(kind: str, p: dict) -> str:
        if kind == "authorization":
            return f"authorize: {p['decision']} ({p.get('risk')}) - {p['reason']}"
        if kind == "receipt":
            r = p["receipt"]
            return f"receipt: {r.result} effect={r.effect.value} {r.detail}"
        v = p["result"]
        return f"verify: {v.outcome.value} {'; '.join(v.forbidden_effects)}"

    def _render_steps(self, steps: list) -> None:
        self.steps.clear()
        for i, s in enumerate(steps, 1):
            self.steps.addItem(f"{i}. [{s.status}] {s.description}{' - ' + s.note if s.note else ''}")

    def _say(self, text: str) -> None:
        self.message.setText(text)
        try:  # Qt >= 6.8 screen-reader announcement
            from PySide6.QtGui import QAccessible, QAccessibleAnnouncementEvent

            QAccessible.updateAccessibility(QAccessibleAnnouncementEvent(self.message, text))
        except Exception:
            pass
        if self.speak_cb.isChecked() and self.session is not None:
            from ..speech import SpeechService

            if not hasattr(self, "_speech"):
                self._speech = SpeechService()
            self._speech.speak(text)

    def _update_buttons(self, busy: bool = False) -> None:
        st = self.session.runner.state if self.session else TaskState.IDLE
        active = st not in (TaskState.IDLE, TaskState.COMPLETED, TaskState.PAUSED)
        self.stop_btn.setEnabled(True)
        self.pause_btn.setEnabled(active)
        self.resume_btn.setEnabled(st == TaskState.PAUSED)
        self.start_btn.setEnabled(not active and not busy and self.session is not None)
        has_unknown = bool(self.session and self.session.runner.task_id and
                           self.session.journal.unknown_intents(self.session.runner.task_id))
        self.notapplied_btn.setEnabled(st == TaskState.PAUSED and has_unknown)

    # ------------------------------------------------------------------ prefs/checkpoints
    def _load_prefs(self) -> None:
        prefs = {**DEFAULT_PREFS, **(self.session.vault.load_preferences() if self.session else {})}
        self.speak_cb.setChecked(bool(prefs["speak"]))
        self.font_spin.setValue(int(prefs["font_point_size"]))
        self.verbosity.setCurrentText(str(prefs["verbosity"]))
        self._apply_font(int(prefs["font_point_size"]))

    def _apply_font(self, pts: int) -> None:
        f = QFont(QApplication.font())
        f.setPointSize(pts)
        QApplication.setFont(f)

    def save_prefs(self) -> None:
        if not self.session:
            return
        prefs = {"speak": self.speak_cb.isChecked(), "font_point_size": self.font_spin.value(),
                 "verbosity": self.verbosity.currentText()}
        self.session.vault.save_preferences(prefs)
        self._apply_font(prefs["font_point_size"])
        self._say("Preferences saved locally.")

    def _refresh_checkpoints(self) -> None:
        self.checkpoints.clear()
        if not self.session:
            return
        for m in self.session.vault.list_checkpoints():
            self.checkpoints.addItem(f"{m['task_id']} | {m.get('state')} | {m.get('goal', '')[:60]} | next: {m.get('next_step', '')[:60]}")

    def delete_checkpoint(self) -> None:
        it = self.checkpoints.currentItem()
        if it and self.session:
            self.session.vault.delete_task(it.text().split(" | ", 1)[0])
            self._refresh_checkpoints()
            self._say("Checkpoint deleted.")

    def closeEvent(self, e: Any) -> None:
        if self.session:
            self.session.runner.stop("application closing")
            try:
                self.pool.submit(self.session.close).result(timeout=30)
            except Exception:
                pass
        self.pool.shutdown(wait=False, cancel_futures=True)
        super().closeEvent(e)


def run_ui(data_dir: Path, surface: str = "fixture-native", target: str = "") -> int:
    app = QApplication.instance() or QApplication([])
    app.setApplicationName("Sentinel AE")
    w = MainWindow(data_dir, surface, target)
    w.show()
    w.stop_btn.setFocus()
    return app.exec()
