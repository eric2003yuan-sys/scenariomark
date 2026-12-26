"""Paired three-category comparisons with explicit row-level coverage and provenance."""

from __future__ import annotations

import csv
import re
from collections import Counter
from dataclasses import asdict
from datetime import date
from math import fsum, isfinite
from pathlib import Path
from statistics import fmean
from typing import Any

from .records import utc
from .scoring import ROLES, Scenario, _number, _text, score

Row = dict[str, Any]
PathLike = str | Path
_NUMERIC = re.compile(r"[+-]?(?:[0-9]+(?:\.[0-9]*)?|\.[0-9]+)(?:[eE][+-]?[0-9]+)?")
_FORECAST = ["event_id", "event_date", "p_low", "p_mid", "p_high"]
_ACTUAL = ["event_id", "event_date", "actual"]


def _parse_num(value: str) -> float | None:
    if not _NUMERIC.fullmatch(value):
        return None
    number = float(value)
    return number if isfinite(number) else None


def _check_values(row: Row, forecast: bool, allow_rounding: bool) -> None:
    raw = row["raw"]
    values = [_parse_num(v) for v in raw]
    if not forecast:
        row["actual"] = values[0]
        if values[0] is None:
            row["errors"].append("invalid_actual")
        return

    if any(x is None or not 0 <= x <= 1 for x in values):
        row["errors"].append("invalid_probability")
        return
    p = [x for x in values if x is not None]
    total = fsum(p)
    row["sum"] = total
    gap = abs(total - 1)
    if gap <= 1e-12:
        row["probabilities"] = p
        return
    # Three values rounded to 4 decimal places can lose at most 3 x 0.00005.
    if gap <= 0.00015 + 1e-12 and all(abs(x * 10000 - round(x * 10000)) <= 1e-9 for x in p):
        row["rounding_candidate"] = True
        if allow_rounding:
            row["probabilities"] = [x / total for x in p]
            row["adjusted"] = True
            return
    row["errors"].append("probability_sum")


def _read(
    path: PathLike, source: str, cutoff: str | None, allow_rounding: bool
) -> tuple[dict[str, list[Row]], bool]:
    forecast = source in ("a", "b")
    schema = _FORECAST if forecast else _ACTUAL
    timestamp = "issued_at" if forecast else "resolved_at"
    table: dict[str, list[Row]] = {}
    with Path(path).open("r", encoding="utf-8-sig", newline="") as stream:
        reader = csv.reader(stream, strict=True)
        try:
            header = next(reader, [])
            timed = header == [*schema, timestamp]
            if not timed and (header != schema or cutoff is not None):
                expected = [*schema, timestamp] if cutoff else schema
                raise ValueError(f"{source}: expected CSV header {','.join(expected)}")
            while True:
                line = reader.line_num + 1
                cells = next(reader, None)
                if cells is None:
                    break
                if not cells:
                    continue
                if len(cells) != len(header):
                    raise ValueError(f"{source} line {line}: expected {len(header)} columns")
                try:
                    event_id = _text(cells[0], "event_id")
                    at = utc(cells[-1]) if timed else None
                except ValueError as error:
                    raise ValueError(f"{source} line {line}: {error}") from error
                if cutoff and at and at > cutoff:
                    continue
                row: Row = dict(
                    line=line, event_date=cells[1], at=at, raw=cells[2 : len(schema)], errors=[]
                )
                try:
                    if date.fromisoformat(cells[1]).isoformat() != cells[1]:
                        raise ValueError
                except ValueError:
                    row["errors"].append("invalid_date")
                _check_values(row, forecast, allow_rounding)
                table.setdefault(event_id, []).append(row)
        except csv.Error as error:
            raise ValueError(f"{source} line {reader.line_num}: malformed CSV: {error}") from error
    return table, timed


def _select(rows: list[Row], name: str, timed: bool, errors: list[str]) -> Row | None:
    if not rows:
        errors.append(f"{name}.missing")
        return None
    if timed:
        # Ties at the latest eligible timestamp are ambiguous. Never break by file order.
        newest = max(row["at"] for row in rows)
        rows = [row for row in rows if row["at"] == newest]
    if len(rows) != 1:
        errors.append(f"{name}.duplicate")
        return None
    errors.extend(f"{name}.{msg}" for msg in rows[0]["errors"])
    return rows[0]


