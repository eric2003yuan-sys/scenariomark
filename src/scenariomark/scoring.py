"""Strict scoring for forecasts with two inclusive outer cutoffs."""

from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass
from math import fsum, isclose, isfinite

ROLES = ("low", "middle", "high")


def _number(value: object, name: str) -> float:
    if isinstance(value, (int, float)) and not isinstance(value, bool):
        try:
            if isfinite(value):
                return float(value)
        except OverflowError:
            pass
    raise ValueError(f"{name} must be a finite number")


def _text(value: object, name: str) -> str:
    if not isinstance(value, str) or not value.isprintable() or not value.strip():
        raise ValueError(f"{name} must be a nonempty printable string")
    if value != value.strip() or len(value) > 120:
        raise ValueError(f"{name} must be trimmed and at most 120 characters")
    return value


@dataclass(frozen=True, slots=True)
class Scenario:
    """An identifier, a probability in [0, 1], and a signed numeric target."""

    label: str
    probability: float
    target: float

    def __post_init__(self) -> None:
        _text(self.label, "label")
        p = _number(self.probability, "probability")
        if not 0 <= p <= 1:
            raise ValueError("probability must be between 0 and 1")
        object.__setattr__(self, "probability", p)
        object.__setattr__(self, "target", _number(self.target, "target"))


@dataclass(frozen=True, slots=True)
class Score:
    """Scores for one observation. Brier is averaged over the three classes."""

    winner: str
    role: str
    brier: float
    rps: float


def _ordered(scenarios: Iterable[Scenario]) -> tuple[Scenario, ...]:
    values = tuple(scenarios)
    if len(values) != 3 or any(not isinstance(x, Scenario) for x in values):
        raise ValueError("expected exactly three Scenario objects")
    if len({x.label for x in values}) != 3:
        raise ValueError("labels must be distinct")
    if len({x.target for x in values}) != 3:
        raise ValueError("targets must be distinct")
    if not isclose(fsum(x.probability for x in values), 1, rel_tol=0, abs_tol=1e-12):
        raise ValueError("probabilities must sum to 1")
    return tuple(sorted(values, key=lambda x: x.target))


def score(scenarios: Iterable[Scenario], actual: float) -> Score:
    """Resolve at the two outer targets. The open interval belongs to the middle."""
    ordered = _ordered(scenarios)
    value = _number(actual, "actual")
    index = 0 if value <= ordered[0].target else 2 if value >= ordered[2].target else 1
    p = [x.probability for x in ordered]
    brier = fsum((prob - int(i == index)) ** 2 for i, prob in enumerate(p)) / 3
    # The second cumulative error equals minus the upper-tail error for a unit sum.
    rps = ((p[0] - int(index == 0)) ** 2 + (p[2] - int(index == 2)) ** 2) / 2
    return Score(ordered[index].label, ROLES[index], brier, rps)
