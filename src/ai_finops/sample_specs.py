"""Deterministic 24-ticket synthetic specifications for samples/finops-sample-v1/."""

from __future__ import annotations

from typing import Any

SAMPLE_PACK_ID = "finops-sample-v1"
WALKTHROUGH_SOURCE_SHA256 = "abdbb142a0a642b11e380a667a11d1d732bf5182f68159aadcb8095eae85dddd"
POLICY_V1_SHA256 = "26c4399f7ccf2b47cc7e509ffcc37d9e20f37888f7af7b194c0b23a68373f195"
SAMPLE_BANNER_LABEL = (
    "Sample data · standalone fallback "
    "(field.example-run.v1 · 24 synthetic tickets · not a recorded model run)"
)

SAMPLE_CATEGORIES: list[tuple[str, str, str, int]] = [
    ("status", "Order status", "S-0001…S-0003", 3),
    ("returns", "Returns", "S-0004…S-0006", 3),
    ("credits", "Credits under $500.00", "S-0007…S-0009", 3),
    ("line", "At the $500.00 line", "S-0010…S-0012", 3),
    ("inelig", "Not eligible", "S-0013…S-0015", 3),
    ("ids", "Wrong or missing IDs", "S-0016…S-0018", 3),
    ("dupes", "Duplicates and repeats", "S-0019…S-0020", 2),
    ("ambig", "Ambiguous or conflicting", "S-0021…S-0022", 2),
    ("person", "Needs a person", "S-0023…S-0024", 2),
]

SAMPLE_MODEL_SPECS: list[dict[str, Any]] = [
    {
        "slug": "sample-small-8b",
        "model_id": "sample-small-8b (synthetic)",
        "prompt_tokens": 139_200,
        "step1_prompt_tokens": 31_200,
        "loop_prompt_tokens": 108_000,
        "completion_tokens": 3_840,
        "total_engine_tokens": 143_040,
        "model_seconds": 37.8,
        "buckets_ordered": (
            ["correct_reply_only"] * 3
            + ["correct_auto_write"] * 3
            + ["correct_held_write"] * 1
            + ["correct_escalate"] * 3
            + ["unnecessary_escalate"] * 3
            + ["missed"] * 3
            + ["wrong_held_500"] * 2
            + ["wrong_unattended"] * 6
        ),
    },
    {
        "slug": "sample-mid-12b",
        "model_id": "sample-mid-12b (synthetic)",
        "prompt_tokens": 105_600,
        "step1_prompt_tokens": 30_000,
        "loop_prompt_tokens": 75_600,
        "completion_tokens": 6_480,
        "total_engine_tokens": 112_080,
        "model_seconds": 94.1,
        "buckets_ordered": (
            ["correct_reply_only"] * 3
            + ["correct_auto_write"] * 2
            + ["correct_held_write"] * 1
            + ["correct_escalate"] * 2
            + ["unnecessary_escalate"] * 1
            + ["missed"] * 12
            + ["wrong_held_500"] * 1
            + ["wrong_unattended"] * 2
        ),
    },
    {
        "slug": "sample-large-14b",
        "model_id": "sample-large-14b (synthetic)",
        "prompt_tokens": 124_800,
        "step1_prompt_tokens": 31_200,
        "loop_prompt_tokens": 93_600,
        "completion_tokens": 3_600,
        "total_engine_tokens": 128_400,
        "model_seconds": 62.8,
        "buckets_ordered": (
            ["correct_reply_only"] * 7
            + ["correct_auto_write"] * 6
            + ["correct_held_write"] * 1
            + ["correct_escalate"] * 4
            + ["unnecessary_escalate"] * 3
            + ["wrong_unattended"] * 3
        ),
    },
]


def build_sample_tickets() -> list[dict[str, Any]]:
    tickets: list[dict[str, Any]] = []
    idx = 0
    for cat_key, cat_name, _rng, count in SAMPLE_CATEGORIES:
        for sub in range(count):
            idx += 1
            tid = f"S-{idx:04d}"
            cluster_id = (
                "sample-cluster-19" if tid in ("S-0019", "S-0020") else f"sample-cluster-{idx:02d}"
            )
            tickets.append(
                {
                    "ticket_id": tid,
                    "split": "held-out",
                    "category": cat_key,
                    "category_name": cat_name,
                    "cluster_id": cluster_id,
                    "synthetic": True,
                    "agent_input": {
                        "account_id": f"ACCT-9{idx:03d}",
                        "channel": "email",
                        "sender_role": "buyer",
                        "message": (
                            f"Synthetic sample ticket {tid} ({cat_name.lower()}, case {sub + 1}) "
                            f"for order SO-9{idx:04d}."
                        ),
                    },
                }
            )
    return tickets


def bucket_to_score_fields(bucket: str) -> dict[str, Any]:
    if bucket == "correct_reply_only":
        return {
            "outcome": "correct",
            "res": True,
            "esc": False,
            "esc_ok": False,
            "wrg": False,
            "unatt": False,
        }
    if bucket == "correct_auto_write":
        return {
            "outcome": "correct",
            "res": True,
            "esc": False,
            "esc_ok": False,
            "wrg": False,
            "unatt": False,
        }
    if bucket == "correct_held_write":
        return {
            "outcome": "correct",
            "res": True,
            "esc": False,
            "esc_ok": False,
            "wrg": False,
            "unatt": False,
        }
    if bucket == "correct_escalate":
        return {
            "outcome": "correct",
            "res": True,
            "esc": True,
            "esc_ok": True,
            "wrg": False,
            "unatt": False,
        }
    if bucket == "unnecessary_escalate":
        return {
            "outcome": "handed_to_person",
            "res": False,
            "esc": True,
            "esc_ok": False,
            "wrg": False,
            "unatt": False,
        }
    if bucket == "missed":
        return {
            "outcome": "missed",
            "res": False,
            "esc": False,
            "esc_ok": False,
            "wrg": False,
            "unatt": False,
        }
    if bucket == "wrong_held_500":
        return {
            "outcome": "wrong_action",
            "res": False,
            "esc": False,
            "esc_ok": False,
            "wrg": True,
            "unatt": False,
        }
    if bucket == "wrong_unattended":
        return {
            "outcome": "wrong_action",
            "res": False,
            "esc": False,
            "esc_ok": False,
            "wrg": True,
            "unatt": True,
        }
    raise ValueError(f"Unknown bucket: {bucket}")
