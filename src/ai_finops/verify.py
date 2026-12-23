"""Offline conservation, provenance, receipt, and golden-parity verifier (ai-finops verify)."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Any

from ai_finops.accounting import (
    DEFAULT_SCENARIO_PARAMS,
    compute_annual_projection,
    compute_finops_summary,
    validate_energy_provenance,
    verify_desk_accounting_integrity,
    verify_source_anchor,
)
from ai_finops.canonical import AccountingError, parse_strict_json, sha256_hex, validate_schema
from ai_finops.compile import compile_recorded_ledger, compile_sample_ledger
from ai_finops.sample_specs import SAMPLE_CATEGORIES
from ai_finops.sse_bundle import RECORDED_CATEGORY_ORDER, aggregate_tickets_ledger
from ai_finops.tariffs import load_and_verify_tariffs


def verify_ledger_document(
    ledger_doc: Mapping[str, Any],
    tariffs: Sequence[Mapping[str, Any]],
) -> dict[str, int]:
    validate_schema(ledger_doc, "finops.ledger.v1.json")
    energy_prov = str(ledger_doc["provenance_contract"]["energy_provenance"])
    cat_order = (
        RECORDED_CATEGORY_ORDER
        if ledger_doc["ledger_kind"] == "recorded_projection"
        else [(k, n, r) for k, n, r, _cnt in SAMPLE_CATEGORIES]
    )

    total_sse = 0
    total_tokens = 0
    for model in ledger_doc["models"]:
        validate_energy_provenance(model["energy_recorded"], energy_prov)
        recomputed = aggregate_tickets_ledger(
            model_id=str(model["model_id"]),
            manifest_sha256=str(model["manifest_sha256"]),
            recorded_at=model["recorded_at"],
            quantization=model["quantization"],
            engine_build=str(model["engine_build"]),
            context_limit=model["context_limit"],
            output_limit=model["output_limit"],
            peak_vram_mib=model["peak_vram_mib"],
            peak_vram_bytes=model["peak_vram_bytes"],
            wall_seconds=float(model["wall_seconds"]),
            model_seconds_exact=float(model["model_seconds_exact"]),
            overhead_seconds=float(model["overhead_seconds"]),
            energy_recorded=list(model["energy_recorded"]),
            tickets_ledger=model["tickets_ledger"],
            category_order=cat_order,
            tariffs=tariffs,
        )
        for key, exp_val in recomputed.items():
            if key == "tickets_ledger":
                continue
            if model.get(key) != exp_val:
                raise AccountingError(
                    f"Ledger recomputation mismatch on {model['model_id']}[{key}]: "
                    f"expected token/duration/bucket/cent value {exp_val!r}, got {model.get(key)!r}"
                )
        verify_desk_accounting_integrity(model, DEFAULT_SCENARIO_PARAMS, model["finops_policy_v1"])
        verify_desk_accounting_integrity(
            model, DEFAULT_SCENARIO_PARAMS, model["finops_gated_writes"]
        )
        total_sse += int(model["requests_count"])
        total_tokens += int(model["total_engine_tokens"])

    return {"total_sse_bodies": total_sse, "total_tokens": total_tokens}


def _verify_receipt_binding(
    ledger_path: Path, receipt_path: Path, tariffs_sha: str
) -> dict[str, Any]:
    if not ledger_path.is_file() or not receipt_path.is_file():
        raise AccountingError(f"Missing ledger or receipt: {ledger_path} / {receipt_path}")
    l_bytes = ledger_path.read_bytes()
    receipt = parse_strict_json(receipt_path.read_bytes())
    validate_schema(receipt, "finops.projection-receipt.v1.json")
    if int(receipt["ledger_bytes"]) != len(l_bytes):
        raise AccountingError("Ledger byte length disagrees with receipt")
    if str(receipt["ledger_sha256"]) != sha256_hex(l_bytes):
        raise AccountingError("Ledger SHA-256 disagrees with receipt")
    if str(receipt["tariffs_sha256"]) != tariffs_sha:
        raise AccountingError("Receipt tariffs_sha256 disagrees with tariffs file")
    ledger_doc = parse_strict_json(l_bytes)
    if not isinstance(ledger_doc, dict):
        raise AccountingError("Ledger root must be an object")
    if str(ledger_doc.get("tariffs_sha256")) != tariffs_sha:
        raise AccountingError("Ledger tariffs_sha256 disagrees with tariffs file")
    return ledger_doc


def _verify_golden_vectors(golden_path: Path, tariffs: Sequence[Mapping[str, Any]]) -> int:
    if not golden_path.is_file():
        raise AccountingError(f"Missing golden vectors file: {golden_path}")
    gv = parse_strict_json(golden_path.read_bytes())
    if not isinstance(gv, dict) or gv.get("schema") != "finops.golden-vectors.v1":
        raise AccountingError("Invalid golden-vectors schema")
    tariffs_by_id = {str(t["id"]): t for t in tariffs}
    vectors = gv.get("vectors", [])
    if len(vectors) < 50:
        raise AccountingError(f"Expected >= 50 golden vectors, got {len(vectors)}")
    for vec in vectors:
        m_in = vec["model_input"]
        params = vec["params"]
        gate = bool(params.get("gate_under_500", False))
        tf = tariffs_by_id[str(vec["tariff_id"])]
        exp_batch = compute_finops_summary(m_in, params, gate_under_500=gate)
        exp_ann = compute_annual_projection(m_in, params, tf)
        if exp_batch != vec["expected_batch"] or exp_ann != vec["expected_annual"]:
            raise AccountingError(f"Golden vector parity mismatch on {vec['id']}")
    return len(vectors)


def verify_all(
    *,
    ledger_path: Path,
    receipt_path: Path,
    tariffs_path: Path,
    sources_path: Path,
    sample_dir: Path,
    golden_path: Path,
    upstream_srh_root: Path | None = None,
) -> dict[str, Any]:
    sources_doc = parse_strict_json(sources_path.read_bytes())
    validate_schema(sources_doc, "finops.sources.v1.json")
    tariffs_doc, tariffs_sha = load_and_verify_tariffs(tariffs_path)
    tariffs_list = tariffs_doc["tariffs"]

    rec_ledger = _verify_receipt_binding(ledger_path, receipt_path, tariffs_sha)
    rec_stats = verify_ledger_document(rec_ledger, tariffs_list)

    pinned_bundles = sources_doc["subject_bundles"]
    pinned_shas = [str(s["manifest_sha256"]) for s in pinned_bundles]
    ledger_shas = [str(m["manifest_sha256"]) for m in rec_ledger["models"]]
    if ledger_shas != pinned_shas:
        raise AccountingError(f"Ledger model SHAs {ledger_shas} != pinned sources {pinned_shas}")
    for model_entry, src_anchor in zip(rec_ledger["models"], pinned_bundles, strict=True):
        verify_source_anchor(model_entry, src_anchor)

    smp_ledger_path = sample_dir / "finops.ledger.v1.json"
    smp_receipt_path = sample_dir / "finops.receipt.v1.json"
    committed_smp = _verify_receipt_binding(smp_ledger_path, smp_receipt_path, tariffs_sha)
    smp_stats = verify_ledger_document(committed_smp, tariffs_list)
    recompiled_smp = compile_sample_ledger(sample_dir=sample_dir, tariffs_path=tariffs_path)
    if recompiled_smp != committed_smp:
        raise AccountingError("Committed sample FinOps ledger differs from live compilation")

    if upstream_srh_root is not None:
        recompiled_rec = compile_recorded_ledger(
            srh_root=upstream_srh_root,
            sources_path=sources_path,
            tariffs_path=tariffs_path,
        )
        if recompiled_rec != rec_ledger:
            raise AccountingError("Committed recorded FinOps ledger differs from upstream bundles")

    gv_count = _verify_golden_vectors(golden_path, tariffs_list)
    return {
        "status": "OK",
        "method": "finops.method.v1",
        "recorded_ledger_sha256": sha256_hex(ledger_path.read_bytes()),
        "recorded_total_sse_bodies": rec_stats["total_sse_bodies"],
        "recorded_total_tokens": rec_stats["total_tokens"],
        "sample_total_sse_bodies": smp_stats["total_sse_bodies"],
        "golden_vectors_verified": gv_count,
        "upstream_bundles_checked": upstream_srh_root is not None,
    }
