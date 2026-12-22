"""Slice 7 tests: README.md, case-study-draft.md, fact parity, and lowercase hardware rule."""

from __future__ import annotations

import re
from pathlib import Path

from ai_finops.canonical import parse_strict_json

ROOT = Path(__file__).resolve().parent.parent


def test_readme_and_case_study_match_compiled_ledger() -> None:
    readme_path = ROOT / "README.md"
    case_path = ROOT / "docs/case-study-draft.md"
    assert readme_path.is_file()
    assert case_path.is_file()

    readme = readme_path.read_text(encoding="utf-8")
    case_study = case_path.read_text(encoding="utf-8")
    ledger = parse_strict_json((ROOT / "projections/srh-run2.finops.v1.json").read_bytes())
    q8, nemo, q14 = ledger["models"]

    required_tokens = [
        "Demo · fictional client",
        "Cotter & Key",
        "one 12 GB RTX 5070",
        "payload.energy = []",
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
    for doc_name, text in [("README.md", readme), ("case-study-draft.md", case_study)]:
        assert "(review only)" not in text, f"{doc_name} leaked review-only marker"
        for tok in required_tokens:
            assert tok in text, f"{doc_name} missing verified fact {tok!r}"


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
