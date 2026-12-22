"""CLI entrypoint for ai-finops."""

from __future__ import annotations

import argparse
import json
import sys
from collections.abc import Sequence
from pathlib import Path

from ai_finops import __version__
from ai_finops.canonical import AccountingError
from ai_finops.controls import run_accounting_controls

DEFAULT_ROOT = Path(__file__).resolve().parent.parent.parent


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="ai-finops",
        description="Offline FinOps ledger compiler, conservation verifier, and controls.",
    )
    parser.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    sub = parser.add_subparsers(dest="command")

    p_ctrl = sub.add_parser(
        "controls",
        help="Run positive synthetic reference desks and negative accounting controls.",
    )
    p_ctrl.add_argument(
        "--tariffs",
        type=Path,
        default=DEFAULT_ROOT / "tariffs/cloud-pricing.v1.json",
        help="Path to tariffs/cloud-pricing.v1.json",
    )
    p_ctrl.add_argument(
        "--check",
        action="store_true",
        help="Exit 0 only when all positive and negative accounting controls pass.",
    )
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    parser = build_parser()
    ns = parser.parse_args(argv)
    try:
        if ns.command == "controls":
            receipt = run_accounting_controls(ns.tariffs)
            print(json.dumps(receipt, indent=2))
            return 0 if receipt["all_passed"] else 1
        return 0
    except AccountingError as exc:
        print(f"FAIL: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
