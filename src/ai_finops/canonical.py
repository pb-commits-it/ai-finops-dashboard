"""Canonical JSON serialization, SHA-256 digests, and JSON Schema validation."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path
from typing import Any

from jsonschema import Draft202012Validator, FormatChecker

SCHEMA_DIR = Path(__file__).resolve().parent / "schemas"


class AccountingError(ValueError):
    """Raised when a FinOps conservation, provenance, or integrity invariant fails."""


def _reject_duplicate_keys(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    out: dict[str, Any] = {}
    for key, val in pairs:
        if key in out:
            raise AccountingError(f"Duplicate JSON key forbidden: {key!r}")
        out[key] = val
    return out


def _reject_nonfinite(token: str) -> Any:
    raise AccountingError(f"Non-finite JSON constant forbidden: {token!r}")


def parse_strict_json(raw: str | bytes) -> Any:
    text = raw.decode("utf-8", errors="strict") if isinstance(raw, bytes) else raw
    try:
        return json.loads(
            text,
            object_pairs_hook=_reject_duplicate_keys,
            parse_constant=_reject_nonfinite,
        )
    except AccountingError:
        raise
    except Exception as exc:
        raise AccountingError(f"Invalid strict JSON: {exc}") from exc


def canonical_json_bytes(value: Any) -> bytes:
    text = json.dumps(
        value,
        sort_keys=True,
        separators=(",", ":"),
        ensure_ascii=False,
        allow_nan=False,
    )
    return (text + "\n").encode("utf-8")


def pretty_json_bytes(value: Any) -> bytes:
    text = json.dumps(
        value,
        indent=2,
        ensure_ascii=False,
        allow_nan=False,
    )
    return (text + "\n").encode("utf-8")


def sha256_hex(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def validate_schema(value: Any, schema_filename: str) -> None:
    schema_path = SCHEMA_DIR / schema_filename
    schema_doc = parse_strict_json(schema_path.read_bytes())
    validator = Draft202012Validator(schema_doc, format_checker=FormatChecker())
    errors = sorted(validator.iter_errors(value), key=lambda err: list(err.absolute_path))
    if errors:
        first = errors[0]
        loc = ".".join(str(p) for p in first.absolute_path) or "<root>"
        raise AccountingError(f"Schema {schema_filename} failed at {loc}: {first.message}")
