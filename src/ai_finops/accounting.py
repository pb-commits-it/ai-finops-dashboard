"""Reference FinOps accounting model, conservation checks, and golden vectors (finops.method.v1)."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from typing import Any

from ai_finops.canonical import AccountingError

BUCKET_KEYS: tuple[str, ...] = (
    "correct_reply_only",
    "correct_auto_write",
    "correct_held_write",
    "correct_escalate",
    "unnecessary_escalate",
    "missed",
    "wrong_held_500",
    "wrong_unattended",
)

PROVENANCE_CLASSES: tuple[str, ...] = ("measured", "published_tariff", "scenario_parameter")

DEFAULT_SCENARIO_PARAMS: dict[str, Any] = {
    "daily_tickets": 100,
    "operating_days_per_year": 365,
    "human_wage_usd_per_hr": 36.0,
    "human_handle_minutes": 8.0,
    "approval_review_minutes": 1.5,
    "unattended_remediation_usd": 65.0,
    "gpu_tdp_watts": 250,
    "electricity_usd_per_kwh": 0.14,
    "gpu_capex_usd": 549.0,
    "gpu_amortization_months": 36,
    "gpu_amort_usd_per_active_hr": 0.12,
    "gate_under_500": False,
}


def validate_bucket_partition(
    buckets: Mapping[str, Any],
    *,
    denominator: int,
    resolved_correctly: int,
    would_post_unattended: int,
    missed_count: int,
) -> dict[str, int]:
    if denominator <= 0:
        raise AccountingError(f"Invalid ticket denominator: {denominator}")
    if set(buckets.keys()) != set(BUCKET_KEYS):
        raise AccountingError(f"Buckets must have exact keys {BUCKET_KEYS}, got {sorted(buckets)}")
    clean: dict[str, int] = {}
    for key in BUCKET_KEYS:
        val = buckets[key]
        if isinstance(val, bool) or not isinstance(val, int) or val < 0:
            raise AccountingError(f"Bucket {key!r} must be a non-negative integer, got {val!r}")
        clean[key] = val
    if sum(clean.values()) != denominator:
        raise AccountingError(
            f"8-bucket partition sum {sum(clean.values())} != denominator {denominator}"
        )
    res_sum = (
        clean["correct_reply_only"]
        + clean["correct_auto_write"]
        + clean["correct_held_write"]
        + clean["correct_escalate"]
    )
    if res_sum != resolved_correctly:
        raise AccountingError(f"B1..B4 sum {res_sum} != resolved_correctly {resolved_correctly}")
    if clean["missed"] != missed_count:
        raise AccountingError(f"Bucket missed {clean['missed']} != missed_count {missed_count}")
    if clean["wrong_unattended"] != would_post_unattended:
        raise AccountingError(
            f"Bucket wrong_unattended {clean['wrong_unattended']} != {would_post_unattended}"
        )
    return clean


def validate_energy_provenance(
    energy_recorded: Sequence[Mapping[str, Any]],
    claimed_provenance: str,
) -> float | None:
    if claimed_provenance not in PROVENANCE_CLASSES:
        raise AccountingError(f"Unknown provenance class: {claimed_provenance!r}")
    has_measured = False
    measured_joules = 0.0
    for win in energy_recorded:
        if bool(win.get("valid")) and win.get("kind") == "measured-gpu":
            joules_obj = win.get("adjusted_joules") or win.get("joules")
            if isinstance(joules_obj, Mapping) and isinstance(
                joules_obj.get("value"), (int, float)
            ):
                has_measured = True
                measured_joules += float(joules_obj["value"])
    if not has_measured and claimed_provenance == "measured":
        raise AccountingError(
            "Cannot claim 'measured' energy provenance when payload.energy has no valid sensor run"
        )
    return (measured_joules / 3_600_000.0) if has_measured else None


def compute_finops_summary(
    model_entry: Mapping[str, Any],
    params: Mapping[str, Any],
    gate_under_500: bool,
) -> dict[str, Any]:
    denom = int(model_entry.get("ticket_count", 300))
    n_res = int(model_entry["resolved_correctly"])
    if n_res <= 0:
        raise AccountingError("resolved_correctly must be > 0 to compute per-resolved cost")
    buckets = validate_bucket_partition(
        model_entry["buckets"],
        denominator=denom,
        resolved_correctly=n_res,
        would_post_unattended=int(model_entry["would_post_unattended"]),
        missed_count=int(model_entry["missed_count"]),
    )
    validate_energy_provenance(model_entry.get("energy_recorded", []), "scenario_parameter")

    w_per_min = float(params["human_wage_usd_per_hr"]) / 60.0
    c_handle = float(params["human_handle_minutes"]) * w_per_min
    c_review = float(params["approval_review_minutes"]) * w_per_min
    c_remed = float(params["unattended_remediation_usd"])

    model_sec = float(model_entry["model_seconds"])
    kwh = (model_sec * float(params["gpu_tdp_watts"])) / 3_600_000.0
    wh = kwh * 1000.0
    c_elec = kwh * float(params["electricity_usd_per_kwh"])
    c_hw = (model_sec / 3600.0) * float(params["gpu_amort_usd_per_active_hr"])
    c_inf = c_elec + c_hw

    base_handles = (
        buckets["correct_escalate"]
        + buckets["unnecessary_escalate"]
        + buckets["missed"]
        + buckets["wrong_held_500"]
    )
    if not gate_under_500:
        review_count = buckets["correct_held_write"]
        handle_count = base_handles
        unatt_count = buckets["wrong_unattended"]
    else:
        review_count = buckets["correct_held_write"] + buckets["correct_auto_write"]
        handle_count = base_handles + buckets["wrong_unattended"]
        unatt_count = 0

    c_labor = review_count * c_review + handle_count * c_handle
    c_wrong = unatt_count * c_remed
    net_desk = c_inf + c_labor + c_wrong
    human_only = denom * c_handle

    return {
        "gate_under_500": gate_under_500,
        "batch_wh": round(wh, 2),
        "batch_kwh": round(kwh, 5),
        "electricity_usd": round(c_elec, 4),
        "hardware_amort_usd": round(c_hw, 4),
        "inference_usd": round(c_inf, 4),
        "inference_per_attempt_usd": round(c_inf / denom, 6),
        "inference_per_resolved_usd": round(c_inf / n_res, 6),
        "human_review_count": review_count,
        "human_handle_count": handle_count,
        "human_labor_usd": round(c_labor, 2),
        "unattended_wrong_count": unatt_count,
        "wrong_remediation_usd": round(c_wrong, 2),
        "net_desk_usd": round(net_desk, 2),
        "desk_per_attempt_usd": round(net_desk / denom, 2),
        "loaded_per_resolved_usd": round(net_desk / n_res, 2),
        "human_only_batch_usd": round(human_only, 2),
        "human_only_per_ticket_usd": round(c_handle, 2),
        "savings_vs_human_usd": round(human_only - net_desk, 2),
        "savings_vs_human_pct": round(((human_only - net_desk) / human_only) * 100.0, 1),
    }


def compute_api_equivalents(
    prompt_tokens: int,
    completion_tokens: int,
    denominator: int,
    resolved_correctly: int,
    tariffs: Sequence[Mapping[str, Any]],
) -> dict[str, dict[str, float]]:
    out: dict[str, dict[str, float]] = {}
    for tf in tariffs:
        cost = (prompt_tokens / 1e6) * float(tf["prompt_per_1m_usd"]) + (
            completion_tokens / 1e6
        ) * float(tf["completion_per_1m_usd"])
        out[str(tf["id"])] = {
            "batch_usd": round(cost, 4),
            "per_attempt_usd": round(cost / denominator, 6),
            "per_resolved_usd": round(cost / resolved_correctly, 6),
        }
    return out


def compute_annual_projection(
    model_entry: Mapping[str, Any],
    params: Mapping[str, Any],
    tariff: Mapping[str, Any],
) -> dict[str, Any]:
    vol = float(params["daily_tickets"])
    days = float(params.get("operating_days_per_year", 365))
    ann_tickets = vol * days
    denom = int(model_entry.get("ticket_count", 300))
    scale = ann_tickets / denom
    gate = bool(params.get("gate_under_500", False))
    buckets = validate_bucket_partition(
        model_entry["buckets"],
        denominator=denom,
        resolved_correctly=int(model_entry["resolved_correctly"]),
        would_post_unattended=int(model_entry["would_post_unattended"]),
        missed_count=int(model_entry["missed_count"]),
    )
    wage = float(params["human_wage_usd_per_hr"])
    c_handle = float(params["human_handle_minutes"]) * (wage / 60.0)
    c_review = float(params.get("approval_review_minutes", 1.5)) * (wage / 60.0)
    remed = float(params["unattended_remediation_usd"])
    model_sec = float(model_entry["model_seconds"])
    kwh = (model_sec * float(params["gpu_tdp_watts"])) / 3_600_000.0
    c_inf = kwh * float(params["electricity_usd_per_kwh"]) + (model_sec / 3600.0) * float(
        params["gpu_amort_usd_per_active_hr"]
    )
    c_api = (int(model_entry["prompt_tokens"]) / 1e6) * float(tariff["prompt_per_1m_usd"]) + (
        int(model_entry["completion_tokens"]) / 1e6
    ) * float(tariff["completion_per_1m_usd"])

    base_h = (
        buckets["correct_escalate"]
        + buckets["unnecessary_escalate"]
        + buckets["missed"]
        + buckets["wrong_held_500"]
    )
    rev_n = (
        buckets["correct_held_write"] + buckets["correct_auto_write"]
        if gate
        else buckets["correct_held_write"]
    )
    han_n = base_h + buckets["wrong_unattended"] if gate else base_h
    una_n = 0 if gate else buckets["wrong_unattended"]
    c_labor = rev_n * c_review + han_n * c_handle
    c_wrong = una_n * remed
    batch_desk = c_inf + c_labor + c_wrong
    human_ann = ann_tickets * c_handle
    ann_desk = batch_desk * scale
    gpu_min_day = (model_sec * (vol / denom)) / 60.0
    return {
        "model_id": str(model_entry["model_id"]),
        "denominator": denom,
        "resolved_correctly": int(model_entry["resolved_correctly"]),
        "annual_tickets": round(ann_tickets, 2),
        "annual_human_only_usd": round(human_ann, 6),
        "annual_gpu_inference_usd": round(c_inf * scale, 6),
        "annual_cloud_api_usd": round(c_api * scale, 6),
        "annual_human_labor_usd": round(c_labor * scale, 6),
        "annual_wrong_remediation_usd": round(c_wrong * scale, 6),
        "annual_net_desk_usd": round(ann_desk, 6),
        "loaded_per_resolved_usd": round(batch_desk / int(model_entry["resolved_correctly"]), 6),
        "annual_delta_vs_human_usd": round(human_ann - ann_desk, 6),
        "daily_gpu_minutes": round(gpu_min_day, 6),
        "gpu_duty_cycle_pct": round((gpu_min_day / 1440.0) * 100.0, 6),
    }


def verify_desk_accounting_integrity(
    model_entry: Mapping[str, Any],
    params: Mapping[str, Any],
    claimed_summary: Mapping[str, Any],
) -> None:
    p_tok = int(model_entry["prompt_tokens"])
    c_tok = int(model_entry["completion_tokens"])
    tot_tok = int(model_entry["total_engine_tokens"])
    if p_tok + c_tok != tot_tok:
        raise AccountingError(f"Token conservation failed: {p_tok} + {c_tok} != {tot_tok}")
    if "step1_prompt_tokens" in model_entry and "loop_prompt_tokens" in model_entry:
        s1 = int(model_entry["step1_prompt_tokens"])
        lp = int(model_entry["loop_prompt_tokens"])
        if s1 + lp != p_tok:
            raise AccountingError(f"Retry/loop prefill conservation failed: {s1} + {lp} != {p_tok}")
    gate = bool(claimed_summary.get("gate_under_500", False))
    expected = compute_finops_summary(model_entry, params, gate_under_500=gate)
    for key, exp_val in expected.items():
        got_val = claimed_summary.get(key)
        if got_val != exp_val:
            raise AccountingError(
                f"Accounting mismatch on {model_entry['model_id']}[{key}]: "
                f"expected {exp_val!r}, got {got_val!r}"
            )


def verify_source_anchor(
    model_entry: Mapping[str, Any],
    source_anchor: Mapping[str, Any],
) -> None:
    mid = str(model_entry["model_id"])
    checks = [
        ("model_id", str(model_entry["model_id"]), str(source_anchor["model_id"])),
        (
            "manifest_sha256",
            str(model_entry["manifest_sha256"]),
            str(source_anchor["manifest_sha256"]),
        ),
        (
            "requests_count",
            int(model_entry["requests_count"]),
            int(source_anchor["requests_count"]),
        ),
        ("prompt_tokens", int(model_entry["prompt_tokens"]), int(source_anchor["prompt_tokens"])),
        (
            "completion_tokens",
            int(model_entry["completion_tokens"]),
            int(source_anchor["completion_tokens"]),
        ),
        (
            "total_engine_tokens",
            int(model_entry["total_engine_tokens"]),
            int(source_anchor["engine_tokens"]),
        ),
        (
            "resolved_correctly",
            int(model_entry["resolved_correctly"]),
            int(source_anchor["resolved_correctly"]),
        ),
        (
            "would_post_unattended",
            int(model_entry["would_post_unattended"]),
            int(source_anchor["would_post_unattended"]),
        ),
        ("missed_count", int(model_entry["missed_count"]), int(source_anchor["missed_count"])),
    ]
    for label, got, want in checks:
        if got != want:
            raise AccountingError(
                f"Pinned sources anchor mismatch on {mid}[{label}]: got {got!r}, expected {want!r}"
            )
    got_sec = round(float(model_entry["model_seconds_exact"]), 4)
    want_sec = round(float(source_anchor["model_seconds"]), 4)
    if got_sec != want_sec:
        raise AccountingError(
            f"Pinned sources anchor mismatch on {mid}[model_seconds]: "
            f"got {got_sec}, expected {want_sec}"
        )


def generate_golden_vectors(
    models: Sequence[Mapping[str, Any]],
    tariffs: Sequence[Mapping[str, Any]],
    *,
    count: int = 50,
) -> list[dict[str, Any]]:
    volumes = [25, 50, 100, 250, 500, 750, 1000]
    days_list = [250, 260, 300, 365]
    wages = [20.0, 28.0, 36.0, 48.0, 60.0, 75.0]
    handles = [3.0, 5.5, 8.0, 12.0, 16.5, 20.0]
    reviews = [0.5, 1.0, 1.5, 2.5, 4.0]
    remeds = [0.0, 25.0, 65.0, 120.0, 200.0]
    tdps = [100, 180, 250, 300, 350]
    kwhs = [0.06, 0.10, 0.14, 0.22, 0.35]
    hws = [0.0, 0.08, 0.12, 0.36, 1.00]
    n_m = len(models)
    n_t = len(tariffs)
    vectors: list[dict[str, Any]] = []
    for idx in range(count):
        m = models[idx % n_m]
        tf = tariffs[((idx // n_m) + idx * 5) % n_t]
        gate = ((idx // n_m) + idx) % 2 == 0
        p = {
            **DEFAULT_SCENARIO_PARAMS,
            "daily_tickets": volumes[idx % len(volumes)],
            "operating_days_per_year": days_list[(idx * 3) % len(days_list)],
            "human_wage_usd_per_hr": wages[(idx * 3) % len(wages)],
            "human_handle_minutes": handles[(idx * 5) % len(handles)],
            "approval_review_minutes": reviews[(idx * 2) % len(reviews)],
            "unattended_remediation_usd": remeds[(idx * 2) % len(remeds)],
            "gpu_tdp_watts": tdps[(idx * 4) % len(tdps)],
            "electricity_usd_per_kwh": kwhs[(idx * 3) % len(kwhs)],
            "gpu_amort_usd_per_active_hr": hws[(idx * 2) % len(hws)],
            "gate_under_500": gate,
        }
        vectors.append(
            {
                "id": f"gv-{idx + 1:02d}",
                "model_id": str(m["model_id"]),
                "tariff_id": str(tf["id"]),
                "params": p,
                "model_input": {
                    "model_id": str(m["model_id"]),
                    "ticket_count": int(m.get("ticket_count", 300)),
                    "prompt_tokens": int(m["prompt_tokens"]),
                    "completion_tokens": int(m["completion_tokens"]),
                    "total_engine_tokens": int(m["total_engine_tokens"]),
                    "model_seconds": float(m["model_seconds"]),
                    "resolved_correctly": int(m["resolved_correctly"]),
                    "would_post_unattended": int(m["would_post_unattended"]),
                    "missed_count": int(m["missed_count"]),
                    "energy_recorded": list(m.get("energy_recorded", [])),
                    "buckets": dict(m["buckets"]),
                },
                "expected_batch": compute_finops_summary(m, p, gate_under_500=gate),
                "expected_annual": compute_annual_projection(m, p, tf),
            }
        )
    return vectors
