"""Time-aware replay and descriptive diagnostics for three-scenario forecasts."""

from __future__ import annotations

from bisect import bisect_right
from collections.abc import Iterable
from dataclasses import asdict
from itertools import groupby
from math import fsum
from statistics import fmean
from typing import Any

from .records import parse, utc
from .scoring import ROLES, score

Pair = tuple[float, int]
Row = dict[str, Any]


def _curve(pairs: list[Pair], bins: int) -> Row:
    edges = [i / bins for i in range(1, bins)]
    groups: list[list[Pair]] = [[] for _ in range(bins)]
    for p, observed in pairs:
        groups[bisect_right(edges, p)].append((p, observed))
    curve = []
    deviations = []
    for index, values in enumerate(groups):
        if not values:
            continue
        predicted = fmean(p for p, _ in values)
        frequency = fmean(y for _, y in values)
        gap = frequency - predicted
        deviations.append(len(values) * abs(gap))
        curve.append(
            dict(
                lower=index / bins,
                upper=(index + 1) / bins,
                count=len(values),
                predicted=predicted,
                observed=frequency,
                gap=gap,
            )
        )
    return dict(count=len(pairs), bins=curve, ece=fsum(deviations) / len(pairs) if pairs else None)


def _decompose(pairs: list[Pair]) -> Row | None:
    """In-sample CORP decomposition. Pool ties *before* enforcing monotonicity."""
    if not pairs:
        return None
    blocks: list[tuple[int, int]] = []
    for _, group in groupby(sorted(pairs), key=lambda pair: pair[0]):
        observed = [y for _, y in group]
        hits, n = sum(observed), len(observed)
        while blocks and blocks[-1][0] * n > hits * blocks[-1][1]:
            prev_hits, prev_n = blocks.pop()
            hits += prev_hits
            n += prev_n
        blocks.append((hits, n))
    # Sum squared errors inside a fitted block equals n * mean * (1 - mean).
    fitted = fsum(hits * (n - hits) / n for hits, n in blocks) / len(pairs)
    raw = fmean((p - y) ** 2 for p, y in pairs)
    rate = fmean(y for _, y in pairs)
    reference = rate * (1 - rate)
    return dict(
        miscalibration=raw - fitted, discrimination=reference - fitted, uncertainty=reference
    )


def _mean(rows: list[Row], field: str) -> float | None:
    return fmean(row[field] for row in rows) if rows else None


def _drift(rows: list[Row], window: int) -> Row:
    """Compare the latest window with the disjoint earlier history."""
    history, recent = rows[:-window], rows[-window:]
    past, current = _mean(history, "brier"), _mean(recent, "brier")
    enough = len(history) >= window
    return dict(
        window=window,
        history_count=len(history),
        recent_count=len(recent),
        history_brier=past,
        recent_brier=current,
        delta=current - past if enough and current is not None and past is not None else None,
    )


def audit(
    records: Iterable[Row], *, as_of: str | None = None, bins: int = 10, window: int = 30
) -> Row:
    """Audit one comparable series, revealing outcomes only when known at as_of."""
    if type(bins) is not int or not 2 <= bins <= 100:
        raise ValueError("bins must be an integer from 2 to 100")
    if type(window) is not int or window < 1:
        raise ValueError("window must be a positive integer")
    cutoff = utc(as_of) if as_of is not None else None
    ids: set[str] = set()
    rows: list[Row] = []
    pending: list[Row] = []
    for number, record in enumerate(records, start=1):
        try:
            key, issued, resolved, actual, items = parse(record)
            if key in ids:
                raise ValueError(f"duplicate id {key!r}")
            ids.add(key)
        except ValueError as error:
            raise ValueError(f"record {number}: {error}") from error
        if cutoff is not None and issued > cutoff:
            continue
        row: Row = dict(id=key, issued_at=issued, scenarios=[asdict(item) for item in items])
        if resolved is None or actual is None or (cutoff is not None and resolved > cutoff):
            pending.append(row)
            continue
        result = score(items, actual)
        rows.append(dict(**row, resolved_at=resolved, actual=actual, **asdict(result)))

    rows.sort(key=lambda r: (r["resolved_at"], r["id"]))
    pending.sort(key=lambda r: (r["issued_at"], r["id"]))
    if not ids:
        raise ValueError("input contains no forecasts")

    by_role: dict[str, list[Pair]] = {role: [] for role in ROLES}
    for row in rows:
        for role, item in zip(ROLES, row["scenarios"], strict=True):
            by_role[role].append((item["probability"], int(row["role"] == role)))
    pairs = [item for values in by_role.values() for item in values]
    calibration = _curve(pairs, bins)
    # A uniform forecast's RPS depends on which class materialized.
    uniform_rps = fmean(1 / 9 if r["role"] == "middle" else 5 / 18 for r in rows) if rows else None
    summary = dict(
        resolved=len(rows),
        pending=len(pending),
        brier=_mean(rows, "brier"),
        rps=_mean(rows, "rps"),
        ece=calibration["ece"],
        uniform_brier=2 / 9 if rows else None,
        uniform_rps=uniform_rps,
        sample_status="INSUFFICIENT DATA" if len(rows) < 200 else "DESCRIPTIVE",
    )
    return dict(
        schema_version=1,
        as_of=cutoff,
        bin_count=bins,
        summary=summary,
        calibration=calibration,
        by_role={k: _curve(v, bins) for k, v in by_role.items()},
        decomposition=_decompose(pairs),
        drift=_drift(rows, window),
        rows=rows,
        pending=pending,
    )
