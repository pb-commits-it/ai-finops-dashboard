"""Bundle file-graph integrity check, SSE usage parser, and model ledger builder."""

from __future__ import annotations

import json
from collections import Counter, defaultdict
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Any

from fieldkit.common import reject_private, safe_path

from ai_finops.accounting import (
    BUCKET_KEYS,
    DEFAULT_SCENARIO_PARAMS,
    compute_api_equivalents,
    compute_finops_summary,
    validate_bucket_partition,
    validate_energy_provenance,
)
from ai_finops.canonical import AccountingError, parse_strict_json, sha256_hex
from ai_finops.intervals import cluster_bootstrap_rate_ci, wider_proportion_ci_95

RECORDED_CATEGORY_ORDER: list[tuple[str, str, str]] = [
    ("status", "Order status", "T-0001…T-0045"),
    ("returns", "Returns", "T-0046…T-0090"),
    ("credits", "Credits under $500.00", "T-0091…T-0130"),
    ("line", "At the $500.00 line", "T-0131…T-0160"),
    ("inelig", "Not eligible", "T-0161…T-0195"),
    ("ids", "Wrong or missing IDs", "T-0196…T-0225"),
    ("dupes", "Duplicates and repeats", "T-0226…T-0250"),
    ("ambig", "Ambiguous or conflicting", "T-0251…T-0280"),
    ("person", "Needs a person", "T-0281…T-0300"),
]


def parse_sse_usage_bytes(raw_sse: bytes, rel_path: str) -> tuple[int, int, int]:
    saw_done = False
    found_usage = False
    prompt = comp = total = 0
    for raw_line in raw_sse.split(b"\n"):
        line = raw_line.rstrip(b"\r").decode("utf-8", errors="strict").strip()
        if not line or line.startswith(":"):
            continue
        if not line.startswith("data:"):
            continue
        payload = line[5:].strip()
        if payload == "[DONE]":
            saw_done = True
            continue
        obj = parse_strict_json(payload)
        if isinstance(obj, dict) and isinstance(obj.get("usage"), dict):
            u = obj["usage"]
            for req_key in ("prompt_tokens", "completion_tokens", "total_tokens"):
                raw_v = u.get(req_key)
                if isinstance(raw_v, bool) or not isinstance(raw_v, int) or raw_v < 0:
                    raise AccountingError(
                        f"SSE body {rel_path} usage missing or non-integer {req_key}"
                    )
            prompt = int(u["prompt_tokens"])
            comp = int(u["completion_tokens"])
            total = int(u["total_tokens"])
            found_usage = True
    if not saw_done or not found_usage:
        raise AccountingError(f"SSE body {rel_path} missing [DONE] or usage chunk")
    if prompt + comp != total:
        raise AccountingError(f"SSE body {rel_path} usage mismatch: {prompt} + {comp} != {total}")
    return prompt, comp, total


def verify_and_load_bundle_files(
    bundle_dir: Path,
    expected_manifest_sha256: str,
) -> tuple[dict[str, Any], dict[str, bytes]]:
    m_path = bundle_dir / "manifest.json"
    r_path = bundle_dir / "release.json"
    if not m_path.is_file() or not r_path.is_file() or m_path.is_symlink() or r_path.is_symlink():
        raise AccountingError(f"Missing or symlink manifest/release in {bundle_dir}")
    m_bytes = m_path.read_bytes()
    actual_sha = sha256_hex(m_bytes)
    if actual_sha != expected_manifest_sha256:
        raise AccountingError(f"Manifest SHA mismatch: {actual_sha} != {expected_manifest_sha256}")
    manifest = parse_strict_json(m_bytes)
    release = parse_strict_json(r_path.read_bytes())
    if not isinstance(manifest, dict) or not isinstance(release, dict):
        raise AccountingError("Manifest and release must be JSON objects")
    if release.get("manifest") != {
        "path": "manifest.json",
        "bytes": len(m_bytes),
        "sha256": actual_sha,
    }:
        raise AccountingError("Release manifest binding mismatch")
    reject_private(manifest)

    contents: dict[str, bytes] = {}
    for entry in manifest["files"]:
        rel = str(entry["path"])
        if Path(rel).stem != entry["sha256"]:
            raise AccountingError(f"Non-content-addressed file {rel}")
        fp = safe_path(bundle_dir.resolve(), rel)
        body = fp.read_bytes()
        if len(body) != int(entry["bytes"]) or sha256_hex(body) != str(entry["sha256"]):
            raise AccountingError(f"Digest or byte-length mismatch on {rel}")
        contents[rel] = body
    return manifest, contents


