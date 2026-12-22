"""CLI entrypoint for ai-finops."""

from __future__ import annotations

import argparse
import json
import sys
import tempfile
from collections.abc import Sequence
from pathlib import Path

from fieldkit.common import InvalidArtifact

from ai_finops import __version__
from ai_finops.canonical import AccountingError, parse_strict_json
from ai_finops.compile import write_compiled_artifacts
from ai_finops.controls import run_accounting_controls
from ai_finops.sample_gen import generate_sample_pack, verify_sample_pack_tree
from ai_finops.verify import verify_all

DEFAULT_ROOT = Path(__file__).resolve().parent.parent.parent


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="ai-finops",
        description="Offline FinOps ledger compiler, conservation verifier, and controls.",
    )
    parser.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    sub = parser.add_subparsers(dest="command")

    p_comp = sub.add_parser(
        "compile",
        help="Compile verified Project 10 and sample bundles into finops.ledger.v1 projections.",
    )
    p_comp.add_argument(
        "--srh-root",
        type=Path,
        required=True,
        help="Path to shadow-replay-harness repository root containing bundles/.",
    )
    p_comp.add_argument("--repo-root", type=Path, default=DEFAULT_ROOT)

    p_ver = sub.add_parser(
        "verify",
        help="Re-verify digests, token/time conservation, 8-bucket partition, and golden parity.",
    )
    p_ver.add_argument(
        "--ledger",
        type=Path,
        default=DEFAULT_ROOT / "projections/srh-run2.finops.v1.json",
    )
    p_ver.add_argument(
        "--receipt",
        type=Path,
        default=DEFAULT_ROOT / "projections/srh-run2.receipt.v1.json",
    )
    p_ver.add_argument(
        "--tariffs",
        type=Path,
        default=DEFAULT_ROOT / "tariffs/cloud-pricing.v1.json",
    )
    p_ver.add_argument(
        "--sources",
        type=Path,
        default=DEFAULT_ROOT / "sources/p10-bundles.v1.json",
    )
    p_ver.add_argument(
        "--samples",
        type=Path,
        default=DEFAULT_ROOT / "samples/finops-sample-v1",
    )
    p_ver.add_argument(
        "--golden",
        type=Path,
        default=DEFAULT_ROOT / "projections/golden-vectors.v1.json",
    )
    p_ver.add_argument("--upstream-srh-root", type=Path, default=None)
    p_ver.add_argument("--strict", action="store_true")

    p_ctrl = sub.add_parser(
        "controls",
        help="Run positive synthetic reference desks and negative accounting controls.",
    )
    p_ctrl.add_argument(
        "--tariffs",
        type=Path,
        default=DEFAULT_ROOT / "tariffs/cloud-pricing.v1.json",
    )
    p_ctrl.add_argument("--check", action="store_true")

    p_smp = sub.add_parser(
        "sample",
        help="Generate or verify the deterministic 24-ticket field.example-run.v1 sample pack.",
    )
    p_smp.add_argument(
        "--output",
        type=Path,
        default=DEFAULT_ROOT / "samples/finops-sample-v1",
    )
    p_smp.add_argument("--check", action="store_true")
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    parser = build_parser()
    ns = parser.parse_args(argv)
    try:
        if ns.command == "compile":
            out = write_compiled_artifacts(repo_root=ns.repo_root, srh_root=ns.srh_root)
            print(json.dumps(out, indent=2))
            return 0
        if ns.command == "verify":
            res = verify_all(
                ledger_path=ns.ledger,
                receipt_path=ns.receipt,
                tariffs_path=ns.tariffs,
                sources_path=ns.sources,
                sample_dir=ns.samples,
                golden_path=ns.golden,
                upstream_srh_root=ns.upstream_srh_root,
            )
            print(json.dumps(res, indent=2))
            return 0
        if ns.command == "controls":
            receipt = run_accounting_controls(ns.tariffs)
            print(json.dumps(receipt, indent=2))
            return 0 if receipt["all_passed"] else 1
        if ns.command == "sample":
            if ns.check:
                committed = verify_sample_pack_tree(ns.output)
                with tempfile.TemporaryDirectory() as tmp:
                    regen = generate_sample_pack(Path(tmp) / "sample")
                if parse_strict_json(json.dumps(regen)) != committed:
                    raise AccountingError("Committed sample pack differs from regeneration")
                print(json.dumps({"status": "OK", "pack_id": committed["pack_id"]}, indent=2))
                return 0
            idx = generate_sample_pack(ns.output)
            print(json.dumps({"status": "WROTE", "pack_id": idx["pack_id"]}, indent=2))
            return 0
        return 0
    except (AccountingError, InvalidArtifact) as exc:
        print(f"FAIL: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
