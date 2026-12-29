"""A sensitivity check for isotonic fits when many forecasts have equal probabilities."""

from __future__ import annotations

from bisect import bisect_left
from collections import Counter
from collections.abc import Iterable
from typing import Any

from .scoring import _number


def _curve(pairs: list[tuple[float, int]], *, pool: bool) -> tuple[list[float], list[float]]:
    # (successes, weight, number of distinct data positions in this block)
    blocks: list[tuple[int, int, int]] = []
    points = []
    weighted: list[tuple[float, int, int]] = []
    for p, y in sorted(pairs, key=lambda a: a[0]):
        if pool and weighted and weighted[-1][0] == p:
            _, wins, n = weighted[-1]
            weighted[-1] = (p, wins + y, n + 1)
        else:
            weighted.append((p, y, 1))
    for p, wins, n in weighted:
        points.append(p)
        blocks.append((wins, n, 1))
        while len(blocks) > 1:
            a, b, c = blocks[-2]
            x, y, z = blocks[-1]
            if a * y <= x * b:
                break
            blocks[-2:] = [(a + x, b + y, c + z)]
    return points, [a / b for a, b, k in blocks for _ in range(k)]


def _at(p: float, curve: tuple[list[float], list[float]]) -> float:
    xs, ys = curve
    if p <= xs[0]:
        return ys[0]
    if p >= xs[-1]:
        return ys[-1]
    i = bisect_left(xs, p)
    return ys[i - 1] + (p - xs[i - 1]) / (xs[i] - xs[i - 1]) * (ys[i] - ys[i - 1])


def calibration_stability(
    observations: Iterable[tuple[float, int]], *, probes: Iterable[float] | None = None
) -> dict[str, Any]:
    """Contrast a row-wise isotonic implementation with a fit that pools exact ties.

    Diagnostic only. These are retrospective fits, never a policy to apply automatically.
    """
    pairs = []
    for p, y in observations:
        p = _number(p, "probability")
        if not 0 <= p <= 1 or type(y) is not int or y not in (0, 1):
            raise ValueError("expected a probability and a 0/1 outcome")
        pairs.append((p, y))
    count = Counter(x for x, _ in pairs)
    xs = sorted(count) if probes is None else [_number(t, "probe") for t in probes]
    if not pairs or any(not 0 <= x <= 1 for x in xs):
        raise ValueError("nonempty observations and probes in [0,1] required")
    curves = {
        k: _curve(data, pool=k == "pooled")
        for k, data in (
            ("supplied", pairs),
            ("reversed", pairs[::-1]),
            ("miss_first", sorted(pairs)),
            ("hit_first", sorted(pairs, key=lambda item: (item[0], -item[1]))),
            ("pooled", pairs),
        )
    }
    table = []
    for p in xs:
        values = {k: _at(p, v) for k, v in curves.items()}
        raw = [x for k, x in values.items() if k != "pooled"]
        table.append(
            dict(
                probability=p,
                n=count[p],
                estimates=values,
                spread=max(raw) - min(raw),
                opposite_sides=min(raw) < p - 1e-12 and max(raw) > p + 1e-12,
            )
        )
    return dict(
        n=len(pairs),
        distinct=len(count),
        tied_groups=sum(n > 1 for n in count.values()),
        points=table,
        interpretation="In-sample order stress only. Pool exact ties before fitting and test on later outcomes.",
    )
