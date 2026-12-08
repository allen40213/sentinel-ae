"""Offline speech through installed local engines. Never a network voice."""

from __future__ import annotations

import platform
import shutil
import subprocess


class SpeechService:
    def __init__(self) -> None:
        self._qt = None
        self.enabled = True
        self.reason = ""
        self.backend = ""
        self._probe()

    def _probe(self) -> None:
        try:
            from PySide6.QtTextToSpeech import QTextToSpeech

            engines = [e for e in QTextToSpeech.availableEngines() if e not in ("mock",)]
            # Exclude engines that may be network-backed; only local platform engines are accepted.
            local = [e for e in engines if e in ("speechd", "flite", "sapi", "winrt", "darwin", "macos", "avfoundation")]
            if local:
                self.backend = f"qt:{local[0]}"
                self._qt_engine = local[0]
                return
        except Exception:
            pass
        system = platform.system()
        for exe in (["say"] if system == "Darwin" else ["spd-say", "espeak-ng", "espeak"]):
            if shutil.which(exe):
                self.backend = f"cli:{exe}"
                return
        self.reason = "no installed local speech engine found; text-only mode"

    @property
    def available(self) -> bool:
        return bool(self.backend)

    def speak(self, text: str) -> bool:
        if not self.enabled or not self.available:
            return False
        if self.backend.startswith("qt:"):
            from PySide6.QtTextToSpeech import QTextToSpeech

            if self._qt is None:
                self._qt = QTextToSpeech(self._qt_engine)
            self._qt.say(text)
            return True
        exe = self.backend.split(":", 1)[1]
        subprocess.Popen([exe, text], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        return True

    def stop(self) -> None:
        if self._qt is not None:
            self._qt.stop()
