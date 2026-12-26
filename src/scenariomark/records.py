"""Validate the public JSONL format without repairing, imputing or skipping forecasts."""

from __future__ import annotations

import json
import re
from collections.abc import Iterable, Iterator
from datetime import datetime, timezone
from typing import Any

from .scoring import Scenario, _number, _ordered, _text

_STAMP = re.compile(
    r"[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}(?:\.[0-9]{1,6})?"
    r"(?:Z|[+-](?:[01][0-9]|2[0-3]):[0-5][0-9])"
)


def utc(value: object) -> str:
    """Return a fixed-width UTC timestamp, suitable for chronological sorting."""
    if isinstance(value, str) and _STAMP.fullmatch(value):
        try:
            dt = datetime.fromisoformat(value.replace("Z", "+00:00"))
            return (
                dt.astimezone(timezone.utc)
                .isoformat(timespec="microseconds")
                .replace("+00:00", "Z")
            )
        except (ValueError, OverflowError):
            pass
    raise ValueError("expected timestamp with time zone, e.g. 2026-01-01T00:00:00Z")


def _keys(obj: Any, required: set[str], optional: set[str]) -> None:
    if not isinstance(obj, dict) or not all(isinstance(k, str) for k in obj):
        raise ValueError("expected a JSON object")
    if missing := required - obj.keys():
        raise ValueError(f"missing fields: {sorted(missing)!r}")
    if extras := obj.keys() - required - optional:
        raise ValueError(f"unknown fields: {sorted(extras)!r}")


def parse(row: dict[str, Any]) -> tuple[str, str, str | None, float | None, tuple[Scenario, ...]]:
    _keys(row, {"id", "issued_at", "scenarios"}, {"resolved_at", "actual"})
    key = _text(row["id"], "id")
    issued = utc(row["issued_at"])
    resolved = actual = None
    if (row.get("resolved_at") is None) != (row.get("actual") is None):
        raise ValueError("supply resolved_at and actual together")
    if row.get("resolved_at") is not None:
        resolved = utc(row["resolved_at"])
        if resolved <= issued:
            raise ValueError("resolved_at must follow issued_at")
        actual = _number(row["actual"], "actual")
    if not isinstance(row["scenarios"], list):
        raise ValueError("scenarios must be an array")
    entries = []
    for item in row["scenarios"]:
        _keys(item, {"label", "probability", "target"}, set())
        entries.append(Scenario(**item))
    return key, issued, resolved, actual, _ordered(entries)


def _unique(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    obj = {}
    for key, value in pairs:
        if key in obj:
            raise ValueError(f"duplicate JSON key: {key!r}")
        obj[key] = value
    return obj


def read_jsonl(lines: Iterable[str]) -> Iterator[dict[str, Any]]:
    """Decode UTF-8 JSON Lines, ignoring blank lines and rejecting duplicate keys."""
    for number, line in enumerate(lines, start=1):
        if not line.strip():
            continue
        try:
            obj = json.loads(line, object_pairs_hook=_unique)
            if not isinstance(obj, dict):
                raise ValueError("expected a JSON object")
        except (ValueError, RecursionError) as error:
            raise ValueError(f"line {number}: {error}") from error
        yield obj
