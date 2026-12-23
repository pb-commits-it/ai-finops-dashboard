"""CLI entrypoint for ai-finops."""

from __future__ import annotations

import argparse
from collections.abc import Sequence

from ai_finops import __version__


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="ai-finops",
        description="Offline FinOps ledger compiler, conservation verifier, and controls.",
    )
    parser.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    parser = build_parser()
    parser.parse_args(argv)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
