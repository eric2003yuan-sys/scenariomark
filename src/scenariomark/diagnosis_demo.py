"""Fictional delivery records that exercise time-aware diagnostics end to end."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
from typing import Any


def diagnosis_example() -> tuple[list[dict[str, Any]], dict[str, Any]]:
    """Return input and a fixed plan. Each record is generated locally."""
    rows = []
    starts = []
    counts = {}
    for month in range(1, 4):
        t = datetime(2025, month, 1, 8, tzinfo=timezone.utc)
        phase = f"Month {month}"
        starts.append(dict(name=phase, start=t.isoformat()))
        counts[phase] = 0
        for i in range(72):
            at = t + timedelta(hours=i * 6)
            before = [0.15, 0.55, 0.30]
            without_scan = i % 4 == 0 if month == 1 else i % 2 == 0
            # In later periods the same reduction in the late tail becomes harmful.
            late = i % 18 < (1 if month == 1 else 8 if without_scan else 5)
            y = 8 if late else -3 if i % 7 == 0 else 5 if i % 9 == 0 else 3 if i % 13 == 0 else 0
            p = [0.15, 0.65, 0.20]
            record = dict(
                id=f"Parcel-{month}-{i + 1:02d}",
                group="Parcels",
                event_id=f"{month}-{i}",
                issued_at=at.isoformat(),
                tags=dict(
                    scan="Absent" if without_scan else "Present",
                    version="Spring" if month == 3 else "Winter",
                    lane="North" if i % 3 else "East",
                ),
                scenarios=[
                    dict(label=k, target=v, probability=x)
                    for k, v, x in zip(("Early", "On time", "Late"), (-2, 0, 6), p, strict=True)
                ],
                source_ranges={"Early": [-4, -2], "On time": [-1, 1], "Late": [4, 8]},
                actual=y,
                resolved_at=(at + timedelta(hours=48)).isoformat(),
            )
            # Same delivery measured at an earlier checkpoint. Only the scoring
            # threshold changes between the two archived classifications.
            if i % 5:
                checkpoint = (
                    5 if (late and i % 3) or (y == 0 and (i + 72 * (month - 1)) % 11 == 0) else y
                )
                record["regrade"] = dict(
                    known_at=(at + timedelta(hours=49)).isoformat(),
                    actual=checkpoint,
                    original="Late"
                    if checkpoint >= 7
                    else "Early"
                    if checkpoint <= -2
                    else "On time",
                    revised="Late"
                    if checkpoint >= 4
                    else "Early"
                    if checkpoint <= -2
                    else "On time",
                )
            if i == 0:
                record["change"] = dict(
                    name="Interval review",
                    known_at=at.isoformat(),
                    cutoffs=[-2, 6],
                    before_ranges=[[0.1, 0.2], [0.5, 0.6], [0.25, 0.35]],
                )
            elif i == 1:
                record["change"] = dict(
                    name="Late timestamp",
                    known_at=(at + timedelta(hours=2)).isoformat(),
                    cutoffs=[-2, 6],
                    before=before,
                )
            else:
                record["change"] = dict(
                    name="Transfer to on time",
                    known_at=at.isoformat(),
                    cutoffs=[-2, 6],
                    before=before,
                )
            rows.append(record)
            counts[phase] += 1
    return rows, dict(
        periods=starts,
        expected_counts=counts,
        rules=[
            dict(name="Equal-weight blend", kind="smooth", amount=0.12),
            dict(
                name="Stress the late tail",
                kind="transfer",
                amount=0.05,
                **{"from": "middle", "to": "high"},
            ),
            dict(
                name="Raise a small tail", kind="shift", low=0.1, high=0.2, role="low", amount=0.05
            ),
        ],
    )
