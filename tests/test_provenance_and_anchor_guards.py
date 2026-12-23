"""Regression tests for fallback provenance locks, source anchors, and decorrelated vectors."""

from __future__ import annotations

import copy
from pathlib import Path

import pytest

from ai_finops.canonical import AccountingError, parse_strict_json, pretty_json_bytes
from ai_finops.compile import build_receipt
from ai_finops.controls import run_accounting_controls
from ai_finops.sse_bundle import (
    RECORDED_CATEGORY_ORDER,
    aggregate_tickets_ledger,
    parse_sse_usage_bytes,
)
from ai_finops.verify import verify_all

ROOT = Path(__file__).resolve().parent.parent
LEDGER_PATH = ROOT / "projections/srh-run2.finops.v1.json"
GOLDEN_PATH = ROOT / "projections/golden-vectors.v1.json"
TARIFFS_PATH = ROOT / "tariffs/cloud-pricing.v1.json"
SOURCES_PATH = ROOT / "sources/p10-bundles.v1.json"


def test_s2_golden_vectors_decorrelated_coverage() -> None:
    gv = parse_strict_json(GOLDEN_PATH.read_bytes())
    vectors = gv["vectors"]
    assert len(vectors) == 50
    triples = {
        (v["model_id"], v["tariff_id"], bool(v["params"]["gate_under_500"])) for v in vectors
    }
    assert len(triples) >= 30
    review_mins = {float(v["params"]["approval_review_minutes"]) for v in vectors}
    op_days = {int(v["params"]["operating_days_per_year"]) for v in vectors}
    assert len(review_mins) >= 4
    assert len(op_days) >= 3


def test_s3_offline_verify_rejects_consistent_step_drop_against_pinned_sources(
    tmp_path: Path,
) -> None:
    tariffs = parse_strict_json(TARIFFS_PATH.read_bytes())["tariffs"]
    ledger = parse_strict_json(LEDGER_PATH.read_bytes())
    tampered = copy.deepcopy(ledger)
    m2 = tampered["models"][2]  # Qwen3-14B
    tk0 = m2["tickets_ledger"][0]
    assert len(tk0["steps"]) >= 2
    dropped = tk0["steps"].pop()
    new_exact_sec = round((int(m2["total_step_ns"]) - int(dropped["ns"])) / 1e9, 4)

    # Recompute every internal field/category/interval/finops summary consistently!
    rebuilt_m2 = aggregate_tickets_ledger(
        model_id=m2["model_id"],
        manifest_sha256=m2["manifest_sha256"],
        recorded_at=m2["recorded_at"],
        quantization=m2["quantization"],
        engine_build=m2["engine_build"],
        context_limit=m2["context_limit"],
        output_limit=m2["output_limit"],
        peak_vram_mib=m2["peak_vram_mib"],
        peak_vram_bytes=m2["peak_vram_bytes"],
        wall_seconds=m2["wall_seconds"],
        model_seconds_exact=new_exact_sec,
        overhead_seconds=m2["overhead_seconds"],
        energy_recorded=m2["energy_recorded"],
        tickets_ledger=m2["tickets_ledger"],
        category_order=RECORDED_CATEGORY_ORDER,
        tariffs=tariffs,
    )
    tampered["models"][2] = rebuilt_m2

    t_ledger_path = tmp_path / "srh-run2.finops.v1.json"
    t_receipt_path = tmp_path / "srh-run2.receipt.v1.json"
    l_bytes = pretty_json_bytes(tampered)
    r_doc = build_receipt(tampered, l_bytes, "projections/srh-run2.finops.v1.json")
    t_ledger_path.write_bytes(l_bytes)
    t_receipt_path.write_bytes(pretty_json_bytes(r_doc))

    with pytest.raises(AccountingError, match=r"sources|anchor"):
        verify_all(
            ledger_path=t_ledger_path,
            receipt_path=t_receipt_path,
            tariffs_path=TARIFFS_PATH,
            sources_path=SOURCES_PATH,
            sample_dir=ROOT / "samples/finops-sample-v1",
            golden_path=GOLDEN_PATH,
        )

    ctrl = run_accounting_controls(TARIFFS_PATH)
    neg_ids = {c["id"] for c in ctrl["negative_controls"]}
    assert "consistent_step_token_drop" in neg_ids


def test_n1_n3_sample_hardware_label_and_strict_sse_usage_keys() -> None:
    smp = parse_strict_json((ROOT / "samples/finops-sample-v1/finops.ledger.v1.json").read_bytes())
    assert smp["hardware"] == "synthetic sample timing (no hardware run)"

    bad_sse = b'data: {"usage":{"total_tokens":0}}\n\ndata: [DONE]\n'
    with pytest.raises(AccountingError, match="usage"):
        parse_sse_usage_bytes(bad_sse, "bodies/bad.sse")
