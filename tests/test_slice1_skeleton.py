"""Slice 1 skeleton, workflow policy, ADR links, and CLI version tests."""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

from ai_finops import __version__
from ai_finops.cli import main

ROOT = Path(__file__).resolve().parent.parent


def test_cli_help_and_version() -> None:
    assert __version__ == "0.1.0"
    assert main([]) == 0


def test_workflows_and_binaries_manifest() -> None:
    res = subprocess.run(
        [sys.executable, str(ROOT / "scripts/check_workflows.py"), str(ROOT)],
        capture_output=True,
        text=True,
        check=False,
    )
    assert res.returncode == 0, res.stdout + res.stderr
    assert res.stdout.strip() == "PASS"

    ci_doc = json.loads((ROOT / ".github/workflows/ci.yml").read_text(encoding="utf-8"))
    assert ci_doc["permissions"] == {"contents": "read"}
    assert "clean-clone" in ci_doc["jobs"]

    binaries = json.loads((ROOT / ".field/binaries.json").read_text(encoding="utf-8"))
    assert binaries["schema"] == "field.binaries.v1"
    assert len(binaries["files"]) == 5
    for entry in binaries["files"]:
        font_path = ROOT / entry["path"]
        assert font_path.is_file()
        assert font_path.stat().st_size == entry["bytes"]


def test_architecture_and_adrs_exist() -> None:
    arch = (ROOT / "docs/architecture.md").read_text(encoding="utf-8")
    assert "(review only)" not in arch
    assert "one 12 GB RTX 5070" in arch
    assert (ROOT / "docs/architecture.svg").is_file()
    for idx in range(1, 9):
        matches = list((ROOT / "docs/adr").glob(f"00{idx}-*.md"))
        assert len(matches) == 1
