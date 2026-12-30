"""Regression tests for setup identity isolation, uv range, diagnostics, and offline security."""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def _make_fake_bin(
    bin_dir: Path,
    *,
    uv_version: str = "0.10.10",
    node_version: str = "v24.8.0",
    npm_version: str = "11.6.0",
) -> Path:
    bin_dir.mkdir(parents=True, exist_ok=True)
    log_path = bin_dir / "invocations.jsonl"
    for tool in ("git", "uname", "dirname", "cut", "cat", "printf", "sed", "pwd", "sh", "tr"):
        found = shutil.which(tool)
        if found and not (bin_dir / tool).exists():
            (bin_dir / tool).symlink_to(found)
    (bin_dir / "python3").symlink_to(sys.executable)

    uv_script = bin_dir / "uv"
    uv_script.write_text(
        "#!/usr/bin/env python3\n"
        "import json, sys\n"
        f"log = {str(log_path)!r}\n"
        "with open(log, 'a', encoding='utf-8') as fh:\n"
        "    fh.write(json.dumps({'tool': 'uv', 'argv': sys.argv[1:]}) + '\\n')\n"
        "if sys.argv[1:] == ['--version']:\n"
        f"    print('uv {uv_version}')\n"
        "    sys.exit(0)\n"
        "sys.exit(0)\n",
        encoding="utf-8",
    )
    uv_script.chmod(0o755)

    node_script = bin_dir / "node"
    node_script.write_text(
        "#!/usr/bin/env python3\n"
        "import sys\n"
        "if sys.argv[1:] == ['--version']:\n"
        f"    print({node_version!r})\n"
        "    sys.exit(0)\n"
        "sys.exit(0)\n",
        encoding="utf-8",
    )
    node_script.chmod(0o755)

    npm_script = bin_dir / "npm"
    npm_script.write_text(
        "#!/usr/bin/env python3\n"
        "import json, sys\n"
        f"log = {str(log_path)!r}\n"
        "with open(log, 'a', encoding='utf-8') as fh:\n"
        "    fh.write(json.dumps({'tool': 'npm', 'argv': sys.argv[1:]}) + '\\n')\n"
        "if sys.argv[1:] == ['--version']:\n"
        f"    print({npm_version!r})\n"
        "    sys.exit(0)\n"
        "sys.exit(0)\n",
        encoding="utf-8",
    )
    npm_script.chmod(0o755)
    return log_path


def _sandbox_repo(tmp_path: Path) -> Path:
    sandbox = tmp_path / "sandbox"
    sandbox.mkdir(parents=True, exist_ok=True)
    env = {
        "PATH": os.environ["PATH"],
        "HOME": str(tmp_path / "home"),
        "GIT_CONFIG_GLOBAL": "/dev/null",
        "GIT_CONFIG_NOSYSTEM": "1",
    }
    subprocess.run(
        ["git", "init", "-b", "main"], cwd=sandbox, env=env, check=True, capture_output=True
    )
    for rel in (
        ".node-version",
        ".python-version",
        "scripts/setup.sh",
        "scripts/setup-guardrail-tools.sh",
        "scripts/install-guardrails.sh",
        "scripts/install_guardrails.py",
        "scripts/guardrails.py",
        ".githooks/pre-commit",
        ".githooks/commit-msg",
        ".githooks/pre-push",
        "python/fieldkit/name_check.py",
        "python/fieldkit/local_checks.py",
        "python/fieldkit/binaries.py",
        "python/fieldkit/schemas/binaries.v1.json",
        "toolchain/font-requirements.txt",
        "toolchain/runtime.json",
        "toolchain/runtime-3.13.json",
    ):
        src = ROOT / rel
        if src.exists():
            dst = sandbox / rel
            dst.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(src, dst)
    (sandbox / "scripts/install_gitleaks.py").write_text(
        "#!/usr/bin/env python3\nprint('PASS')\n", encoding="utf-8"
    )
    (sandbox / "scripts/check_runtime.py").write_text(
        "#!/usr/bin/env python3\nprint('PASS')\n", encoding="utf-8"
    )
    return sandbox


def test_setup_preserves_stranger_git_identity_accepts_uv_range_and_includes_dev(
    tmp_path: Path,
) -> None:
    sandbox = _sandbox_repo(tmp_path)
    bin_dir = tmp_path / "bin"
    log_path = _make_fake_bin(bin_dir, uv_version="0.10.10")
    env = {
        "PATH": str(bin_dir),
        "HOME": str(tmp_path / "home"),
        "GIT_CONFIG_GLOBAL": "/dev/null",
        "GIT_CONFIG_NOSYSTEM": "1",
        "NODE_ENV": "production",
    }
    res = subprocess.run(
        ["sh", str(sandbox / "scripts/setup.sh"), "fullstack"],
        cwd=sandbox,
        env=env,
        capture_output=True,
        text=True,
    )
    assert res.returncode == 0, res.stdout + res.stderr

    local_cfg = subprocess.run(
        ["git", "-C", str(sandbox), "config", "--local", "--list"],
        env=env,
        capture_output=True,
        text=True,
        check=True,
    ).stdout.lower()
    assert "user.name=" not in local_cfg
    assert "user.email=" not in local_cfg
    assert "core.hookspath=" not in local_cfg

    calls = [json.loads(line) for line in log_path.read_text(encoding="utf-8").splitlines()]
    npm_ci = [c for c in calls if c["tool"] == "npm" and c["argv"][:1] == ["ci"]]
    assert npm_ci and "--include=dev" in npm_ci[0]["argv"]

    bad_bin = tmp_path / "bad-bin"
    _make_fake_bin(bad_bin, uv_version="0.8.4")
    bad_res = subprocess.run(
        ["sh", str(sandbox / "scripts/setup.sh"), "python"],
        cwd=sandbox,
        env={**env, "PATH": str(bad_bin)},
        capture_output=True,
        text=True,
    )
    out = bad_res.stdout + bad_res.stderr
    assert bad_res.returncode != 0 and "FAIL:" in out and "Fix:" in out and "0.8.4" in out
    assert (ROOT / "scripts/maintainer-setup.sh").is_file()


def test_no_github_actions_and_offline_security_pins_intact() -> None:
    workflows_dir = ROOT / ".github/workflows"
    assert not workflows_dir.exists() or list(workflows_dir.iterdir()) == []
    assert not (ROOT / "scripts/ci_history.py").exists()

    for rel in (
        "toolchain/gitleaks.json",
        "scripts/install_gitleaks.py",
        "toolchain/font-requirements.txt",
        "scripts/verify.sh",
    ):
        assert (ROOT / rel).is_file(), f"Missing offline security/verification file: {rel}"

    verify_sh = (ROOT / "scripts/verify.sh").read_text(encoding="utf-8")
    assert "scripts/check_workflows.py" in verify_sh
    assert "ai-finops controls --check" in verify_sh
    assert "ai-finops sample --check" in verify_sh
    assert "ai-finops verify --strict" in verify_sh
    assert "GitHub Actions" not in verify_sh
    assert ".github/workflows" not in verify_sh
