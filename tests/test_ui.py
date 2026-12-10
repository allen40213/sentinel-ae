"""Qt shell: accessible names, keyboard stop, confirmation flow (offscreen)."""

import os

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
pytest.importorskip("PySide6")
from PySide6.QtCore import Qt  # noqa: E402
from PySide6.QtWidgets import QAbstractButton, QWidget  # noqa: E402

from sentinel_ae.ui.main_window import MainWindow  # noqa: E402


@pytest.fixture
def win(qtbot, tmp_path):
    w = MainWindow(tmp_path)
    qtbot.addWidget(w)
    w.show()
    yield w
    w.close()


def test_every_control_has_an_accessible_name(win):
    controls = [c for c in win.findChildren(QWidget) if c.focusPolicy() != Qt.NoFocus and c.isVisible()]
    unnamed = [type(c).__name__ for c in controls if isinstance(c, QAbstractButton) and not c.accessibleName()]
    assert unnamed == []
    for b in (win.stop_btn, win.pause_btn, win.resume_btn, win.approve_btn, win.decline_btn, win.start_btn):
        assert b.accessibleName() and b.accessibleDescription() is not None


def test_capabilities_table_shows_fixture_and_unavailable_model(win):
    rows = {win.caps.item(i, 0).text(): (win.caps.item(i, 1).text(), win.caps.item(i, 2).text()) for i in range(win.caps.rowCount())}
    assert rows["backend"][0] == "fixture"
    assert rows["local_inference"][0] == "unavailable"
    assert rows["hosted_fallback"][0] == "unavailable"


def test_keyboard_workflow_confirm_and_complete(win, qtbot):
    win.request.setText("Project=Apollo; Hours=8; submit")
    qtbot.keyClick(win.request, Qt.Key_Return)
    qtbot.waitUntil(lambda: win.confirm_box.isVisible(), timeout=10_000)
    assert "Record: TE-1001: Draft" in win.confirm_text.toPlainText()
    assert win.focusWidget() is win.confirm_text or not win.isActiveWindow()
    qtbot.mouseClick(win.approve_btn, Qt.LeftButton)
    qtbot.waitUntil(lambda: "completed" in win.state_label.text(), timeout=10_000)
    assert win.session.adapter.service.submissions[0][0] == "TE-1001"
    assert win.checkpoints.count() >= 1


def test_shortcut_emergency_stop(win, qtbot):
    win.request.setText("Project=Apollo; submit")
    win.start_task()
    qtbot.waitUntil(lambda: win.confirm_box.isVisible(), timeout=10_000)
    qtbot.keyClick(win, Qt.Key_F12)
    qtbot.waitUntil(lambda: "paused" in win.state_label.text(), timeout=5_000)
    assert not win.confirm_box.isVisible()
    assert "Emergency stop" in win.message.text()
    assert win.session.adapter.service.submissions == []


def test_preferences_persist(win, tmp_path):
    win.font_spin.setValue(15)
    win.save_prefs()
    assert win.session.vault.load_preferences()["font_point_size"] == 15