def _evaluate(p: list[float], actual: float, low: float, high: float) -> Row:
    # Use fixed ordinal markers so close or very large cutoffs do not need a midpoint.
    observed = -1 if actual <= low else 1 if actual >= high else 0
    items = [Scenario(label, p[i], i - 1) for i, label in enumerate(ROLES)]
    result = asdict(score(items, observed))
    result["top"] = ROLES[p.index(max(p))] if p.count(max(p)) == 1 else None
    return result


def compare_csv(
    a: PathLike,
    b: PathLike,
    outcomes: PathLike,
    *,
    low: float,
    high: float,
    check_outcomes: PathLike | None = None,
    allow_rounding: bool = False,
    match_date: bool = False,
    as_of: str | None = None,
) -> Row:
    """Compare A and B on common events. Both sides use the same units and cutoffs.

    For timestamped files the latest eligible revision wins. With as_of, all files
    must have timestamps. Duplicate winners, bad probabilities and result conflicts
    stay in the audit trail but are excluded from both means.
    """
    low, high = _number(low, "low"), _number(high, "high")
    if low >= high:
        raise ValueError("low must be strictly less than high")
    if type(allow_rounding) is not bool or type(match_date) is not bool:
        raise ValueError("allow_rounding and match_date must be booleans")
    cutoff = utc(as_of) if as_of is not None else None
    paths = {"a": a, "b": b, "outcome": outcomes}
    if check_outcomes is not None:
        paths["check"] = check_outcomes
    sources = {k: _read(path, k, cutoff, allow_rounding) for k, path in paths.items()}
    ids = sorted({key for table, _ in sources.values() for key in table})
    events: list[Row] = []
    for key in ids:
        errors: list[str] = []
        flags: list[str] = []
        history = {name: table.get(key, []) for name, (table, _) in sources.items()}
        selected = {
            name: _select(rows, name, sources[name][1], errors) for name, rows in history.items()
        }
        dates = {r["event_date"] for r in selected.values() if r}
        if len(dates) > 1:
            (errors if match_date else flags).append("date_mismatch")
        actuals = [r for name, r in selected.items() if name in ("outcome", "check") and r]
        if len({r["actual"] for r in actuals if r["actual"] is not None}) > 1:
            errors.append("outcome_conflict")
        # A correction must never reopen the prediction window after first resolution.
        first_known = min(
            (
                r["at"]
                for src in ("outcome", "check")
                for r in history.get(src, [])
                if r["at"] and r.get("actual") is not None
            ),
            default=None,
        )
        for name in ("a", "b"):
            forecast = selected[name]
            if not forecast:
                continue
            if forecast.get("adjusted"):
                flags.append(f"{name}.adjusted")
            if forecast["at"] and first_known and forecast["at"] >= first_known:
                errors.append(f"{name}.late")
        event: Row = dict(
            event_id=key,
            errors=errors,
            flags=flags,
            selected_lines={k: r["line"] if r else None for k, r in selected.items()},
            history=history,
            included=not errors,
        )
        if not errors:
            outcome = selected["outcome"]
            assert outcome is not None
            for name in ("a", "b"):
                f = selected[name]
                assert f is not None
                event[name] = _evaluate(f["probabilities"], outcome["actual"], low, high)
            event["delta_rps"] = event["b"]["rps"] - event["a"]["rps"]
            tops = [event[k]["top"] for k in ("a", "b")]
            if None not in tops and tops[0] != tops[1]:
                flags.append("top_changed")
        events.append(event)

    matched = [r for r in events if r["included"]]
    n = len(matched)
    counts = {name: len(table) for name, (table, _) in sources.items()}
    summary: Row = dict(
        events=len(ids),
        paired=n,
        excluded=len(ids) - n,
        source_counts=counts,
        coverage={k: n / v if v else None for k, v in counts.items()},
        sample_status="DESCRIPTIVE" if n >= 200 else "INSUFFICIENT DATA",
        exclusions=dict(Counter(error for r in events for error in r["errors"])),
        flags=dict(Counter(flag for r in events for flag in r["flags"])),
    )
    for metric in ("brier", "rps"):
        first, second = (
            [fmean(r[name][metric] for r in matched) for name in ("a", "b")] if n else [None, None]
        )
        summary[metric] = dict(
            a=first,
            b=second,
            delta=second - first if first is not None and second is not None else None,
        )
    return dict(
        schema="scenariomark.compare.v1",
        summary=summary,
        events=events,
        rules=dict(
            low=low,
            high=high,
            allow_rounding=allow_rounding,
            match_date=match_date,
            as_of=cutoff,
            timestamped={k: t for k, (_, t) in sources.items()},
        ),
    )
