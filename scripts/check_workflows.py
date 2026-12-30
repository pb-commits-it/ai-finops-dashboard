#!/usr/bin/env python3
"""Fail-closed policy guard enforcing zero GitHub Actions workflows."""

from __future__ import annotations

import argparse
from pathlib import Path


def check_with_reason(root: Path) -> tuple[bool, str]:
    root = root.resolve()
    github_dir = root / ".github"
    if github_dir.is_symlink():
        return (
            False,
            ".github must not be a symlink. "
            "Fix: remove .github; this repository uses offline local verification "
            "via ./scripts/verify.sh.",
        )

    workflows_dir = github_dir / "workflows"
    if workflows_dir.is_symlink():
        return (
            False,
            ".github/workflows must not exist (found symlink). "
            "Fix: remove .github/workflows; this repository uses offline local verification "
            "via ./scripts/verify.sh.",
        )
    if not workflows_dir.exists():
        return True, ""
    if not workflows_dir.is_dir():
        return (
            False,
            ".github/workflows must not exist (found non-directory entry). "
            "Fix: remove .github/workflows; this repository uses offline local verification "
            "via ./scripts/verify.sh.",
        )

    entries = sorted(workflows_dir.iterdir(), key=lambda entry: entry.name)
    if entries:
        names = ", ".join(entry.name for entry in entries)
        return (
            False,
            f"GitHub Actions workflows are prohibited under .github/workflows (found: {names}). "
            "Fix: remove all files, subdirectories, and symlinks under .github/workflows "
            "and run ./scripts/verify.sh for offline verification.",
        )
    return True, ""


def check(root: Path) -> bool:
    ok, _ = check_with_reason(root)
    return ok


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("root", nargs="?", type=Path, default=Path("."))
    args = parser.parse_args()
    ok, reason = check_with_reason(args.root)
    print("PASS" if ok else f"FAIL: {reason}")
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
