"""Local web fixture server with a fake external record service (127.0.0.1 only).
FIXTURE ONLY. Submissions are kept in memory and exposed for test assertions."""

from __future__ import annotations

import json
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

HTML = (Path(__file__).parent / "timesheet.html").read_bytes()


class FakeRecordService:
    def __init__(self) -> None:
        self.records = {"TE-2001": "Draft"}
        self.submissions: list[tuple[str, dict]] = []
        self.lock = threading.Lock()


def make_handler(svc: FakeRecordService):
    class H(BaseHTTPRequestHandler):
        def log_message(self, *a):  # quiet
            return

        def _json(self, code: int, obj) -> None:
            data = json.dumps(obj).encode()
            self.send_response(code)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)

        def do_GET(self):
            if self.path in ("/", "/index.html"):
                self.send_response(200)
                self.send_header("Content-Type", "text/html; charset=utf-8")
                self.send_header("Content-Length", str(len(HTML)))
                self.end_headers()
                self.wfile.write(HTML)
            elif self.path.startswith("/api/records/"):
                rid = self.path.rsplit("/", 1)[1]
                with svc.lock:
                    st = svc.records.get(rid)
                self._json(200 if st else 404, {"id": rid, "state": st})
            else:
                self._json(404, {})

        def do_POST(self):
            parts = self.path.strip("/").split("/")
            if len(parts) == 4 and parts[:2] == ["api", "records"] and parts[3] == "submit":
                n = min(int(self.headers.get("Content-Length", "0")), 65536)
                body = json.loads(self.rfile.read(n) or b"{}")
                with svc.lock:
                    if parts[2] not in svc.records:
                        return self._json(404, {})
                    svc.submissions.append((parts[2], body))
                    svc.records[parts[2]] = "Submitted"
                return self._json(200, {"ok": True})
            self._json(404, {})

    return H


class FixtureServer:
    def __init__(self, port: int = 0) -> None:
        self.service = FakeRecordService()
        self.httpd = ThreadingHTTPServer(("127.0.0.1", port), make_handler(self.service))
        self.thread = threading.Thread(target=self.httpd.serve_forever, daemon=True)

    @property
    def origin(self) -> str:
        return f"http://127.0.0.1:{self.httpd.server_address[1]}"

    def start(self) -> "FixtureServer":
        self.thread.start()
        return self

    def stop(self) -> None:
        self.httpd.shutdown()
        self.httpd.server_close()
