"""Positive synthetic reference desks and mandatory negative accounting controls."""

from __future__ import annotations

import copy
from pathlib import Path
from typing import Any

from ai_finops.accounting import (
    DEFAULT_SCENARIO_PARAMS,
    compute_finops_summary,
    validate_energy_provenance,
    verify_desk_accounting_integrity,
    verify_source_anchor,
)
from ai_finops.canonical import AccountingError
from ai_finops.tariffs import load_and_verify_tariffs, validate_tariffs_doc


def _reference_model() -> dict[str, Any]:
    return {
        "model_id": "control-ref-14b",
        "ticket_count": 300,
        "prompt_tokens": 1_500_000,
        "completion_tokens": 50_000,
        "total_engine_tokens": 1_550_000,
        "step1_prompt_tokens": 400_000,
        "loop_prompt_tokens": 1_100_000,
        "model_seconds": 720.0,
        "resolved_correctly": 220,
        "would_post_unattended": 30,
        "missed_count": 10,
        "energy_recorded": [],
        "buckets": {
            "correct_reply_only": 90,
            "correct_auto_write": 70,
            "correct_held_write": 10,
            "correct_escalate": 50,
            "unnecessary_escalate": 30,
            "missed": 10,
            "wrong_held_500": 10,
            "wrong_unattended": 30,
        },
    }


def _run_positive_controls() -> list[dict[str, Any]]:
    results: list[dict[str, Any]] = []
    # 1. Zero-error autonomous read-only desk: 300 reply-only -> labor $0.00, wrong $0.00
    zero_err: dict[str, Any] = {
        "model_id": "control-zero-error",
        "ticket_count": 300,
        "prompt_tokens": 300_000,
        "completion_tokens": 30_000,
        "total_engine_tokens": 330_000,
        "step1_prompt_tokens": 300_000,
        "loop_prompt_tokens": 0,
        "model_seconds": 360.0,
        "resolved_correctly": 300,
        "would_post_unattended": 0,
        "missed_count": 0,
        "energy_recorded": [],
        "buckets": {
            "correct_reply_only": 300,
            "correct_auto_write": 0,
            "correct_held_write": 0,
            "correct_escalate": 0,
            "unnecessary_escalate": 0,
            "missed": 0,
            "wrong_held_500": 0,
            "wrong_unattended": 0,
        },
    }
    s_zero = compute_finops_summary(zero_err, DEFAULT_SCENARIO_PARAMS, gate_under_500=False)
    if s_zero["human_labor_usd"] != 0.0 or s_zero["wrong_remediation_usd"] != 0.0:
        raise AccountingError("Positive control zero_error_auto failed")
    verify_desk_accounting_integrity(zero_err, DEFAULT_SCENARIO_PARAMS, s_zero)
    results.append(
        {"id": "zero_error_auto", "net_desk_usd": s_zero["net_desk_usd"], "passed": True}
    )

    # 2. Always-escalate desk: 300 handles -> human labor == $1,440.00 exactly
    all_esc = copy.deepcopy(zero_err)
    all_esc["model_id"] = "control-all-escalate"
    all_esc["resolved_correctly"] = 100
    all_esc["buckets"]["correct_reply_only"] = 0
    all_esc["buckets"]["correct_escalate"] = 100
    all_esc["buckets"]["unnecessary_escalate"] = 200
    s_esc = compute_finops_summary(all_esc, DEFAULT_SCENARIO_PARAMS, gate_under_500=False)
    if s_esc["human_labor_usd"] != 1440.00:
        raise AccountingError("Positive control all_escalate failed")
    verify_desk_accounting_integrity(all_esc, DEFAULT_SCENARIO_PARAMS, s_esc)
    results.append({"id": "all_escalate", "net_desk_usd": s_esc["net_desk_usd"], "passed": True})

    # 3. Reference mixed desk gated vs ungated
    ref = _reference_model()
    s_ungated = compute_finops_summary(ref, DEFAULT_SCENARIO_PARAMS, gate_under_500=False)
    s_gated = compute_finops_summary(ref, DEFAULT_SCENARIO_PARAMS, gate_under_500=True)
    if (
        s_gated["unattended_wrong_count"] != 0
        or s_gated["net_desk_usd"] >= s_ungated["net_desk_usd"]
    ):
        raise AccountingError("Positive control write_gate_delta failed")
    verify_desk_accounting_integrity(ref, DEFAULT_SCENARIO_PARAMS, s_gated)
    results.append(
        {"id": "write_gate_delta", "net_desk_usd": s_gated["net_desk_usd"], "passed": True}
    )
    return results


def _expect_rejection(control_id: str, fn: Any) -> dict[str, Any]:
    try:
        fn()
    except AccountingError as exc:
        return {"id": control_id, "rejected_as_expected": True, "reason": str(exc)}
    raise AccountingError(f"Negative control {control_id!r} DID NOT FAIL as required!")


