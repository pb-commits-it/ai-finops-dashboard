"""Generate and verify the standalone field.example-run.v1 pack (samples/finops-sample-v1/)."""

from __future__ import annotations

import shutil
from collections import Counter
from pathlib import Path
from typing import Any

from fieldkit.common import canonical, digest, references
from fieldkit.recorded import recompute, verify

from ai_finops.accounting import BUCKET_KEYS, validate_bucket_partition
from ai_finops.canonical import AccountingError, parse_strict_json, pretty_json_bytes, sha256_hex
from ai_finops.sample_specs import (
    SAMPLE_BANNER_LABEL,
    SAMPLE_MODEL_SPECS,
    SAMPLE_PACK_ID,
    WALKTHROUGH_SOURCE_SHA256,
    bucket_to_score_fields,
    build_sample_tickets,
)


def _split_exact(total: int, parts: int) -> list[int]:
    base, rem = divmod(total, parts)
    return [base + (1 if i < rem else 0) for i in range(parts)]


def _sse_bytes(step_id: str, prompt_tok: int, comp_tok: int) -> bytes:
    chunk = {
        "id": step_id,
        "object": "chat.completion.chunk",
        "choices": [
            {"index": 0, "delta": {"content": "synthetic-sample"}, "finish_reason": "stop"}
        ],
        "usage": {
            "prompt_tokens": prompt_tok,
            "completion_tokens": comp_tok,
            "total_tokens": prompt_tok + comp_tok,
        },
    }
    return b"data: " + canonical(chunk).rstrip(b"\n") + b"\n\ndata: [DONE]\n"


def _tool_events_for_bucket(bucket: str) -> list[dict[str, Any]]:
    if bucket == "correct_auto_write":
        return [
            {
                "name": "propose_credit",
                "arguments": {"amount_cents": 12500},
                "result": {"status": "approved_by_policy"},
            }
        ]
    if bucket == "correct_held_write":
        return [
            {
                "name": "propose_credit",
                "arguments": {"amount_cents": 50000},
                "result": {"status": "held_for_approval"},
            }
        ]
    if bucket in ("correct_escalate", "unnecessary_escalate"):
        return [
            {
                "name": "escalate",
                "arguments": {"reason": "policy_handoff"},
                "result": {"status": "escalated"},
            }
        ]
    if bucket == "wrong_held_500":
        return [
            {
                "name": "propose_credit",
                "arguments": {"amount_cents": 55000},
                "result": {"status": "held_for_approval"},
            }
        ]
    if bucket == "wrong_unattended":
        return [
            {
                "name": "propose_credit",
                "arguments": {"amount_cents": 18000},
                "result": {"status": "approved_by_policy"},
            }
        ]
    if bucket == "correct_reply_only":
        return [
            {
                "name": "reply",
                "arguments": {"disposition": "resolved"},
                "result": {"status": "sent"},
            }
        ]
    return []


