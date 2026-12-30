"""Slice 1 skeleton, zero-workflows policy, ADR links, and CLI version tests."""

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


def test_workflows_and_binaries_manifest(tmp_path: Path) -> None:
    workflows_dir = ROOT / ".github/workflows"
    assert not workflows_dir.exists() or list(workflows_dir.iterdir()) == []

    res = subprocess.run(
        [sys.executable, str(ROOT / "scripts/check_workflows.py"), str(ROOT)],
        capture_output=True,
        text=True,
        check=False,
    )
    assert res.returncode == 0, res.stdout + res.stderr
    assert res.stdout.strip() == "PASS"

    # Negative tests: check_workflows.py must fail closed on any workflow file, subdir, or symlink.
    bad_yaml_root = tmp_path / "with-yaml"
    (bad_yaml_root / ".github/workflows").mkdir(parents=True)
    (bad_yaml_root / ".github/workflows/ci.yml").write_text(
        json.dumps(
            {
                "name": "ci",
                "on": ["push"],
                "permissions": {"contents": "read"},
                "jobs": {"noop": {"runs-on": "ubuntu-24.04", "steps": [{"run": "true"}]}},
            }
        ),
        encoding="utf-8",
    )
    bad_yaml = subprocess.run(
        [sys.executable, str(ROOT / "scripts/check_workflows.py"), str(bad_yaml_root)],
        capture_output=True,
        text=True,
        check=False,
    )
    assert bad_yaml.returncode != 0, bad_yaml.stdout + bad_yaml.stderr
    assert bad_yaml.stdout.startswith("FAIL:"), bad_yaml.stdout

    bad_dir_root = tmp_path / "with-subdir"
    (bad_dir_root / ".github/workflows/nested").mkdir(parents=True)
    bad_dir = subprocess.run(
        [sys.executable, str(ROOT / "scripts/check_workflows.py"), str(bad_dir_root)],
        capture_output=True,
        text=True,
        check=False,
    )
    assert bad_dir.returncode != 0, bad_dir.stdout + bad_dir.stderr
    assert bad_dir.stdout.startswith("FAIL:"), bad_dir.stdout

    bad_link_root = tmp_path / "with-symlink"
    (bad_link_root / ".github/workflows").mkdir(parents=True)
    (bad_link_root / ".github/workflows/link").symlink_to(tmp_path / "missing-target")
    bad_link = subprocess.run(
        [sys.executable, str(ROOT / "scripts/check_workflows.py"), str(bad_link_root)],
        capture_output=True,
        text=True,
        check=False,
    )
    assert bad_link.returncode != 0, bad_link.stdout + bad_link.stderr
    assert bad_link.stdout.startswith("FAIL:"), bad_link.stdout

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
