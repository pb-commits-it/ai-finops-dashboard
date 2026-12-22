"""Slice 4 tests: FinOps compiler, conservation verifier, golden vectors, and tamper suite."""

from __future__ import annotations

import copy
import shutil
from pathlib import Path

import pytest

from ai_finops.canonical import AccountingError, parse_strict_json
from ai_finops.cli import main
from ai_finops.compile import compile_sample_ledger
from ai_finops.verify import verify_all, verify_ledger_document

ROOT = Path(__file__).resolve().parent.parent
LEDGER_PATH = ROOT / "projections/srh-run2.finops.v1.json"
RECEIPT_PATH = ROOT / "projections/srh-run2.receipt.v1.json"
GOLDEN_PATH = ROOT / "projections/golden-vectors.v1.json"
SAMPLE_LEDGER_PATH = ROOT / "samples/finops-sample-v1/finops.ledger.v1.json"
TARIFFS_PATH = ROOT / "tariffs/cloud-pricing.v1.json"
SOURCES_PATH = ROOT / "sources/p10-bundles.v1.json"


def test_compiled_recorded_ledger_exact_numbers_and_conservation() -> None:
    report = verify_all(
        ledger_path=LEDGER_PATH,
        receipt_path=RECEIPT_PATH,
        tariffs_path=TARIFFS_PATH,
        sources_path=SOURCES_PATH,
        sample_dir=ROOT / "samples/finops-sample-v1",
        golden_path=GOLDEN_PATH,
    )
    assert report["status"] == "OK"
    assert report["recorded_total_sse_bodies"] == 3006
    assert report["recorded_total_tokens"] == 4_847_233

    ledger = parse_strict_json(LEDGER_PATH.read_bytes())
    models = {m["model_id"]: m for m in ledger["models"]}
    q8 = models["Qwen3-8B"]
    nemo = models["Mistral-Nemo-Instruct-2407"]
    q14 = models["Qwen3-14B"]

    assert q8["total_engine_tokens"] == 1_826_034
    assert q8["finops_policy_v1"]["net_desk_usd"] == 5917.52
    assert q8["finops_gated_writes"]["net_desk_usd"] == 1073.72

    assert nemo["total_engine_tokens"] == 1_408_075
    assert nemo["finops_policy_v1"]["net_desk_usd"] == 2890.85
    assert nemo["finops_gated_writes"]["net_desk_usd"] == 1126.25

    assert q14["total_engine_tokens"] == 1_613_124
    assert q14["tokens_per_resolved"] == 7138
    assert q14["gpu_sec_per_resolved"] == 3.48
    assert q14["finops_policy_v1"]["net_desk_usd"] == 2769.63
    assert q14["finops_gated_writes"]["net_desk_usd"] == 676.23
    assert q14["finops_gated_writes"]["loaded_per_resolved_usd"] == 2.99
    assert q14["finops_gated_writes"]["savings_vs_human_pct"] == 53.0
    assert len(ledger["featured_tickets"]) == 8
    assert main(["verify", "--strict"]) == 0


def test_standalone_sample_ledger_recompiles_identically() -> None:
    recompiled = compile_sample_ledger(
        sample_dir=ROOT / "samples/finops-sample-v1",
        tariffs_path=TARIFFS_PATH,
    )
    committed = parse_strict_json(SAMPLE_LEDGER_PATH.read_bytes())
    assert recompiled == committed


def test_tamper_cases_fail_closed(tmp_path: Path) -> None:
    tariffs_doc = parse_strict_json(TARIFFS_PATH.read_bytes())
    ledger = parse_strict_json(LEDGER_PATH.read_bytes())

    # 1. Flipped step token count breaks token conservation
    bad_tok = copy.deepcopy(ledger)
    bad_tok["models"][2]["tickets_ledger"][0]["steps"][0]["p"] += 1
    with pytest.raises(AccountingError, match="token"):
        verify_ledger_document(bad_tok, tariffs_doc["tariffs"])

    # 2. Altered step monotonic nanoseconds breaks duration conservation
    bad_ns = copy.deepcopy(ledger)
    bad_ns["models"][2]["tickets_ledger"][0]["steps"][0]["ns"] += 50_000_000
    with pytest.raises(AccountingError, match=r"duration|ns"):
        verify_ledger_document(bad_ns, tariffs_doc["tariffs"])

    # 3. Mutated bucket assignment breaks 8-bucket / outcome conservation
    bad_bkt = copy.deepcopy(ledger)
    bad_bkt["models"][0]["tickets_ledger"][0]["bucket"] = "wrong_unattended"
    with pytest.raises(AccountingError):
        verify_ledger_document(bad_bkt, tariffs_doc["tariffs"])

    # 4. Fabricated measured energy provenance when energy_recorded == []
    bad_eng = copy.deepcopy(ledger)
    bad_eng["provenance_contract"]["energy_provenance"] = "measured"
    with pytest.raises(AccountingError, match=r"measured|energy"):
        verify_ledger_document(bad_eng, tariffs_doc["tariffs"])

    # 5. Tampered ledger file (same byte length, flipped byte) invalidates receipt SHA-256
    proj_copy = tmp_path / "proj"
    proj_copy.mkdir()
    tampered_ledger_path = proj_copy / "srh-run2.finops.v1.json"
    tampered_receipt_path = proj_copy / "srh-run2.receipt.v1.json"
    shutil.copy2(RECEIPT_PATH, tampered_receipt_path)
    orig_bytes = LEDGER_PATH.read_bytes()
    tampered_bytes = orig_bytes.replace(b'"threshold_cents": 50000', b'"threshold_cents": 50001', 1)
    assert len(tampered_bytes) == len(orig_bytes)
    tampered_ledger_path.write_bytes(tampered_bytes)
    with pytest.raises(AccountingError, match=r"SHA-256|byte"):
        verify_all(
            ledger_path=tampered_ledger_path,
            receipt_path=tampered_receipt_path,
            tariffs_path=TARIFFS_PATH,
            sources_path=SOURCES_PATH,
            sample_dir=ROOT / "samples/finops-sample-v1",
            golden_path=GOLDEN_PATH,
        )