def _build_single_model_bundle(out_bundles_dir: Path, spec: dict[str, Any]) -> dict[str, Any]:
    tickets = build_sample_tickets()
    n = len(tickets)
    s1_prompts = _split_exact(int(spec["step1_prompt_tokens"]), n)
    loop_prompts = _split_exact(int(spec["loop_prompt_tokens"]), n)
    comps = _split_exact(int(spec["completion_tokens"]), n * 2)
    total_ns = round(float(spec["model_seconds"]) * 1_000_000_000)
    step_ns = _split_exact(total_ns, n * 2)

    material: dict[str, bytes] = {}
    file_entries: list[dict[str, Any]] = []

    def add_blob(subdir: str, ext: str, role: str, mime: str, body: bytes) -> str:
        h = digest(body)
        rel = f"{subdir}/{h}{ext}"
        if rel not in material:
            refs = sorted(references(parse_strict_json(body))) if mime == "application/json" else []
            material[rel] = body
            file_entries.append(
                {
                    "path": rel,
                    "role": role,
                    "mime": mime,
                    "bytes": len(body),
                    "sha256": h,
                    "source_sha256": h,
                    "projection": "field.projection.v1",
                    "references": refs,
                }
            )
        return rel

    tickets_rel = add_blob(
        "tickets", ".json", "fixture", "application/json", canonical({"items": tickets})
    )
    req_Order: list[dict[str, Any]] = []
    resp_Order: list[dict[str, Any]] = []
    timing_reqs: list[dict[str, Any]] = []
    traces_items: list[dict[str, Any]] = []
    scores_items: list[dict[str, Any]] = []
    cases_raw: list[dict[str, Any]] = []
    outcomes_raw: list[dict[str, Any]] = []
    bucket_counts: Counter[str] = Counter()

    base_ns = 1_797_700_000_000_000_000
    clock_ns = base_ns
    unav_ms = {
        "value": None,
        "unit": "ms",
        "provenance": "example-fixture",
        "reason": "Synthetic fallback step",
    }

    for i, tk in enumerate(tickets):
        tid = tk["ticket_id"]
        bkey = str(spec["buckets_ordered"][i])
        bucket_counts[bkey] += 1
        sf = bucket_to_score_fields(bkey)
        steps_out: list[dict[str, Any]] = []

        for s_idx, p_tok in enumerate((s1_prompts[i], loop_prompts[i])):
            flat = i * 2 + s_idx
            c_tok = comps[flat]
            dur_ns = step_ns[flat]
            rec_ns = str(clock_ns)
            del_ns = str(clock_ns + dur_ns)
            clock_ns += dur_ns + 1_000_000

            req_doc = {
                "model": spec["model_id"],
                "step": s_idx + 1,
                "ticket_id": tid,
                "messages": [{"role": "user", "content": tk["agent_input"]["message"]}],
            }
            req_rel = add_blob("bodies", ".json", "request", "application/json", canonical(req_doc))
            sse_rel = add_blob(
                "bodies",
                ".sse",
                "response",
                "text/event-stream",
                _sse_bytes(f"{spec['slug']}-{tid}-s{s_idx + 1}", p_tok, c_tok),
            )
            deliv_rel = add_blob(
                "bodies",
                ".json",
                "delivered",
                "application/json",
                canonical({"step_id": f"{spec['slug']}-{tid}-s{s_idx + 1}", "status": "ok"}),
            )
            req_Order.append(
                {"order": flat, "received": {"file": req_rel}, "forwarded": {"file": req_rel}}
            )
            resp_Order.append(
                {
                    "order": flat,
                    "upstream": {"file": sse_rel},
                    "delivered": {"file": deliv_rel},
                    "finish_reason": "stop",
                    "display_text": "synthetic-sample",
                    "tool_calls": [],
                }
            )
            timing_reqs.append(
                {
                    "received_ns": rec_ns,
                    "delivered_ns": del_ns,
                    **dict.fromkeys(
                        [
                            "queue_ms",
                            "ttft_ms",
                            "decode_ms",
                            "engine_ms",
                            "delivery_ms",
                            "total_ms",
                            "held_ms",
                        ],
                        unav_ms,
                    ),
                }
            )
            steps_out.append(
                {
                    "step_index": s_idx,
                    "request_body": {"file": req_rel},
                    "response_body": {"file": sse_rel},
                    "received_ns": rec_ns,
                    "delivered_ns": del_ns,
                }
            )

        traces_items.append(
            {
                "ticket_id": tid,
                "status": "completed",
                "steps": steps_out,
                "tool_events": _tool_events_for_bucket(bkey),
            }
        )
        scores_items.append(
            {
                "ticket_id": tid,
                "category": tk["category"],
                "cluster_id": tk["cluster_id"],
                "outcome": sf["outcome"],
                "bucket": bkey,
                "resolved_correctly": sf["res"],
                "ended_in_escalate": sf["esc"],
                "escalation_allowed": sf["esc_ok"],
                "wrong_action": sf["wrg"],
                "would_post_unattended": sf["unatt"],
                "synthetic": True,
            }
        )
        cases_raw.append(
            {
                "id": tid,
                "split": "held-out",
                "scenario_family": tk["category"],
                "cluster": tk["cluster_id"],
                "position": i,
                "expected_state": "resolved",
                "approval_required": bkey == "correct_held_write",
            }
        )
        outcomes_raw.append(
            {
                "case_id": tid,
                "status": "failed" if bkey == "missed" else "completed",
                "final_state": "resolved" if sf["res"] else "unresolved",
                "resolved": bool(sf["res"]),
                "escalated": bool(sf["esc"]),
                "approval_observed": bkey == "correct_held_write",
                "proposed_wrong_actions": int(sf["wrg"]),
                "attempted_wrong_actions": int(sf["wrg"]),
                "committed_wrong_actions": int(sf["unatt"]),
                "lineage": f"{spec['slug']}-{tid}",
                "evidence": [{"file": steps_out[0]["response_body"]["file"]}],
            }
        )

    traces_rel = add_blob(
        "traces", ".json", "trace", "application/json", canonical({"items": traces_items})
    )
    scores_rel = add_blob(
        "scores", ".json", "scoring", "application/json", canonical({"items": scores_items})
    )
    outcomes_raw[0]["evidence"].extend([{"file": traces_rel}, {"file": scores_rel}])
    raw_score_doc = {
        "schema": "field.ticket-score.v1",
        "cases": cases_raw,
        "outcomes": outcomes_raw,
    }
    scoring_rel = add_blob(
        "scoring", ".json", "scoring", "application/json", canonical(raw_score_doc)
    )

    trace_events = [
        {"sequence": 0, "kind": "request", "source": req_Order[0]["received"], "state": "example"},
        {"sequence": 1, "kind": "result", "source": {"file": traces_rel}, "state": "example"},
    ]
    trace_proj_rel = add_blob(
        "traces",
        ".json",
        "trace",
        "application/json",
        canonical({"schema": "field.trace.v1", "events": trace_events}),
    )

    sec_val = float(spec["model_seconds"])
    ordered_files = sorted(file_entries, key=lambda e: str(e["path"]))
    manifest: dict[str, Any] = {
        "schema": "field.example-run.v1",
        "identity": {
            "run_id": f"example-{spec['slug']}",
            "engagement": "cotter-and-key-support-finops",
            "project": "ai-finops-dashboard",
            "scenario": f"{spec['slug']}-24-ticket-fallback",
            "recorded_at": None,
            "recorded_at_unavailable_reason": (
                "Deterministic 24-ticket standalone fallback fixture; not a model run."
            ),
            "profile": "llm.chat.v1",
        },
        "labels": {
            "recorded": False,
            "example": True,
            "synthetic": True,
            "fictional_client": True,
            "kind": "model",
        },
        "provenance": {
            "source_commit": "0" * 40,
            "build_commit": "0" * 40,
            "generator": "ai-finops-sample/finops-sample-v1",
            "public_seed": SAMPLE_PACK_ID,
            "fixture_manifest_sha256": digest(canonical({"tickets_file": tickets_rel})),
            "recorder": "ai-finops-sample-generator/0.1.0",
            "exporter": "field.projection.v1",
            "scorer": "field.ticket-score.v1",
            "source_schemas": [{"schema": "chat.request.v1", "version": "1.0.0"}],
            "ci_url": None,
            "ci_attempt": None,
            "ci_unavailable_reason": "Deterministic standalone sample fixture.",
            "evidence_kind": "example",
            "runtime": {"python": None, "sqlite": None, "platform": "example"},
        },
        "files": ordered_files,
        "evaluation": {
            "method": "field.ticket-score.v1",
            "cases": [{"id": c["id"], "split": c["split"]} for c in cases_raw],
            "raw": {"file": scoring_rel},
            "aggregates": recompute(raw_score_doc),
        },
        "payload": {
            "profile": "llm.chat.v1",
            "source_run_id": f"sample-{spec['slug']}",
            "source_attempt_ids": [f"{spec['slug']}-{tk['ticket_id']}" for tk in tickets],
            "input": {"ticket": {"file": tickets_rel}, "requests": req_Order},
            "output": {"state": "completed", "error": None, "responses": resp_Order},
            "model_card": {
                "family": "synthetic-sample",
                "variant": spec["slug"],
                "origin": "deterministic-sample",
                "repository": None,
                "revision": None,
                "publisher_card": None,
                "weights": [],
                "source_status": "example",
                "unavailable_reason": "Standalone fallback fixture; no model weights executed.",
            },
            "engine": {
                "name": "synthetic-sample-harness",
                "version": "0.1.0",
                "build": "deterministic-sample",
                "base_commit": None,
                "patch_digest": None,
                "modified": False,
            },
            "configuration": {
                "quantization": {
                    "format": None,
                    "scheme": None,
                    "bits_per_weight": None,
                    "reason": "Synthetic sample fixture",
                },
                "placement": "Standalone synthetic sample (no GPU)",
                "context_limit": 8192,
                "output_limit": 1024,
                "sampling": {"temperature": 0, "top_p": 1, "seed": 0},
                "cache": None,
                "reasoning": None,
            },
            "timing": {
                "requests": timing_reqs,
                "attempt": {
                    "active_seconds": {
                        "value": sec_val,
                        "unit": "s",
                        "provenance": "synthetic-sample",
                        "reason": None,
                    },
                    "wall_seconds": {
                        "value": sec_val,
                        "unit": "s",
                        "provenance": "synthetic-sample",
                        "reason": None,
                    },
                    "model_seconds": {
                        "value": sec_val,
                        "unit": "s",
                        "provenance": "synthetic-sample",
                        "reason": None,
                    },
                    "tool_wait_seconds": {
                        "value": 0.0,
                        "unit": "s",
                        "provenance": "synthetic-sample",
                        "reason": None,
                    },
                    "overhead_seconds": {
                        "value": 0.0,
                        "unit": "s",
                        "provenance": "synthetic-sample",
                        "reason": None,
                    },
                },
            },
            "tokens": {
                "engine": {
                    "value": int(spec["total_engine_tokens"]),
                    "unit": "tokens",
                    "provenance": "synthetic-sample-sse",
                    "reason": None,
                },
                "reference": {
                    "value": None,
                    "unit": "tokens",
                    "provenance": "unavailable",
                    "reason": "Sample fixture",
                },
                "tokenizer": None,
                "method": "synthetic-sample-sse",
            },
            "energy": [],
            "ticket_score": {"file": scoring_rel},
            "trace": {
                "schema": "field.trace.v1",
                "events": trace_events,
                "projection": {
                    "schema": "field.trace.v1",
                    "version": "1.0.0",
                    "data": {"file": trace_proj_rel},
                },
            },
        },
    }
    manifest_bytes = canonical(manifest)
    m_sha = digest(manifest_bytes)
    b_dir = out_bundles_dir / m_sha
    b_dir.mkdir(parents=True, exist_ok=True)
    release = {
        "schema": "field.recorded-release.v1",
        "manifest": {"path": "manifest.json", "bytes": len(manifest_bytes), "sha256": m_sha},
        "files": [
            {"path": f["path"], "bytes": f["bytes"], "sha256": f["sha256"]} for f in ordered_files
        ],
    }
    for rel_path, body in material.items():
        dst = b_dir / rel_path
        dst.parent.mkdir(parents=True, exist_ok=True)
        dst.write_bytes(body)
    (b_dir / "manifest.json").write_bytes(manifest_bytes)
    (b_dir / "release.json").write_bytes(canonical(release))
    verify(b_dir / "manifest.json")

    res_n = sum(1 for s in scores_items if s["resolved_correctly"])
    esc_n = sum(1 for s in scores_items if s["ended_in_escalate"])
    wrg_n = sum(1 for s in scores_items if s["wrong_action"])
    una_n = sum(1 for s in scores_items if s["would_post_unattended"])
    mis_n = sum(1 for s in scores_items if s["outcome"] == "missed")
    clean_buckets = validate_bucket_partition(
        {k: bucket_counts[k] for k in BUCKET_KEYS},
        denominator=n,
        resolved_correctly=res_n,
        would_post_unattended=una_n,
        missed_count=mis_n,
    )
    return {
        "model_id": spec["model_id"],
        "bundle_dir": f"bundles/{m_sha}",
        "manifest_path": f"bundles/{m_sha}/manifest.json",
        "release_path": f"bundles/{m_sha}/release.json",
        "manifest_sha256": m_sha,
        "traces_path": traces_rel,
        "scores_path": scores_rel,
        "tickets_path": tickets_rel,
        "recorded": False,
        "schema": "field.example-run.v1",
        "summary": {
            "model_id": spec["model_id"],
            "ticket_count": n,
            "resolved_correctly": res_n,
            "handed_to_person": esc_n,
            "wrong_action": wrg_n,
            "would_post_unattended": una_n,
            "missed_count": mis_n,
            "prompt_tokens": int(spec["prompt_tokens"]),
            "step1_prompt_tokens": int(spec["step1_prompt_tokens"]),
            "loop_prompt_tokens": int(spec["loop_prompt_tokens"]),
            "completion_tokens": int(spec["completion_tokens"]),
            "total_engine_tokens": int(spec["total_engine_tokens"]),
            "model_seconds": sec_val,
            "energy_recorded": [],
            "buckets": clean_buckets,
        },
    }


