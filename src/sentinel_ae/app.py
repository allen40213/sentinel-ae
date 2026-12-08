"""Session assembly shared by the Qt shell, the CLI and tests."""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Callable

from .adapters.base import SurfaceAdapter
from .broker import ActionBroker
from .contracts import CapabilityReport
from .coordinator import TaskRunner
from .inference import LocalInferenceClient
from .journal import ActionJournal
from .memory.vault import Vault
from .ocr import TesseractOcr

SURFACES = {
    "fixture-native": "Synthetic native fixture (test fixture, not platform support)",
    "fixture-web": "Web fixture in Chromium (test fixture with fake service)",
    "browser": "Chromium browser at a URL (dedicated profile)",
    "native": "Native desktop application (platform helper)",
}


def default_data_dir() -> Path:
    from platformdirs import user_data_dir

    return Path(user_data_dir("SentinelAE", appauthor=False))


@dataclass
class Session:
    data_dir: Path
    surface: str
    target: str = ""
    headless: bool = True
    on_event: Callable[[str, dict], None] | None = None
    broker: ActionBroker = field(init=False)
    vault: Vault = field(init=False)
    adapter: SurfaceAdapter = field(init=False)
    runner: TaskRunner = field(init=False)
    _server: Any = field(init=False, default=None)

    def __post_init__(self) -> None:
        self.data_dir.mkdir(parents=True, exist_ok=True)
        self.journal = ActionJournal(self.data_dir / "journal.sqlite")
        self.recovered = self.journal.reconcile_after_restart()
        self.broker = ActionBroker(self.journal)
        self.vault = Vault(self.data_dir / "vault")
        self.adapter = self._make_adapter()
        self.runner = TaskRunner(self.broker, self.adapter, on_event=self.on_event, vault=self.vault)
        self.inference = LocalInferenceClient(manifest_path=self.data_dir / "models" / "manifest.json",
                                              api_key_file=self.data_dir / "config" / "inference.key")
        self.ocr = TesseractOcr()

    def _make_adapter(self) -> SurfaceAdapter:
        if self.surface == "fixture-native":
            from .adapters.fixture_native import SyntheticNativeFixture

            return SyntheticNativeFixture(self.broker.verifier())
        if self.surface in ("fixture-web", "browser"):
            from .adapters.browser import PlaywrightChromium

            url = self.target
            if self.surface == "fixture-web":
                from .fixtures_web.server import FixtureServer

                self._server = FixtureServer().start()
                url = self._server.origin + "/"
            if not url:
                raise ValueError("browser surface needs a URL")
            return PlaywrightChromium(self.broker.verifier(), url, self.data_dir / "profiles" / "chromium", headless=self.headless)
        if self.surface == "native":
            from .helpers.client import HelperAdapter

            if not self.target:
                raise ValueError("native surface needs an application name or pid")
            tgt = {"pid": int(self.target)} if self.target.isdigit() else {"app_name": self.target}
            return HelperAdapter(self.broker.key, self.broker.lease, tgt, scope_app="" if "pid" in tgt else self.target)
        raise ValueError(f"unknown surface {self.surface}")

    def capabilities(self) -> CapabilityReport:
        return self.adapter.capabilities()

    def extra_status(self) -> list[tuple[str, str, str]]:
        inf = self.inference.status()
        ocr_ok, ocr_why = self.ocr.status()
        vs = self.vault.status()
        return [
            ("local_inference", "supported" if inf.available else "unavailable", inf.reason),
            ("local_ocr", "supported" if ocr_ok else "unavailable", ocr_why),
            ("encrypted_memory", "supported" if vs["sensitive_memory_enabled"] else "unavailable",
             f"{vs['encryption']}: {vs['encryption_reason']}; sensitive memory {'on' if vs['sensitive_memory_enabled'] else 'off'}"),
            ("hosted_fallback", "unavailable", "disabled by design: no remote inference or screen upload"),
        ]

    def close(self) -> None:
        try:
            self.adapter.close()
        finally:
            if self._server:
                self._server.stop()
            self.vault.close()
