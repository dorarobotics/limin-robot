#!/usr/bin/env python3
"""Fake AKA-00 HTTP control server — for hardware-free octos demos.

Stands in for the AKA-00 board's on-board HTTP control API so the `aka00`
octos skill can be exercised end-to-end (including the SKILL.md
init / ready_check / shutdown / emergency_shutdown lifecycle hooks, which
curl `/api/ip`) with no robot attached. Every request is logged to the
console in human-readable form, e.g. `turn_left is called`.

Usage:
    python3 dev/fake_aka00_server.py                 # binds 127.0.0.1:8080
    AKA_FAKE_PORT=9000 python3 dev/fake_aka00_server.py

Then point the skill at it before `octos serve`:
    export AKA_URL=http://127.0.0.1:8080

Stdlib only — no pip install. Pairs with setup.md.
"""
from __future__ import annotations

import os
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlparse

# /api/control?action=... value -> the octos tool that produced it (for friendly logs)
ACTION_VERB = {
    "up": "move_forward",
    "down": "move_backward",
    "left": "turn_left",
    "right": "turn_right",
    "stop": "stop",
    "grab": "grab",
    "release": "release",
}


class Handler(BaseHTTPRequestHandler):
    def _ok(self, body: str = "OK") -> None:
        data = body.encode()
        self.send_response(200)
        self.send_header("Content-Type", "text/plain")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self) -> None:  # noqa: N802 (http.server API)
        u = urlparse(self.path)
        if u.path == "/api/ip":
            print("[fake-aka00] GET /api/ip  ->  200 (health check)", flush=True)
            self._ok("127.0.0.1")
            return
        if u.path == "/api/control":
            q = parse_qs(u.query)
            action = (q.get("action") or [""])[0]
            speed = (q.get("speed") or ["-"])[0]
            t = (q.get("time") or ["-"])[0]
            verb = ACTION_VERB.get(action, f"?unknown:{action}")
            print(
                f"[fake-aka00] {verb} is called  "
                f"(action={action} speed={speed} time={t}ms)  ->  200",
                flush=True,
            )
            self._ok("OK")
            return
        print(f"[fake-aka00] GET {self.path}  ->  404", flush=True)
        self.send_error(404)

    def log_message(self, *args) -> None:  # silence default access log; we print our own
        pass


def main() -> None:
    host = os.environ.get("AKA_FAKE_HOST", "127.0.0.1")
    port = int(os.environ.get("AKA_FAKE_PORT", "8080"))
    print(
        f"[fake-aka00] listening on http://{host}:{port}  "
        f"(set AKA_URL=http://{host}:{port})",
        flush=True,
    )
    ThreadingHTTPServer((host, port), Handler).serve_forever()


if __name__ == "__main__":
    main()