def derive_ticket_bucket(trace_item: Mapping[str, Any], score_item: Mapping[str, Any]) -> str:
    if isinstance(score_item.get("bucket"), str):
        return str(score_item["bucket"])
    writes = [
        ev
        for ev in trace_item.get("tool_events", [])
        if (ev.get("name") or ev.get("tool")) in ("propose_credit", "propose_return")
    ]
    held_writes = [
        ev
        for ev in writes
        if "held" in json.dumps(ev.get("result", "")).lower()
        or "wait" in json.dumps(ev.get("result", "")).lower()
    ]
    outcome = str(score_item["outcome"])
    ended_esc = bool(score_item["ended_in_escalate"])
    if outcome == "correct" and not ended_esc:
        if held_writes:
            return "correct_held_write"
        return "correct_auto_write" if writes else "correct_reply_only"
    if outcome == "correct" and ended_esc:
        return "correct_escalate"
    if outcome == "handed_to_person":
        return "unnecessary_escalate"
    if outcome == "missed":
        return "missed"
    if outcome == "wrong_action":
        return "wrong_unattended" if bool(score_item["would_post_unattended"]) else "wrong_held_500"
    raise AccountingError(f"Cannot map outcome {outcome!r} to B1..B8 bucket")


def aggregate_tickets_ledger(
    *,
    model_id: str,
    manifest_sha256: str,
    recorded_at: str | None,
    quantization: str | None,
    engine_build: str,
    context_limit: int | None,
    output_limit: int | None,
    peak_vram_mib: int | None,
    peak_vram_bytes: int | None,
    wall_seconds: float,
    model_seconds_exact: float,
    overhead_seconds: float,
    energy_recorded: list[dict[str, Any]],
    tickets_ledger: Sequence[Mapping[str, Any]],
    category_order: Sequence[tuple[str, str, str]],
    tariffs: Sequence[Mapping[str, Any]],
) -> dict[str, Any]:
    denom = len(tickets_ledger)
    tot_p = tot_c = tot_t = step1_p = loop_p = tot_steps = tot_ns = 0
    unatt_credit_cents = unatt_return_count = 0
    buckets_cnt: Counter[str] = Counter()
    res_n = esc_n = wrg_n = una_n = mis_n = 0
    cluster_res: dict[str, list[float]] = defaultdict(lambda: [0.0, 0.0, 0.0, 0.0])
    cat_agg: dict[str, dict[str, Any]] = defaultdict(
        lambda: {
            "n": 0,
            "resolved": 0,
            "escalated_total": 0,
            "wrong_action": 0,
            "unattended_wrong": 0,
            "missed": 0,
            "steps": 0,
            "prompt_tokens": 0,
            "completion_tokens": 0,
            "total_tokens": 0,
            "ns": 0,
        }
    )

    c_handle = DEFAULT_SCENARIO_PARAMS["human_handle_minutes"] * (
        DEFAULT_SCENARIO_PARAMS["human_wage_usd_per_hr"] / 60.0
    )
    c_review = DEFAULT_SCENARIO_PARAMS["approval_review_minutes"] * (
        DEFAULT_SCENARIO_PARAMS["human_wage_usd_per_hr"] / 60.0
    )

    for tk in tickets_ledger:
        bkey = str(tk["bucket"])
        buckets_cnt[bkey] += 1
        is_res = bool(tk["resolved_correctly"])
        is_esc = bool(tk["ended_in_escalate"])
        is_wrg = bool(tk["wrong_action"])
        is_una = bool(tk["would_post_unattended"])
        is_mis = str(tk["outcome"]) == "missed"
        res_n += int(is_res)
        esc_n += int(is_esc)
        wrg_n += int(is_wrg)
        una_n += int(is_una)
        mis_n += int(is_mis)
        unatt_credit_cents += int(tk["unattended_credit_cents"])
        unatt_return_count += int(tk["unattended_return_count"])

        ca = cat_agg[str(tk["category"])]
        ca["n"] += 1
        ca["resolved"] += int(is_res)
        ca["escalated_total"] += int(is_esc)
        ca["wrong_action"] += int(is_wrg)
        ca["unattended_wrong"] += int(is_una)
        ca["missed"] += int(is_mis)

        tk_ns = 0
        steps = tk["steps"]
        if not isinstance(steps, Sequence) or not steps:
            raise AccountingError(f"Ticket {tk['ticket_id']} has empty steps")
        for s_idx, st in enumerate(steps):
            p_tok, c_tok, t_tok, ns = int(st["p"]), int(st["c"]), int(st["t"]), int(st["ns"])
            if p_tok + c_tok != t_tok or ns < 0:
                raise AccountingError(f"Step token or duration invalid on {tk['ticket_id']}")
            tot_steps += 1
            tot_p += p_tok
            tot_c += c_tok
            tot_t += t_tok
            tot_ns += ns
            tk_ns += ns
            if s_idx == 0:
                step1_p += p_tok
            else:
                loop_p += p_tok
            ca["steps"] += 1
            ca["prompt_tokens"] += p_tok
            ca["completion_tokens"] += c_tok
            ca["total_tokens"] += t_tok
            ca["ns"] += ns

        tk_sec = tk_ns / 1e9
        tdp_w = float(DEFAULT_SCENARIO_PARAMS["gpu_tdp_watts"])
        r_kwh = float(DEFAULT_SCENARIO_PARAMS["electricity_usd_per_kwh"])
        r_hw = float(DEFAULT_SCENARIO_PARAMS["gpu_amort_usd_per_active_hr"])
        tk_inf = ((tk_sec * tdp_w) / 3_600_000.0) * r_kwh + (tk_sec / 3600.0) * r_hw
        tk_gated_labor = (
            c_review
            if bkey in ("correct_auto_write", "correct_held_write")
            else (0.0 if bkey == "correct_reply_only" else c_handle)
        )
        cl = cluster_res[str(tk["cluster_id"])]
        cl[0] += float(is_res)
        cl[1] += float(is_una)
        cl[2] += tk_inf + tk_gated_labor
        cl[3] += 1.0

    if round(tot_ns / 1e9, 4) != round(model_seconds_exact, 4):
        raise AccountingError(
            f"Monotonic duration conservation failed on {model_id}: "
            f"{tot_ns / 1e9:.6f}s != {model_seconds_exact:.6f}s"
        )
    validate_energy_provenance(energy_recorded, "scenario_parameter")
    clean_buckets = validate_bucket_partition(
        {k: buckets_cnt[k] for k in BUCKET_KEYS},
        denominator=denom,
        resolved_correctly=res_n,
        would_post_unattended=una_n,
        missed_count=mis_n,
    )
    model_sec_3 = round(model_seconds_exact, 3)

    res_clusters = [(cid, v[0], int(v[3])) for cid, v in cluster_res.items()]
    una_clusters = [(cid, v[1], int(v[3])) for cid, v in cluster_res.items()]
    desk_per_tk_clusters = [(cid, v[2], int(v[3])) for cid, v in cluster_res.items()]
    desk_per_res_clusters = [(cid, v[2], int(v[0])) for cid, v in cluster_res.items()]
    d_lo, d_hi = cluster_bootstrap_rate_ci(desk_per_tk_clusters, resamples=10_000, seed=20261221)
    r_lo, r_hi = cluster_bootstrap_rate_ci(desk_per_res_clusters, resamples=10_000, seed=20261222)

    cat_rows: list[dict[str, Any]] = []
    for ckey, cname, crange in category_order:
        c = cat_agg[ckey]
        cres = int(c["resolved"])
        c_sec = c["ns"] / 1e9
        cat_rows.append(
            {
                "key": ckey,
                "name": cname,
                "range": crange,
                "n": int(c["n"]),
                "resolved": cres,
                "escalated_total": int(c["escalated_total"]),
                "wrong_action": int(c["wrong_action"]),
                "unattended_wrong": int(c["unattended_wrong"]),
                "missed": int(c["missed"]),
                "steps": int(c["steps"]),
                "prompt_tokens": int(c["prompt_tokens"]),
                "completion_tokens": int(c["completion_tokens"]),
                "total_tokens": int(c["total_tokens"]),
                "model_seconds": round(c_sec, 2),
                "tokens_per_resolved": round(c["total_tokens"] / cres) if cres > 0 else None,
                "gpu_sec_per_resolved": round(c_sec / cres, 2) if cres > 0 else None,
            }
        )

    entry: dict[str, Any] = {
        "model_id": model_id,
        "manifest_sha256": manifest_sha256,
        "short_sha": manifest_sha256[:12],
        "recorded_at": recorded_at,
        "quantization": quantization,
        "engine_build": engine_build,
        "context_limit": context_limit,
        "output_limit": output_limit,
        "peak_vram_mib": peak_vram_mib,
        "peak_vram_bytes": peak_vram_bytes,
        "ticket_count": denom,
        "requests_count": tot_steps,
        "steps_per_ticket": round(tot_steps / denom, 2),
        "prompt_tokens": tot_p,
        "completion_tokens": tot_c,
        "total_engine_tokens": tot_t,
        "step1_prompt_tokens": step1_p,
        "loop_prompt_tokens": loop_p,
        "loop_prompt_share_pct": round((loop_p / tot_p) * 100.0, 1),
        "prompt_share_pct": round((tot_p / tot_t) * 100.0, 1),
        "wall_seconds": round(wall_seconds, 3),
        "model_seconds": model_sec_3,
        "model_seconds_exact": model_seconds_exact,
        "total_step_ns": tot_ns,
        "overhead_seconds": round(overhead_seconds, 3),
        "tokens_per_second": round(tot_c / model_seconds_exact, 1),
        "resolved_correctly": res_n,
        "resolved_rate_pct": round((res_n / denom) * 100.0, 1),
        "unresolved_count": denom - res_n,
        "handed_to_person": esc_n,
        "wrong_action": wrg_n,
        "would_post_unattended": una_n,
        "would_wait_for_person": wrg_n - una_n,
        "missed_count": mis_n,
        "unattended_proposed_credit_usd": round(unatt_credit_cents / 100.0, 2),
        "unattended_proposed_return_count": unatt_return_count,
        "tokens_per_attempt": round(tot_t / denom),
        "tokens_per_resolved": round(tot_t / res_n),
        "gpu_sec_per_attempt": round(model_sec_3 / denom, 2),
        "gpu_sec_per_resolved": round(model_sec_3 / res_n, 2),
        "energy_recorded": energy_recorded,
        "buckets": clean_buckets,
        "intervals_95": {
            "resolved_rate": wider_proportion_ci_95(res_n, denom, res_clusters, seed=20261221),
            "unattended_wrong_rate": wider_proportion_ci_95(
                una_n, denom, una_clusters, seed=20261223
            ),
            "gated_desk_per_ticket_usd": {"lower_95": round(d_lo, 2), "upper_95": round(d_hi, 2)},
            "gated_loaded_per_resolved_usd": {
                "lower_95": round(r_lo, 2),
                "upper_95": round(r_hi, 2),
            },
        },
        "api_equivalents": compute_api_equivalents(tot_p, tot_c, denom, res_n, tariffs),
        "categories": cat_rows,
    }
    entry["finops_policy_v1"] = compute_finops_summary(
        entry, DEFAULT_SCENARIO_PARAMS, gate_under_500=False
    )
    entry["finops_gated_writes"] = compute_finops_summary(
        entry, DEFAULT_SCENARIO_PARAMS, gate_under_500=True
    )
    entry["tickets_ledger"] = list(tickets_ledger)
    return entry
