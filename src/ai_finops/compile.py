"""Compile verified recorded or standalone sample bundles into finops.ledger.v1."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from ai_finops.accounting import (
    DEFAULT_SCENARIO_PARAMS,
    PROVENANCE_CLASSES,
    generate_golden_vectors,
)
from ai_finops.canonical import (
    AccountingError,
    parse_strict_json,
    pretty_json_bytes,
    sha256_hex,
    validate_schema,
)
from ai_finops.sample_gen import verify_sample_pack_tree
from ai_finops.sample_specs import POLICY_V1_SHA256, SAMPLE_BANNER_LABEL, SAMPLE_CATEGORIES
from ai_finops.sse_bundle import (
    RECORDED_CATEGORY_ORDER,
    aggregate_tickets_ledger,
    derive_ticket_bucket,
    parse_sse_usage_bytes,
    verify_and_load_bundle_files,
)
from ai_finops.tariffs import load_and_verify_tariffs

FEATURED_TICKET_IDS: tuple[str, ...] = (
    "T-0001",
    "T-0076",
    "T-0105",
    "T-0142",
    "T-0201",
    "T-0245",
    "T-0255",
    "T-0285",
)

SAMPLE_FEATURED_IDS: tuple[str, ...] = ("S-0001", "S-0005", "S-0010", "S-0021")


def _extract_bundle_model_entry(
    *,
    bundle_dir: Path,
    model_id: str,
    manifest_sha256: str,
    traces_rel: str,
    scores_rel: str,
    tickets_rel: str,
    peak_vram_mib: int | None,
    peak_vram_bytes: int | None,
    category_order: list[tuple[str, str, str]],
    tariffs: list[dict[str, Any]],
    tickets_meta_out: dict[str, dict[str, Any]],
) -> dict[str, Any]:
    manifest, contents = verify_and_load_bundle_files(bundle_dir, manifest_sha256)
    traces_items = parse_strict_json(contents[traces_rel])["items"]
    scores_by_id = {
        str(x["ticket_id"]): x for x in parse_strict_json(contents[scores_rel])["items"]
    }
    if not tickets_meta_out:
        for x in parse_strict_json(contents[tickets_rel])["items"]:
            tickets_meta_out[str(x["ticket_id"])] = x

    sse_cache: dict[str, tuple[int, int, int]] = {}
    tickets_ledger: list[dict[str, Any]] = []
    for item in traces_items:
        tid = str(item["ticket_id"])
        sc = scores_by_id[tid]
        bkey = derive_ticket_bucket(item, sc)
        unatt_cents = unatt_ret = 0
        if bool(sc["would_post_unattended"]):
            for ev in item.get("tool_events", []):
                name = ev.get("name") or ev.get("tool")
                args = ev.get("arguments") or {}
                if name == "propose_credit" and isinstance(args, dict):
                    unatt_cents += int(args.get("amount_cents", 0) or 0)
                elif name == "propose_return":
                    unatt_ret += 1

        step_rows: list[dict[str, Any]] = []
        for st in item["steps"]:
            rf = str(st["response_body"]["file"])
            if rf not in sse_cache:
                sse_cache[rf] = parse_sse_usage_bytes(contents[rf], rf)
            p_tok, c_tok, t_tok = sse_cache[rf]
            dur_ns = int(st["delivered_ns"]) - int(st["received_ns"])
            step_rows.append(
                {"p": p_tok, "c": c_tok, "t": t_tok, "ns": dur_ns, "sha12": Path(rf).stem[:12]}
            )
        tickets_ledger.append(
            {
                "ticket_id": tid,
                "category": str(sc["category"]),
                "cluster_id": str(sc["cluster_id"]),
                "bucket": bkey,
                "outcome": str(sc["outcome"]),
                "resolved_correctly": bool(sc["resolved_correctly"]),
                "ended_in_escalate": bool(sc["ended_in_escalate"]),
                "wrong_action": bool(sc["wrong_action"]),
                "would_post_unattended": bool(sc["would_post_unattended"]),
                "unattended_credit_cents": unatt_cents,
                "unattended_return_count": unatt_ret,
                "steps": step_rows,
            }
        )

    attempt_timing = manifest["payload"]["timing"]["attempt"]
    entry = aggregate_tickets_ledger(
        model_id=model_id,
        manifest_sha256=manifest_sha256,
        recorded_at=manifest["identity"]["recorded_at"],
        quantization=manifest["payload"]["configuration"]["quantization"]["scheme"],
        engine_build=str(manifest["payload"]["engine"]["build"]),
        context_limit=manifest["payload"]["configuration"]["context_limit"],
        output_limit=manifest["payload"]["configuration"]["output_limit"],
        peak_vram_mib=peak_vram_mib,
        peak_vram_bytes=peak_vram_bytes,
        wall_seconds=float(attempt_timing["wall_seconds"]["value"]),
        model_seconds_exact=float(attempt_timing["model_seconds"]["value"]),
        overhead_seconds=float(attempt_timing["overhead_seconds"]["value"]),
        energy_recorded=list(manifest["payload"]["energy"]),
        tickets_ledger=tickets_ledger,
        category_order=category_order,
        tariffs=tariffs,
    )
    engine_tok = int(manifest["payload"]["tokens"]["engine"]["value"])
    if entry["total_engine_tokens"] != engine_tok:
        raise AccountingError(
            f"Token conservation mismatch on {model_id}: "
            f"{entry['total_engine_tokens']} != {engine_tok}"
        )
    return entry


def _build_featured_rows(
    featured_ids: tuple[str, ...],
    tickets_meta: dict[str, dict[str, Any]],
    models_out: list[dict[str, Any]],
) -> list[dict[str, Any]]:
    by_model_tk: dict[str, dict[str, dict[str, Any]]] = {
        m["model_id"]: {t["ticket_id"]: t for t in m["tickets_ledger"]} for m in models_out
    }
    rows: list[dict[str, Any]] = []
    for tid in featured_ids:
        tk = tickets_meta[tid]
        per_m: dict[str, Any] = {}
        for m in models_out:
            mid = str(m["model_id"])
            tl = by_model_tk[mid][tid]
            st_list = tl["steps"]
            per_m[mid] = {
                "steps": len(st_list),
                "prompt_tokens": sum(int(s["p"]) for s in st_list),
                "completion_tokens": sum(int(s["c"]) for s in st_list),
                "total_tokens": sum(int(s["t"]) for s in st_list),
                "model_seconds": round(sum(int(s["ns"]) for s in st_list) / 1e9, 3),
                "outcome": tl["outcome"],
                "bucket": tl["bucket"],
                "resolved_correctly": tl["resolved_correctly"],
                "would_post_unattended": tl["would_post_unattended"],
            }
        rows.append(
            {
                "ticket_id": tid,
                "category": tk["category"],
                "category_name": tk["category_name"],
                "account_id": tk["agent_input"]["account_id"],
                "message": tk["agent_input"]["message"],
                "by_model": per_m,
            }
        )
    return rows


def compile_recorded_ledger(
    *,
    srh_root: Path,
    sources_path: Path,
    tariffs_path: Path,
) -> dict[str, Any]:
    sources = parse_strict_json(sources_path.read_bytes())
    validate_schema(sources, "finops.sources.v1.json")
    tariffs_doc, tariffs_sha = load_and_verify_tariffs(tariffs_path)

    models_out: list[dict[str, Any]] = []
    tickets_meta: dict[str, dict[str, Any]] = {}
    for sub in sources["subject_bundles"]:
        bdir = srh_root / "bundles" / str(sub["manifest_sha256"])
        raw_manifest = parse_strict_json((bdir / "manifest.json").read_bytes())
        raw_idx = parse_strict_json((bdir / raw_manifest["evaluation"]["raw"]["file"]).read_bytes())
        models_out.append(
            _extract_bundle_model_entry(
                bundle_dir=bdir,
                model_id=str(sub["model_id"]),
                manifest_sha256=str(sub["manifest_sha256"]),
                traces_rel=str(raw_idx["traces"]["file"]),
                scores_rel=str(raw_idx["scores"]["file"]),
                tickets_rel=str(raw_idx["tickets"]["file"]),
                peak_vram_mib=int(sub["peak_vram_mib"]),
                peak_vram_bytes=int(sub["peak_vram_bytes"]),
                category_order=RECORDED_CATEGORY_ORDER,
                tariffs=tariffs_doc["tariffs"],
                tickets_meta_out=tickets_meta,
            )
        )

    ledger: dict[str, Any] = {
        "schema": "finops.ledger.v1",
        "method": "finops.method.v1",
        "ledger_kind": "recorded_projection",
        "recorded": True,
        "synthetic": True,
        "fictional_client": True,
        "banner_label": (
            "Recorded model run · Project 10 SHA-256 verified bundles (300 synthetic tickets)"
        ),
        "project": {
            "number": 9,
            "slug": "ai-finops-dashboard",
            "repo": "pb-commits-it/ai-finops-dashboard",
            "route": "/support/ai-finops-dashboard/",
            "client": "Cotter & Key",
            "engagement": "Engagement A · Cotter & Key",
        },
        "hardware": "one 12 GB RTX 5070",
        "policy": {
            "id": "support-policy.v1",
            "sha256": str(sources["policy_sha256"]),
            "threshold_cents": 50000,
            "threshold_display": "$500.00",
        },
        "upstream_p10": {
            "repo": str(sources["upstream_repo"]),
            "inspected_head_commit": str(sources["inspected_head_commit"]),
            "bundle_source_commit": str(sources["bundle_source_commit"]),
            "comparison_sha256": str(sources["comparison_sha256"]),
            "fixture_manifest_sha256": str(sources["fixture_manifest_sha256"]),
            "walkthrough_manifest_sha256": str(sources["walkthrough_manifest_sha256"]),
            "held_out_tickets": 300,
            "dev_tickets": 100,
            "total_tickets": 400,
            "public_seed": "support-replay-v1",
        },
        "sample_pack": None,
        "provenance_contract": {
            "classes": list(PROVENANCE_CLASSES),
            "energy_provenance": "scenario_parameter",
            "cloud_api_counterfactual": "list_price_token_equivalent",
        },
        "tariffs_sha256": tariffs_sha,
        "defaults": DEFAULT_SCENARIO_PARAMS,
        "models": models_out,
        "featured_tickets": _build_featured_rows(FEATURED_TICKET_IDS, tickets_meta, models_out),
    }
    validate_schema(ledger, "finops.ledger.v1.json")
    return ledger


def compile_sample_ledger(*, sample_dir: Path, tariffs_path: Path) -> dict[str, Any]:
    idx = verify_sample_pack_tree(sample_dir)
    tariffs_doc, tariffs_sha = load_and_verify_tariffs(tariffs_path)
    cat_order = [(k, n, r) for k, n, r, _cnt in SAMPLE_CATEGORIES]
    models_out: list[dict[str, Any]] = []
    tickets_meta: dict[str, dict[str, Any]] = {}
    for sub in idx["subject_models"]:
        models_out.append(
            _extract_bundle_model_entry(
                bundle_dir=sample_dir / str(sub["bundle_dir"]),
                model_id=str(sub["model_id"]),
                manifest_sha256=str(sub["manifest_sha256"]),
                traces_rel=str(sub["traces_path"]),
                scores_rel=str(sub["scores_path"]),
                tickets_rel=str(sub["tickets_path"]),
                peak_vram_mib=None,
                peak_vram_bytes=None,
                category_order=cat_order,
                tariffs=tariffs_doc["tariffs"],
                tickets_meta_out=tickets_meta,
            )
        )
    ledger: dict[str, Any] = {
        "schema": "finops.ledger.v1",
        "method": "finops.method.v1",
        "ledger_kind": "standalone_sample",
        "recorded": False,
        "synthetic": True,
        "fictional_client": True,
        "banner_label": SAMPLE_BANNER_LABEL,
        "project": {
            "number": 9,
            "slug": "ai-finops-dashboard",
            "repo": "pb-commits-it/ai-finops-dashboard",
            "route": "/support/ai-finops-dashboard/",
            "client": "Cotter & Key",
            "engagement": "Engagement A · Cotter & Key",
        },
        "hardware": "synthetic sample timing (no hardware run)",
        "policy": {
            "id": "support-policy.v1",
            "sha256": POLICY_V1_SHA256,
            "threshold_cents": 50000,
            "threshold_display": "$500.00",
        },
        "upstream_p10": None,
        "sample_pack": {
            "pack_id": idx["pack_id"],
            "envelope_schema": "field.example-run.v1",
            "walkthrough_source_sha256": idx["walkthrough_source_sha256"],
            "ticket_count": 24,
        },
        "provenance_contract": {
            "classes": list(PROVENANCE_CLASSES),
            "energy_provenance": "scenario_parameter",
            "cloud_api_counterfactual": "list_price_token_equivalent",
        },
        "tariffs_sha256": tariffs_sha,
        "defaults": DEFAULT_SCENARIO_PARAMS,
        "models": models_out,
        "featured_tickets": _build_featured_rows(SAMPLE_FEATURED_IDS, tickets_meta, models_out),
    }
    validate_schema(ledger, "finops.ledger.v1.json")
    return ledger


def build_receipt(ledger_doc: dict[str, Any], ledger_bytes: bytes, rel_path: str) -> dict[str, Any]:
    receipt = {
        "schema": "finops.projection-receipt.v1",
        "ledger_path": rel_path,
        "ledger_sha256": sha256_hex(ledger_bytes),
        "ledger_bytes": len(ledger_bytes),
        "tariffs_sha256": ledger_doc["tariffs_sha256"],
        "source_manifests": [
            {
                "model_id": m["model_id"],
                "manifest_sha256": m["manifest_sha256"],
                "recorded": bool(ledger_doc["recorded"]),
            }
            for m in ledger_doc["models"]
        ],
        "total_tickets_per_model": int(ledger_doc["models"][0]["ticket_count"]),
        "total_sse_bodies": sum(int(m["requests_count"]) for m in ledger_doc["models"]),
    }
    validate_schema(receipt, "finops.projection-receipt.v1.json")
    return receipt


def write_compiled_artifacts(
    *,
    repo_root: Path,
    srh_root: Path,
) -> dict[str, Any]:
    sources_path = repo_root / "sources/p10-bundles.v1.json"
    tariffs_path = repo_root / "tariffs/cloud-pricing.v1.json"
    sample_dir = repo_root / "samples/finops-sample-v1"
    proj_dir = repo_root / "projections"
    proj_dir.mkdir(parents=True, exist_ok=True)

    rec_ledger = compile_recorded_ledger(
        srh_root=srh_root, sources_path=sources_path, tariffs_path=tariffs_path
    )
    rec_bytes = pretty_json_bytes(rec_ledger)
    rec_receipt = build_receipt(rec_ledger, rec_bytes, "projections/srh-run2.finops.v1.json")
    (proj_dir / "srh-run2.finops.v1.json").write_bytes(rec_bytes)
    (proj_dir / "srh-run2.receipt.v1.json").write_bytes(pretty_json_bytes(rec_receipt))

    smp_ledger = compile_sample_ledger(sample_dir=sample_dir, tariffs_path=tariffs_path)
    smp_bytes = pretty_json_bytes(smp_ledger)
    smp_receipt = build_receipt(
        smp_ledger, smp_bytes, "samples/finops-sample-v1/finops.ledger.v1.json"
    )
    (sample_dir / "finops.ledger.v1.json").write_bytes(smp_bytes)
    (sample_dir / "finops.receipt.v1.json").write_bytes(pretty_json_bytes(smp_receipt))

    tariffs_doc, tariffs_sha = load_and_verify_tariffs(tariffs_path)
    vectors = generate_golden_vectors(
        [*rec_ledger["models"], *smp_ledger["models"]],
        tariffs_doc["tariffs"],
        count=50,
    )
    gv_doc = {
        "schema": "finops.golden-vectors.v1",
        "tariffs_sha256": tariffs_sha,
        "count": len(vectors),
        "vectors": vectors,
    }
    (proj_dir / "golden-vectors.v1.json").write_bytes(pretty_json_bytes(gv_doc))
    return {"recorded_receipt": rec_receipt, "sample_receipt": smp_receipt, "golden_count": 50}
