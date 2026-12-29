"""Sharp loss bounds over a three-class interval forecast on the unit simplex."""

from __future__ import annotations

from itertools import product
from math import fsum
from typing import Any

from .scoring import ROLES, _number

_EPS = 1e-12


def loss_bounds(intervals: list[list[float]], role: str) -> dict[str, Any]:
    """Bound Brier and normalized RPS without choosing an arbitrary midpoint.

    Input order is low, middle, high. Each pair is an inclusive probability interval.
    We enumerate the faces of a box intersected with sum(p)=1. Each convex
    quadratic takes its maximum at a vertex. For a minimum, check each feasible
    face's stationary point as well as all lower-dimensional faces.
    """
    if role not in ROLES or not isinstance(intervals, list) or len(intervals) != 3:
        raise ValueError("expected three intervals and a valid outcome role")
    lo = []
    hi = []
    for pair in intervals:
        if not isinstance(pair, list) or len(pair) != 2:
            raise ValueError("intervals require [lower, upper] pairs")
        a, b = (_number(v, "interval") for v in pair)
        if not 0 <= a <= b <= 1:
            raise ValueError("probability interval outside [0,1] or reversed")
        lo.append(a)
        hi.append(b)
    if fsum(lo) > 1 + _EPS or fsum(hi) < 1 - _EPS:
        raise ValueError("no coherent distribution inside the intervals")
    target = [float(k == role) for k in ROLES]
    result = {}
    for metric, indices in (("brier", (0, 1, 2)), ("rps", (0, 2))):
        choices = []
        for face in product((-1, 0, 1), repeat=3):
            p = [lo[i] if s < 0 else hi[i] if s > 0 else 0.0 for i, s in enumerate(face)]
            free = [i for i, s in enumerate(face) if s == 0]
            if free:
                rest = 1 - fsum(p)
                if metric == "rps" and 1 in free:
                    for i in free:
                        if i != 1:
                            p[i] = target[i]
                    p[1] = rest - fsum(target[i] for i in free if i != 1)
                else:
                    shift = (rest - fsum(target[i] for i in free)) / len(free)
                    for i in free:
                        p[i] = target[i] + shift
            if abs(fsum(p) - 1) > _EPS or any(
                not lo[i] - _EPS <= x <= hi[i] + _EPS for i, x in enumerate(p)
            ):
                continue
            p = [min(hi[i], max(lo[i], x)) for i, x in enumerate(p)]
            loss = fsum((p[i] - target[i]) ** 2 for i in indices) / len(indices)
            choices.append((loss, p))
        if not choices:
            raise ValueError("no feasible interval vertex")
        low, high = min(choices), max(choices)
        result[metric] = dict(
            minimum=low[0], maximum=high[0], at_minimum=low[1], at_maximum=high[1]
        )
    return result


def range_effect(
    before_ranges: list[list[float]], published: list[float], role: str
) -> dict[str, Any]:
    """Bound saved loss (earlier minus published) at fixed cutoffs and outcome."""
    if not isinstance(published, list) or len(published) != 3:
        raise ValueError("expected three published probabilities")
    p = [_number(v, "published probability") for v in published]
    if abs(fsum(p) - 1) > _EPS or not all(0 <= v <= 1 for v in p):
        raise ValueError("invalid published probabilities")
    bounds = loss_bounds(before_ranges, role)
    for name, indices in (("brier", (0, 1, 2)), ("rps", (0, 2))):
        actual = fsum((p[i] - int(ROLES[i] == role)) ** 2 for i in indices) / len(indices)
        row = bounds[name]
        lo, hi = row["minimum"] - actual, row["maximum"] - actual
        row.update(
            published=actual,
            saved_min=lo,
            saved_max=hi,
            verdict="lower_loss"
            if lo > _EPS
            else "higher_loss"
            if hi < -_EPS
            else "unchanged"
            if max(abs(lo), abs(hi)) <= _EPS
            else "unresolved",
        )
    return bounds
