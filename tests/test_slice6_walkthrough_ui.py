"""Slice 6 tests: standalone loopback walkthrough.sh --check and UI verifier entrypoint."""

from __future__ import annotations

import json
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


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
