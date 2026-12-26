"""Shared failure categories and canonical JSON for the UI-independent core."""

from __future__ import annotations

from datetime import datetime, timezone
from hashlib import sha256
import json
import math
from typing import Any


class StudioError(Exception):
    """A bounded, actionable operation failure with a stable CLI exit code."""

    def __init__(self, code: int, reason: str, message: str, *,
                 field: str | None = None, data: dict | None = None) -> None:
        super().__init__(message)
        self.code = code
        self.reason = reason
        self.field = field
        self.data = data or {}


def utc_now() -> str:
    """Return an ISO-8601 UTC timestamp for operational records."""
    return datetime.now(timezone.utc).isoformat()


def canonical(value: Any) -> bytes:
    """Encode JSON deterministically as UTF-8 with no trailing newline."""
    return json.dumps(value, sort_keys=True, ensure_ascii=False,
                      separators=(",", ":"), allow_nan=False).encode("utf-8")


def digest(content: bytes) -> str:
    """Return the lowercase integrity digest of these exact bytes."""
    return sha256(content).hexdigest()


def strict_json(raw: bytes, *, source: str, maximum: int = 1_048_576) -> Any:
    """Decode bounded UTF-8 JSON with duplicate, numeric and depth checks."""
    def object_pairs(pairs: list[tuple[str, Any]]) -> dict:
        result = {}
        for key, value in pairs:
            if key in result:
                raise ValueError("duplicate member")
            result[key] = value
        return result

    def incompatible_number(_: str) -> None:
        raise ValueError("non-finite number")

    def validate(value: Any, depth: int = 0) -> None:
        if depth > 40:
            raise ValueError("nesting exceeds 40 levels")
        if isinstance(value, float) and not math.isfinite(value):
            raise ValueError("non-finite number")
        if isinstance(value, str):
            value.encode("utf-8")
        if isinstance(value, dict):
            for key, item in value.items():
                validate(key, depth + 1)
                validate(item, depth + 1)
        if isinstance(value, list):
            for item in value:
                validate(item, depth + 1)

    if len(raw) > maximum:
        raise StudioError(2, "json-size", f"{source} exceeds {maximum} bytes.")
    try:
        value = json.loads(raw.decode("utf-8"), object_pairs_hook=object_pairs,
                           parse_constant=incompatible_number)
        validate(value)
        return value
    except (ValueError, RecursionError) as exc:
        raise StudioError(2, "invalid-json", f"Invalid UTF-8 JSON in {source}.") from exc


def read_json(path: Any, *, maximum: int = 1_048_576) -> Any:
    """Read a JSON file without allocating more than the input limit."""
    with path.open("rb") as source:
        return strict_json(source.read(maximum + 1), source=path.name, maximum=maximum)
