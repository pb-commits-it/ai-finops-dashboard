"""Slice 6 tests: standalone loopback walkthrough.sh --check, confinement, and UI verifier."""

from __future__ import annotations

import http.client
import importlib.util
import json
import subprocess
import threading
from collections.abc import Callable
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import cast

ROOT = Path(__file__).resolve().parent.parent


def _load_walkthrough_make_handler() -> Callable[[Path], type[BaseHTTPRequestHandler]]:
    script_path = ROOT / "scripts/walkthrough_server.py"
    spec = importlib.util.spec_from_file_location("walkthrough_server_under_test", script_path)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return cast(Callable[[Path], type[BaseHTTPRequestHandler]], module.make_handler)


def _raw_get(port: int, target: str) -> tuple[int, str]:
    conn = http.client.HTTPConnection("127.0.0.1", port, timeout=5)
    try:
        conn.request("GET", target)
        resp = conn.getresponse()
        body = resp.read().decode("utf-8", errors="replace")
        return resp.status, body
    finally:
        conn.close()


def test_walkthrough_script_smoke_check() -> None:
    walkthrough = ROOT / "scripts/walkthrough.sh"
    assert walkthrough.is_file(), "scripts/walkthrough.sh missing"
    res = subprocess.run(
        [str(walkthrough), "--check"],
        cwd=ROOT,
        capture_output=True,
        text=True,
        check=False,
    )
    assert res.returncode == 0, res.stdout + res.stderr
    receipt = json.loads(res.stdout.strip().splitlines()[-1])
    assert receipt["status"] == "OK"
    assert receipt["api_404"] is True
    assert receipt["loopback_only"] is True


def test_verify_ui_script_exists_and_uses_chrome_lock() -> None:
    verify_ui = ROOT / "web/tools/verify-ui.mjs"
    assert verify_ui.is_file(), "web/tools/verify-ui.mjs missing"
    pkg = json.loads((ROOT / "package.json").read_text(encoding="utf-8"))
    assert "with_chrome_lock.py" in pkg["scripts"]["verify:ui"]


def test_walkthrough_server_blocks_path_traversal_and_symlink_escape(tmp_path: Path) -> None:
    dist_dir = tmp_path / "dist"
    (dist_dir / "sub").mkdir(parents=True)
    (dist_dir / "index.html").write_text("INSIDE_DIST", encoding="utf-8")
    (dist_dir / "sub" / "index.html").write_text("INSIDE_SUB", encoding="utf-8")

    outside_dir = tmp_path / "outside"
    outside_dir.mkdir(parents=True)
    outside_index = outside_dir / "index.html"
    outside_index.write_text("OUTSIDE_SECRET_INDEX", encoding="utf-8")
    (outside_dir / "secret.txt").write_text("OUTSIDE_SECRET_FILE", encoding="utf-8")

    sibling_dir = tmp_path / "dist-other"
    sibling_dir.mkdir(parents=True)
    (sibling_dir / "index.html").write_text("SIBLING_OUTSIDE_INDEX", encoding="utf-8")

    symdir = dist_dir / "symdir"
    symdir.mkdir(parents=True)
    (symdir / "index.html").symlink_to(outside_index)

    make_handler = _load_walkthrough_make_handler()
    server = ThreadingHTTPServer(("127.0.0.1", 0), make_handler(dist_dir))
    port = int(server.server_address[1])
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        # Traversal and symlink escape vectors must never return 200 or leak outside content.
        for path in (
            "/../outside",
            "/%2e%2e/outside",
            "/%2e%2e%2foutside",
            "/support/ai-finops-dashboard/../../outside",
            "/symdir",
            "/../dist-other",
        ):
            status, body = _raw_get(port, path)
            assert status in (403, 404), f"{path} returned unexpected HTTP {status}: {body!r}"
            assert "OUTSIDE_SECRET_INDEX" not in body, f"{path} leaked outside index.html"
            assert "SIBLING_OUTSIDE_INDEX" not in body, f"{path} leaked sibling index.html"

        for path in ("/../outside/secret.txt", "/%2e%2e/outside/secret.txt"):
            status, body = _raw_get(port, path)
            assert status in (403, 404), f"{path} returned unexpected HTTP {status}: {body!r}"
            assert "OUTSIDE_SECRET_FILE" not in body, f"{path} leaked outside secret.txt"

        for path in ("/%00", "/..\\outside"):
            status, _body = _raw_get(port, path)
            assert status in (403, 404), f"{path} returned unexpected HTTP {status}"

        # Positive controls inside dist_dir continue to serve cleanly.
        status, body = _raw_get(port, "/")
        assert status == 200 and body == "INSIDE_DIST"

        status, body = _raw_get(port, "/sub")
        assert status == 200 and body == "INSIDE_SUB"

        status, body = _raw_get(port, "/support/ai-finops-dashboard/")
        assert status == 200 and body == "INSIDE_DIST"

        status, _body = _raw_get(port, "/support/ai-finops-dashboard/api/v1/health")
        assert status == 404
    finally:
        server.shutdown()
        server.server_close()