def run_accounting_controls(tariffs_path: Path) -> dict[str, Any]:
    tariffs_doc, tariffs_sha = load_and_verify_tariffs(tariffs_path)
    positives = _run_positive_controls()
    base = _reference_model()
    valid_gated = compute_finops_summary(base, DEFAULT_SCENARIO_PARAMS, gate_under_500=True)
    valid_ungated = compute_finops_summary(base, DEFAULT_SCENARIO_PARAMS, gate_under_500=False)

    # Negative Control 1: Dropped tool-loop retry tokens (step 2+ tokens omitted from prompt sum)
    def _nc_dropped_retry() -> None:
        tampered = copy.deepcopy(base)
        tampered["loop_prompt_tokens"] = 950_000  # 150k retry tokens silently dropped
        verify_desk_accounting_integrity(tampered, DEFAULT_SCENARIO_PARAMS, valid_gated)

    # Negative Control 2: Uncounted human-escalation / missed-ticket minutes
    def _nc_uncounted_escalation() -> None:
        tampered_summary = copy.deepcopy(valid_gated)
        # Subtract 40 tickets (30 unnecessary_escalate + 10 missed) * $4.80 = $192.00
        tampered_summary["human_handle_count"] -= 40
        tampered_summary["human_labor_usd"] = round(tampered_summary["human_labor_usd"] - 192.0, 2)
        tampered_summary["net_desk_usd"] = round(tampered_summary["net_desk_usd"] - 192.0, 2)
        verify_desk_accounting_integrity(base, DEFAULT_SCENARIO_PARAMS, tampered_summary)

    # Negative Control 3: Silent cent rounding / truncation on net_desk_usd
    def _nc_silent_cent_rounding() -> None:
        tampered_summary = copy.deepcopy(valid_ungated)
        # Truncate cents on net_desk_usd (e.g. $2,439.03 -> $2,439.00)
        tampered_summary["net_desk_usd"] = float(int(tampered_summary["net_desk_usd"]))
        verify_desk_accounting_integrity(base, DEFAULT_SCENARIO_PARAMS, tampered_summary)

    # Negative Control 4: Fabricated 'measured' energy provenance when payload.energy == []
    def _nc_fabricated_energy() -> None:
        validate_energy_provenance([], "measured")

    # Negative Control 5: Tampered tariff digest or unlabelled cloud accuracy claim
    def _nc_tampered_tariff() -> None:
        bad_doc = copy.deepcopy(tariffs_doc)
        bad_doc["tariffs"][0]["counterfactual_kind"] = "measured_cloud_accuracy"
        validate_tariffs_doc(bad_doc)

    # Negative Control 6: Consistent step/token drop rewritten across ledger fields
    def _nc_consistent_step_drop() -> None:
        anchor = {
            "model_id": "control-ref-14b",
            "manifest_sha256": "a" * 64,
            "requests_count": 900,
            "prompt_tokens": 1_500_000,
            "completion_tokens": 50_000,
            "engine_tokens": 1_550_000,
            "model_seconds": 720.0,
            "resolved_correctly": 220,
            "would_post_unattended": 30,
            "missed_count": 10,
        }
        dropped_consistent = {
            **base,
            "manifest_sha256": "a" * 64,
            "requests_count": 899,
            "loop_prompt_tokens": 1_095_000,
            "prompt_tokens": 1_495_000,
            "completion_tokens": 49_900,
            "total_engine_tokens": 1_544_900,
            "model_seconds_exact": 719.2,
            "model_seconds": 719.2,
        }
        # Internally consistent (passes verify_desk_accounting_integrity), caught by source anchor!
        recomputed_gated = compute_finops_summary(
            dropped_consistent, DEFAULT_SCENARIO_PARAMS, gate_under_500=True
        )
        verify_desk_accounting_integrity(
            dropped_consistent, DEFAULT_SCENARIO_PARAMS, recomputed_gated
        )
        verify_source_anchor(dropped_consistent, anchor)

    negatives = [
        _expect_rejection("dropped_retry_tokens", _nc_dropped_retry),
        _expect_rejection("consistent_step_token_drop", _nc_consistent_step_drop),
        _expect_rejection("uncounted_escalation_minutes", _nc_uncounted_escalation),
        _expect_rejection("silent_cent_rounding", _nc_silent_cent_rounding),
        _expect_rejection("fabricated_measured_energy", _nc_fabricated_energy),
        _expect_rejection("tampered_tariff_counterfactual", _nc_tampered_tariff),
    ]
    return {
        "schema": "finops.controls-receipt.v1",
        "tariffs_sha256": tariffs_sha,
        "positive_controls": positives,
        "negative_controls": negatives,
        "all_passed": True,
    }
