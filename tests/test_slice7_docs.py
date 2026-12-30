"""Slice 7 tests: README.md, case-study-draft.md, fact parity, and lowercase hardware rule."""

from __future__ import annotations

import re
from pathlib import Path

from ai_finops.accounting import DEFAULT_SCENARIO_PARAMS, compute_annual_projection
from ai_finops.canonical import parse_strict_json
from ai_finops.controls import run_accounting_controls
from ai_finops.tariffs import load_and_verify_tariffs

ROOT = Path(__file__).resolve().parent.parent


def test_readme_and_case_study_match_compiled_ledger() -> None:
    readme_path = ROOT / "README.md"
    case_path = ROOT / "docs/case-study-draft.md"
    arch_path = ROOT / "docs/architecture.md"
    assert readme_path.is_file()
    assert case_path.is_file()
    assert arch_path.is_file()

    readme = readme_path.read_text(encoding="utf-8")
    case_study = case_path.read_text(encoding="utf-8")
    arch = arch_path.read_text(encoding="utf-8")
    ledger = parse_strict_json((ROOT / "projections/srh-run2.finops.v1.json").read_bytes())
    q8, nemo, q14 = ledger["models"]

    required_tokens = [
        "Demo · fictional client",
        "Cotter & Key",
        "one 12 GB RTX 5070",
        "payload.energy = []",
        "Policy v1 (ungated)",
        "Project 7 write-gated desk (modelled)",
        "not deployed yet",
        "$2.01",
        "$2.51",
        "48%",
        "58%",
        q8["manifest_sha256"],
        nemo["manifest_sha256"],
        q14["manifest_sha256"],
        f"{q8['total_engine_tokens']:,}",
        f"{nemo['total_engine_tokens']:,}",
        f"{q14['total_engine_tokens']:,}",
        f"{q14['tokens_per_resolved']:,}",
        f"${q14['finops_gated_writes']['net_desk_usd']:,.2f}",
        f"${q14['finops_gated_writes']['loaded_per_resolved_usd']:.2f}",
        "-53.0%",
    ]
    forbidden_phrases = [
        "(review only)",
        "decoded fastest",
        "Decoded fastest",
        "saving $92,925",
        "five CI negative controls",
        "five offline negative controls",
        "Project 7's `1.5 min` approval gate",
        "Project 7's 1.5 min approval gate",
    ]
    for doc_name, text in [("README.md", readme), ("case-study-draft.md", case_study)]:
        for bad in forbidden_phrases:
            assert bad not in text, f"{doc_name} contains forbidden phrase {bad!r}"
        for tok in required_tokens:
            assert tok in text, f"{doc_name} missing verified fact {tok!r}"

    for bad in forbidden_phrases:
        assert bad not in arch, f"architecture.md contains forbidden phrase {bad!r}"

    # README names all three models' remediation totals
    for rem in ("$1,950", "$2,340", "$5,265"):
        assert rem in readme, f"README.md missing remediation figure {rem}"

    # Case study enforces incident breakdown, engine throughput, negative controls, and Scenario
    assert (
        "24 unauthorized credits ($5,630.78 proposed) and 57 unauthorized returns "
        "(81 incidents × $65 remediation = $5,265)"
    ) in case_study
    assert "engine throughput" in case_study.lower()
    assert f"`{q14['tokens_per_second']}` on `Qwen3-14B`" in case_study
    assert f"`{nemo['tokens_per_second']}` on `Mistral-Nemo-Instruct-2407`" in case_study
    assert "six offline negative controls" in case_study
    assert "### Scenario" in case_study
    assert (
        "scenario at 100 synthetic tickets/day: $175,200/yr human-only vs $82,275/yr modelled"
        in case_study.lower()
    )


def test_lowercase_hardware_phrase_across_public_files() -> None:
    files = [
        ROOT / "README.md",
        ROOT / "docs/architecture.md",
        ROOT / "docs/architecture.svg",
        ROOT / "docs/case-study-draft.md",
        *sorted((ROOT / "docs/adr").glob("*.md")),
        *sorted((ROOT / "web/src").rglob("*.tsx")),
    ]
    bad_cap_re = re.compile(r"\bOne 12 GB RTX 5070\b")
    for p in files:
        txt = p.read_text(encoding="utf-8")
        assert not bad_cap_re.search(txt), f"Capitalized 'One 12 GB RTX 5070' found in {p}"
        for m in re.finditer(r"RTX\s*5070", txt):
            start = max(0, m.start() - 12)
            window = txt[start : m.end()]
            assert "one 12 GB RTX 5070" in window, (
                f"Non-canonical RTX 5070 phrasing in {p}: {window!r}"
            )


