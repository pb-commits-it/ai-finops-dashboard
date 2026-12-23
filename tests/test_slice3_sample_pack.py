"""Slice 3 tests: deterministic 24-ticket field.example-run.v1 standalone sample pack."""

from __future__ import annotations

import shutil
from pathlib import Path

import pytest
from fieldkit.common import InvalidArtifact
from fieldkit.recorded import verify as verify_recorded_bundle

from ai_finops.accounting import DEFAULT_SCENARIO_PARAMS, compute_annual_projection
from ai_finops.canonical import AccountingError, parse_strict_json
from ai_finops.cli import main
from ai_finops.sample_gen import generate_sample_pack, verify_sample_pack_tree
from ai_finops.tariffs import load_and_verify_tariffs

ROOT = Path(__file__).resolve().parent.parent
SAMPLE_DIR = ROOT / "samples/finops-sample-v1"


def test_committed_sample_pack_passes_fieldkit_recorded_verify() -> None:
    index_doc = verify_sample_pack_tree(SAMPLE_DIR)
    assert index_doc["schema"] == "finops.sample-index.v1"
    assert index_doc["recorded"] is False
    assert index_doc["ticket_count"] == 24
    assert len(index_doc["subject_models"]) == 3

    for entry in index_doc["subject_models"]:
        manifest_path = SAMPLE_DIR / entry["manifest_path"]
        verified = verify_recorded_bundle(manifest_path)
        assert verified.manifest_sha256 == entry["manifest_sha256"]
        assert verified.manifest["schema"] == "field.example-run.v1"
        assert verified.manifest["labels"]["recorded"] is False
        assert verified.manifest["labels"]["example"] is True
        assert verified.manifest["payload"]["energy"] == []


def test_sample_pack_byte_deterministic_regeneration(tmp_path: Path) -> None:
    regen_dir = tmp_path / "finops-sample-v1"
    generate_sample_pack(regen_dir)
    committed_idx = parse_strict_json((SAMPLE_DIR / "index.json").read_bytes())
    regen_idx = parse_strict_json((regen_dir / "index.json").read_bytes())
    assert regen_idx == committed_idx
    assert main(["sample", "--check"]) == 0


def test_sample_pack_tamper_fails_closed(tmp_path: Path) -> None:
    copy_dir = tmp_path / "tampered-sample"
    shutil.copytree(SAMPLE_DIR, copy_dir)
    index_doc = parse_strict_json((copy_dir / "index.json").read_bytes())
    first_bundle = copy_dir / index_doc["subject_models"][0]["bundle_dir"]
    sse_files = list((first_bundle / "bodies").glob("*.sse"))
    assert sse_files
    sse_files[0].write_bytes(sse_files[0].read_bytes() + b"\n")
    with pytest.raises((InvalidArtifact, AccountingError)):
        verify_sample_pack_tree(copy_dir)


def test_sample_large_14b_matches_steer_ce1_annual_figure() -> None:
    index_doc = parse_strict_json((SAMPLE_DIR / "index.json").read_bytes())
    large_entry = index_doc["subject_models"][2]
    assert large_entry["model_id"] == "sample-large-14b (synthetic)"
    tariffs_doc, _ = load_and_verify_tariffs(ROOT / "tariffs/cloud-pricing.v1.json")
    ann = compute_annual_projection(
        large_entry["summary"],
        {**DEFAULT_SCENARIO_PARAMS, "gate_under_500": True},
        tariffs_doc["tariffs"][2],
    )
    assert round(ann["annual_net_desk_usd"]) == 82585
