"""A reproducible synthetic series of delivery-time forecasts, measured in hours."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
from random import Random
from typing import Any


def demo_records() -> list[dict[str, Any]]:
    """240 resolved forecasts, followed by four pending. No external inputs."""
    rng = Random(720)
    start = datetime(2026, 1, 1, 8, tzinfo=timezone.utc)
    records = []
    for i in range(244):
        issued = start + timedelta(days=i)
        # A and C swap sides. Each observation is a deviation from a scheduled time.
        low, high = -rng.choice([2, 3, 4]), rng.choice([3, 4, 6])
        a, c = (low, high) if i % 2 else (high, low)
        chance = rng.choice([35, 45, 55, 65, 75, 85])
        other = rng.randint(5, min(30, 95 - chance))
        weights = [chance, other, 100 - chance - other]
        rng.shuffle(weights)
        # Include a legible boundary case as the first record in the report.
        if i == 239:
            a, c, weights = -2, 6, [60, 30, 10]
        row: dict[str, Any] = dict(
            id=f"ETA-{i + 1:03d}",
            issued_at=issued.isoformat(),
            scenarios=[
                dict(label=k, probability=p / 100, target=t)
                for k, p, t in zip("ABC", weights, (a, 0, c), strict=True)
            ],
        )
        if i < 240:
            # For the last 30 resolutions, deliberately weaken the link to predictions.
            skill = 0.9 if i < 210 else 0.15
            target = rng.choices([a, 0, c], [skill * w + (1 - skill) * 100 / 3 for w in weights])[
                0
            ]
            offset = rng.randint(0, 3)
            actual = low - offset if target == low else high + offset if target == high else 0
            row.update(
                actual=-3 if i == 239 else actual,
                resolved_at=(issued + timedelta(hours=12)).isoformat(),
            )
        records.append(row)
    return records