def test_no_hosted_ci_copy_in_public_docs_and_method_ui() -> None:
    hosted_ci_phrases = [
        "GitHub Actions",
        "in CI",
        "offline/CI",
        "CI pipelines",
        "CI negative controls",
        "CI negative accounting controls",
        "CI job",
        "FULLSTACK CI",
        "fail CI",
        "CI build",
        "and CI",
        "CI proves",
        "BUILD &amp; CI",
    ]
    targets = [
        ROOT / "README.md",
        ROOT / "docs/architecture.md",
        ROOT / "docs/case-study-draft.md",
        ROOT / "docs/architecture.svg",
        *sorted((ROOT / "docs/adr").glob("*.md")),
        ROOT / "web/src/pages/MethodApp.tsx",
    ]
    for path in targets:
        text = path.read_text(encoding="utf-8")
        for phrase in hosted_ci_phrases:
            assert phrase not in text, (
                f"{path.relative_to(ROOT)} contains hosted-CI phrase {phrase!r}"
            )


def test_f5_numbers_and_adr004_controls_match_ledger_and_controls_module() -> None:
    ledger = parse_strict_json((ROOT / "projections/srh-run2.finops.v1.json").read_bytes())
    _q8, _nemo, q14 = ledger["models"]
    expected_q14_sec = f"{q14['model_seconds']:.3f}"
    assert expected_q14_sec == "785.400"

    # F5a: Qwen3-14B GPU seconds standardized to 785.400 across docs and MethodApp.
    for rel in (
        "README.md",
        "docs/architecture.md",
        "docs/case-study-draft.md",
        "web/src/pages/MethodApp.tsx",
    ):
        text = (ROOT / rel).read_text(encoding="utf-8")
        assert expected_q14_sec in text, f"{rel} missing canonical {expected_q14_sec}"
        assert "785.401" not in text, f"{rel} still contains drifted 785.401"

    # F5b: Annual local GPU vs cloud API figures in case-study-draft.md match accounting.py.
    tariffs_doc, _ = load_and_verify_tariffs(ROOT / "tariffs/cloud-pricing.v1.json")
    tariffs_by_id = {t["id"]: t for t in tariffs_doc["tariffs"]}
    ann = compute_annual_projection(
        q14,
        {**DEFAULT_SCENARIO_PARAMS, "gate_under_500": True},
        tariffs_by_id["open-qwen14b"],
    )
    case_study = (ROOT / "docs/case-study-draft.md").read_text(encoding="utf-8")
    expected_gpu = f"${ann['annual_gpu_inference_usd']:.2f}/yr"
    expected_api = f"${ann['annual_cloud_api_usd']:.2f}/yr"
    assert expected_gpu == "$4.11/yr" and expected_api == "$24.22/yr"
    assert expected_gpu in case_study
    assert expected_api in case_study
    assert "$4.12/yr" not in case_study
    assert "$24.21/yr" not in case_study

    # F5c: ADR 004 controls --check clause names exact six controls.py negative controls;
    # MethodApp terminal output reports the exact negative control count.
    receipt = run_accounting_controls(ROOT / "tariffs/cloud-pricing.v1.json")
    control_ids = [c["id"] for c in receipt["negative_controls"]]
    assert len(control_ids) == 6

    adr004 = (ROOT / "docs/adr/004-eight-bucket-partition-and-controls.md").read_text(
        encoding="utf-8"
    )
    controls_lines = [line for line in adr004.splitlines() if "controls --check" in line]
    assert len(controls_lines) == 1
    assert "bucket non-conservation" not in controls_lines[0]
    for cid in control_ids:
        assert cid in adr004, f"ADR 004 missing negative control {cid!r}"
    assert "validate_bucket_partition()" in adr004

    method_text = " ".join(
        (ROOT / "web/src/pages/MethodApp.tsx").read_text(encoding="utf-8").split()
    )
    assert f"{len(control_ids)} negative tamper controls" in method_text
    assert "5 negative tamper controls" not in method_text
