"""Tariff schedule loader and counterfactual honesty validator (finops.tariffs.v1)."""

from __future__ import annotations

from datetime import date
from pathlib import Path
from typing import Any

from ai_finops.canonical import AccountingError, parse_strict_json, sha256_hex, validate_schema


def _validate_iso_date(raw_date: str) -> None:
    try:
        date.fromisoformat(raw_date)
    except ValueError as exc:
        raise AccountingError(f"Invalid tariff ISO date {raw_date!r}") from exc


def validate_tariffs_doc(doc: dict[str, Any]) -> None:
    validate_schema(doc, "finops.tariffs.v1.json")
    _validate_iso_date(str(doc["as_of"]))

    seen_ids: set[str] = set()
    seen_slugs: set[str] = set()
    for row in doc["tariffs"]:
        tid = str(row["id"])
        slug = str(row["provider_slug"])
        if tid in seen_ids:
            raise AccountingError(f"Duplicate tariff id: {tid!r}")
        if slug in seen_slugs:
            raise AccountingError(f"Duplicate tariff provider_slug: {slug!r}")
        seen_ids.add(tid)
        seen_slugs.add(slug)
        _validate_iso_date(str(row["as_of"]))
        if row["as_of"] != doc["as_of"]:
            raise AccountingError(f"Tariff {tid!r} as_of {row['as_of']!r} != {doc['as_of']!r}")
        if row["counterfactual_kind"] != "list_price_token_equivalent":
            raise AccountingError(f"Tariff {tid!r} missing list_price_token_equivalent rule")
        if row["provenance"] != "published_tariff":
            raise AccountingError(f"Tariff {tid!r} provenance must be published_tariff")


def load_and_verify_tariffs(
    path: Path,
    *,
    expected_sha256: str | None = None,
) -> tuple[dict[str, Any], str]:
    if not path.is_file() or path.is_symlink():
        raise AccountingError(f"Tariff file missing or symlink: {path}")
    raw_bytes = path.read_bytes()
    actual_sha = sha256_hex(raw_bytes)
    if expected_sha256 is not None and actual_sha != expected_sha256:
        raise AccountingError(
            f"Tariff SHA-256 mismatch: expected {expected_sha256}, got {actual_sha}"
        )
    parsed = parse_strict_json(raw_bytes)
    if not isinstance(parsed, dict):
        raise AccountingError("Tariff root must be a JSON object")
    validate_tariffs_doc(parsed)
    return parsed, actual_sha
