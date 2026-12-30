"""Slice 2 tests: schemas, cloud tariffs, FinOps accounting, intervals, and negative controls."""

from __future__ import annotations

from pathlib import Path

import pytest
from jsonschema import Draft202012Validator

from ai_finops.accounting import (
    DEFAULT_SCENARIO_PARAMS,
    compute_annual_projection,
    compute_api_equivalents,
    compute_finops_summary,
    generate_golden_vectors,
    validate_bucket_partition,
    validate_energy_provenance,
    verify_desk_accounting_integrity,
)
from ai_finops.canonical import SCHEMA_DIR, AccountingError, parse_strict_json
from ai_finops.cli import main
from ai_finops.controls import run_accounting_controls
from ai_finops.intervals import cluster_bootstrap_rate_ci, wilson_ci_95
from ai_finops.tariffs import load_and_verify_tariffs

ROOT = Path(__file__).resolve().parent.parent


def _qwen14b_fixture() -> dict[str, object]:
    return {
        "model_id": "Qwen3-14B",
        "ticket_count": 300,
        "prompt_tokens": 1_567_619,
        "completion_tokens": 45_505,
        "total_engine_tokens": 1_613_124,
        "model_seconds": 785.4,
        "resolved_correctly": 226,
        "would_post_unattended": 36,
        "missed_count": 2,
        "energy_recorded": [],
        "buckets": {
            "correct_reply_only": 86,
            "correct_auto_write": 82,
            "correct_held_write": 8,
            "correct_escalate": 50,
            "unnecessary_escalate": 36,
            "missed": 2,
            "wrong_held_500": 0,
            "wrong_unattended": 36,
        },
    }


def test_tariffs_schema_and_rates() -> None:
    doc, sha = load_and_verify_tariffs(ROOT / "tariffs/cloud-pricing.v1.json")
    assert len(sha) == 64
    assert doc["schema"] == "finops.tariffs.v1"
    assert doc["as_of"] == "2026-12-21"
    ids = [t["id"] for t in doc["tariffs"]]
    assert ids == [
        "open-nemo",
        "open-8b",
        "open-qwen14b",
        "open-70b",
        "hosted-large",
        "frontier-max",
    ]


def test_qwen14b_exact_cent_and_energy_accounting() -> None:
    q14 = _qwen14b_fixture()
    validate_bucket_partition(
        q14["buckets"],  # type: ignore[arg-type]
        denominator=300,
        resolved_correctly=226,
        would_post_unattended=36,
        missed_count=2,
    )
    validate_energy_provenance([], "scenario_parameter")
    with pytest.raises(AccountingError):
        validate_energy_provenance([], "measured")

    ungated = compute_finops_summary(q14, DEFAULT_SCENARIO_PARAMS, gate_under_500=False)
    gated = compute_finops_summary(q14, DEFAULT_SCENARIO_PARAMS, gate_under_500=True)

    assert ungated["batch_wh"] == 54.54
    assert ungated["inference_usd"] == 0.0338
    assert ungated["net_desk_usd"] == 2769.63
    assert ungated["loaded_per_resolved_usd"] == 12.26

    assert gated["net_desk_usd"] == 676.23
    assert gated["desk_per_attempt_usd"] == 2.25
    assert gated["loaded_per_resolved_usd"] == 2.99
    assert gated["savings_vs_human_usd"] == 763.77
    assert gated["savings_vs_human_pct"] == 53.0

    verify_desk_accounting_integrity(q14, DEFAULT_SCENARIO_PARAMS, gated)

    tariffs_doc, _ = load_and_verify_tariffs(ROOT / "tariffs/cloud-pricing.v1.json")
    eqs = compute_api_equivalents(1_567_619, 45_505, 300, 226, tariffs_doc["tariffs"])
    assert eqs["open-qwen14b"]["batch_usd"] == 0.1990
    assert eqs["frontier-max"]["batch_usd"] == 3.4083

    ann = compute_annual_projection(
        q14,
        {**DEFAULT_SCENARIO_PARAMS, "gate_under_500": True},
        tariffs_doc["tariffs"][2],
    )
    assert round(ann["annual_human_only_usd"]) == 175200
    assert round(ann["annual_net_desk_usd"]) == 82275


def test_negative_controls_and_cli_gate() -> None:
    receipt = run_accounting_controls(ROOT / "tariffs/cloud-pricing.v1.json")
    assert receipt["all_passed"] is True
    assert len(receipt["negative_controls"]) == 6
    assert all(c["rejected_as_expected"] for c in receipt["negative_controls"])
    assert main(["controls", "--check"]) == 0


def test_intervals_and_golden_vector_generation() -> None:
    lo, hi = wilson_ci_95(226, 300)
    assert 0.70 < lo < 0.71
    assert 0.79 < hi < 0.81
    clusters = [(f"c-{i}", 1 if i < 226 else 0, 1) for i in range(300)]
    b_lo, b_hi = cluster_bootstrap_rate_ci(clusters, resamples=2000, seed=9)
    assert 0.69 < b_lo < b_hi < 0.82

    tariffs_doc, _ = load_and_verify_tariffs(ROOT / "tariffs/cloud-pricing.v1.json")
    vectors = generate_golden_vectors([_qwen14b_fixture()], tariffs_doc["tariffs"], count=50)
    assert len(vectors) == 50


def test_all_json_schemas_validate_offline() -> None:
    schema_paths = sorted(SCHEMA_DIR.glob("*.json"))
    assert len(schema_paths) == 4
    for schema_path in schema_paths:
        schema_doc = parse_strict_json(schema_path.read_bytes())
        Draft202012Validator.check_schema(schema_doc)
        assert isinstance(schema_doc.get("$id"), str)
        assert schema_doc["$id"].startswith("https://field.drbee.me/schemas/")