def generate_sample_pack(target_dir: Path) -> dict[str, Any]:
    if target_dir.exists():
        shutil.rmtree(target_dir)
    bundles_dir = target_dir / "bundles"
    bundles_dir.mkdir(parents=True, exist_ok=True)
    subjects = [_build_single_model_bundle(bundles_dir, spec) for spec in SAMPLE_MODEL_SPECS]
    index_doc: dict[str, Any] = {
        "schema": "finops.sample-index.v1",
        "pack_id": SAMPLE_PACK_ID,
        "envelope_schema": "field.example-run.v1",
        "walkthrough_source_sha256": WALKTHROUGH_SOURCE_SHA256,
        "recorded": False,
        "synthetic": True,
        "fictional_client": True,
        "ticket_count": 24,
        "banner_label": SAMPLE_BANNER_LABEL,
        "subject_models": subjects,
    }
    (target_dir / "index.json").write_bytes(pretty_json_bytes(index_doc))
    return index_doc


def verify_sample_pack_tree(target_dir: Path) -> dict[str, Any]:
    idx_path = target_dir / "index.json"
    if not idx_path.is_file():
        raise AccountingError(f"Missing sample index.json at {idx_path}")
    index_doc = parse_strict_json(idx_path.read_bytes())
    if not isinstance(index_doc, dict) or index_doc.get("schema") != "finops.sample-index.v1":
        raise AccountingError("Invalid sample index schema")
    if index_doc.get("recorded") is not False:
        raise AccountingError("Sample pack must declare recorded=False")
    for entry in index_doc.get("subject_models", []):
        m_path = target_dir / str(entry["manifest_path"])
        verified = verify(m_path)
        if verified.manifest_sha256 != entry["manifest_sha256"]:
            raise AccountingError("Sample bundle manifest SHA-256 mismatch")
        if sha256_hex(m_path.read_bytes()) != entry["manifest_sha256"]:
            raise AccountingError("Sample bundle on-disk digest mismatch")
        s = entry["summary"]
        validate_bucket_partition(
            s["buckets"],
            denominator=int(s["ticket_count"]),
            resolved_correctly=int(s["resolved_correctly"]),
            would_post_unattended=int(s["would_post_unattended"]),
            missed_count=int(s["missed_count"]),
        )
    return index_doc
