#!/usr/bin/env python3
"""Loopback-only static walkthrough server for ai-finops-dashboard (/api/ returns 404)."""

from __future__ import annotations

import argparse
import json
import mimetypes
import signal
import threading
import urllib.error
import urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import unquote, urlsplit

PREFIX = "/support/ai-finops-dashboard"
MIME_OVERRIDES = {
    ".html": "text/html; charset=utf-8",
    ".js": "text/javascript; charset=utf-8",
    ".css": "text/css; charset=utf-8",
    ".json": "application/json; charset=utf-8",
    ".woff2": "font/woff2",
    ".svg": "image/svg+xml",
    ".sse": "text/event-stream; charset=utf-8",
}


def resolve_confined_path(root: Path, raw_path: str) -> tuple[int, Path | None]:
    """Resolve raw_path strictly within root, blocking traversal, NUL/backslash, and symlinks."""
    if "\x00" in raw_path or "\\" in raw_path:
        return (403, None)

    rel = raw_path.lstrip("/")
    try:
        candidate = (root / rel).resolve()
    except (OSError, ValueError):
        return (404, None)

    if not candidate.is_relative_to(root):
        return (403, None)

    if candidate.is_dir():
        try:
            index_candidate = (candidate / "index.html").resolve()
        except (OSError, ValueError):
            return (404, None)
        if not index_candidate.is_relative_to(root) or not index_candidate.is_file():
            return (404, None)
        return (200, index_candidate)

    if candidate.is_file():
        return (200, candidate)

    return (404, None)


def make_handler(dist_dir: Path) -> type[BaseHTTPRequestHandler]:
    root = dist_dir.resolve()

    class WalkthroughHandler(BaseHTTPRequestHandler):
        def log_message(self, format: str, *args: object) -> None:
            return

        def _send_403(self) -> None:
            body = b"403 Forbidden\n"
            self.send_response(403)
            self.send_header("Content-Type", "text/plain; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def _send_404(self) -> None:
            body = b"404 Not Found\n"
            self.send_response(404)
            self.send_header("Content-Type", "text/plain; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def do_POST(self) -> None:
            self._send_404()

        def do_GET(self) -> None:
            parsed = urlsplit(self.path)
            raw_path = unquote(parsed.path)
            if raw_path.startswith((f"{PREFIX}/api/", "/api/")) or raw_path in (
                f"{PREFIX}/api",
                "/api",
            ):
                self._send_404()
                return
            if raw_path == PREFIX:
                raw_path = "/index.html"
            elif raw_path.startswith(f"{PREFIX}/"):
                raw_path = "/" + raw_path[len(PREFIX) + 1 :]
            if raw_path == "/":
                raw_path = "/index.html"

            status, candidate = resolve_confined_path(root, raw_path)
            if status == 403:
                self._send_403()
                return
            if status != 200 or candidate is None:
                self._send_404()
                return

            data = candidate.read_bytes()
            ext = candidate.suffix.lower()
            ctype = MIME_OVERRIDES.get(ext) or mimetypes.guess_type(str(candidate))[0]
            self.send_response(200)
            self.send_header("Content-Type", ctype or "application/octet-stream")
            self.send_header("Content-Length", str(len(data)))
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(data)

    return WalkthroughHandler


def _run_smoke_check(dist_dir: Path) -> int:
    server = ThreadingHTTPServer(("127.0.0.1", 0), make_handler(dist_dir))
    raw_host, port = server.server_address[:2]
    host = raw_host.decode("ascii") if isinstance(raw_host, bytes) else raw_host
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    base = f"http://127.0.0.1:{port}"
    try:
        for route in (
            "/overview.html",
            "/tokens-latency.html",
            "/simulator.html",
            "/method.html",
            f"{PREFIX}/overview.html?standalone=1",
            "/samples/finops-sample-v1/finops.ledger.v1.json",
        ):
            with urllib.request.urlopen(f"{base}{route}", timeout=5) as resp:
                assert resp.status == 200
                body = resp.read().decode("utf-8")
                if route == "/overview.html":
                    assert "$676.23" in body
                    assert "Demo · fictional client" in body

        api_404 = False
        try:
            urllib.request.urlopen(f"{base}{PREFIX}/api/v1/health", timeout=5)
        except urllib.error.HTTPError as err:
            api_404 = err.code == 404
        if not api_404:
            raise RuntimeError("Expected 404 on /support/ai-finops-dashboard/api/v1/health")

        print(
            json.dumps(
                {
                    "status": "OK",
                    "listen": f"{host}:{port}",
                    "loopback_only": host == "127.0.0.1",
                    "api_404": api_404,
                }
            )
        )
        return 0
    finally:
        server.shutdown()
        server.server_close()


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--dist", type=Path, required=True)
    ap.add_argument("--port", type=int, default=8709)
    ap.add_argument("--check", action="store_true")
    ns = ap.parse_args()
    if ns.check:
        return _run_smoke_check(ns.dist)

    server = ThreadingHTTPServer(("127.0.0.1", ns.port), make_handler(ns.dist))
    signal.signal(signal.SIGTERM, lambda *_: threading.Thread(target=server.shutdown).start())
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
