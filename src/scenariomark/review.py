"""Prioritize three-way forecasts for inspection. No model, network or database required."""

from __future__ import annotations

from collections import Counter, defaultdict
from collections.abc import Iterable
from dataclasses import asdict
from itertools import combinations, groupby
from math import fsum, isclose
from statistics import fmean, median
from typing import Any

from .records import utc
from .scoring import ROLES, Scenario, _number, _ordered, _text, score

Row = dict[str, Any]
ADVICE = {
    "scale_jump": "Compare the target units and forecast horizon with earlier records. A large scale change can be legitimate.",
    "source_range": "One or more targets fall outside their declared source ranges. Verify signs, units and label mapping.",
    "scale_candidate": "A factor of 100 would put all three targets in range. Confirm units against the source before editing.",
    "overlap": "Declared ranges overlap. A numeric result alone may fit multiple narratives. Define disjoint outcomes.",
    "probability_ranges_invalid": "Supply one [minimum, maximum] probability interval per original label, in [0, 1].",
    "probability_infeasible": "No distribution summing to one fits these intervals. Revisit the event definitions and source values.",
    "probability_outside": "A stored probability lies outside its source interval. Check the label mapping and version.",
    "midpoint_sum": "The stored values match all three interval midpoints, which do not sum to one. Request a coherent point forecast.",
    "range_miss": "The endpoint falls in a different source range from the assigned category. Verify whether targets were intended as cutoffs.",
    "range_uncovered": "The endpoint is outside all supplied ranges. Check whether the ranges are illustrative or exhaustive.",
    "source_invalid": "Supply ordered [minimum, maximum] pairs for exactly the three original labels.",
    "unavailable": "The source flagged this record as unsuitable for outcome scoring. Check observation provenance.",
    "invalid_scenarios": "Check that three distinct labels have finite numeric targets and probabilities in [0,1].",
    "probability_sum": "Reconcile the original probabilities. Do not silently rescale.",
    "tied_targets": "Specify distinct numeric boundaries before scoring.",
    "middle_mismatch": "The declared middle is not the median target. Check scenario semantics before scoring.",
    "direction_conflict": "Check direction, unit and tail magnitudes. An opposite weighted target is a warning, not a correction.",
    "reference_invalid": "Supply a dated low/middle/high distribution with the same event definition.",
    "reference_late": "Exclude this reference. Use a version available at issuance.",
    "reference_gap": "Identify evidence that justifies the departure from the reference. Keep the original forecast.",
    "boundary_change": "The outer cutoffs changed. Align the outcome definition before comparing probabilities.",
    "outcome_conflict": "The observations for this event disagree. Verify the settlement version, time and units.",
    "known_result": "An earlier result was already available when this record was issued. Exclude this pair from a fair revision comparison.",
    "same_event": "Check whether multiple rows are revisions or independent forecasts before averaging.",
    "opposing_calls": "Check whether opposite directions on this event are conditional alternatives.",
    "rare_outcome": "Inspect evidence and scenario coverage across comparable cases. A rare outcome can occur.",
    "confident_miss": "Check calibration on a group of similar forecasts before changing confidence.",
    "stored_mismatch": "Check the observation, target definitions and score scaling against the stored version.",
    "checkpoint_flip": "An earlier observation and final outcome have opposing signs. Keep the horizons separate.",
}
_OUTCOME_FIELDS = {"actual", "resolved_at", "checkpoint", "stored", "unavailable"}
_REQUIRED = {"id", "issued_at", "scenarios"}
_OPTIONAL = {
    "group",
    "event_id",
    "source_ranges",
    "probability_ranges",
    "unavailable",
    "reference",
    "direction",
    "middle_label",
    "actual",
    "resolved_at",
    "stored",
    "checkpoint",
}


def _items(raw: Any, middle: str | None) -> tuple[tuple[Scenario, ...], list[str]]:
    if not isinstance(raw, list) or len(raw) != 3:
        return (), ["invalid_scenarios"]
    try:
        values = [Scenario(**x) for x in raw]
    except (TypeError, ValueError):
        return (), ["invalid_scenarios"]
    if len({x.label for x in values}) != 3:
        return (), ["invalid_scenarios"]
    issues = []
    if not isclose(fsum(v.probability for v in values), 1, rel_tol=0, abs_tol=1e-12):
        issues.append("probability_sum")
    if len({v.target for v in values}) != 3:
        issues.append("tied_targets")
    elif middle is not None and sorted(values, key=lambda v: v.target)[1].label != middle:
        issues.append("middle_mismatch")
    return (() if issues else _ordered(values)), issues


def _reference(item: Any, issued: str, row: Row, p: list[float], gap: float) -> None:
    if item is None:
        return
    try:
        if not isinstance(item, dict) or set(item) != set(ROLES) | {"as_of"}:
            raise ValueError
        at = utc(item["as_of"])
        if at > issued:
            row["checks"].append("reference_late")
            return
        probs = [_number(item[k], k) for k in ROLES]
        if not all(0 <= x <= 1 for x in probs) or abs(fsum(probs) - 1) > 1e-12:
            raise ValueError
    except ValueError:
        row["checks"].append("reference_invalid")
        return
    row["reference"] = probs
    row["reference_at"] = at
    row["gap"] = max(abs(x - y) for x, y in zip(probs, p, strict=True))
    if row["gap"] + 1e-12 >= gap:
        row["checks"].append("reference_gap")


def _midpoint_candidate(bounds: dict[str, list[float]]) -> dict[str, float]:
    """Project midpoints onto the feasible distribution, with an equal shift on free entries."""
    values = {key: (lo + hi) / 2 for key, (lo, hi) in bounds.items()}
    free = list(values)
    # The sign of the residual is fixed. At least one interval binds on every retry.
    while free:
        shift = (1 - fsum(values.values())) / len(free)
        active = []
        for key in free:
            lo, hi = bounds[key]
            next_value = values[key] + shift
            values[key] = min(hi, max(lo, next_value))
            if lo < next_value < hi:
                active.append(key)
        if len(active) == len(free):
            break
        free = active
    return values


def _probability_checks(raw: Any, row: Row, tree: Any) -> list[str]:
    """Distinguish infeasible intervals from an inconsistent choice of point values."""
    if raw is None:
        return []
    try:
        if (
            not isinstance(raw, dict)
            or not isinstance(tree, list)
            or len(tree) != 3
            or len(raw) != 3
        ):
            raise ValueError
        points = {
            _text(t["label"], "label"): _number(t["probability"], "probability") for t in tree
        }
        if set(raw) != set(points):
            raise ValueError
        bounds = {}
        for key, pair in raw.items():
            if not isinstance(pair, list) or len(pair) != 2:
                raise ValueError
            a, b = (_number(v, "probability") for v in pair)
            if not 0 <= a <= b <= 1:
                raise ValueError
            bounds[key] = [a, b]
    except (TypeError, ValueError, KeyError):
        return ["probability_ranges_invalid"]
    row["probability_ranges"] = bounds
    limits = [fsum(x[i] for x in bounds.values()) for i in range(2)]
    row["probability_limits"] = limits
    errors = []
    if limits[0] > 1 + 1e-12 or limits[1] < 1 - 1e-12:
        errors.append("probability_infeasible")
    outside = [
        k for k, p in points.items() if not bounds[k][0] - 1e-12 <= p <= bounds[k][1] + 1e-12
    ]
    if outside:
        row["outside_probabilities"] = outside
        errors.append("probability_outside")
    if "probability_sum" in row["checks"] and all(
        abs(points[k] - (a + b) / 2) <= 1e-12 for k, (a, b) in bounds.items()
    ):
        errors.append("midpoint_sum")
        if limits[0] <= 1 <= limits[1]:
            row["midpoint_candidate"] = _midpoint_candidate(bounds)
    return errors


def _source_checks(raw: Any, row: Row, tree: Any) -> list[str]:
    """Compare only supplied same-label source evidence, never infer or repair it."""
    if raw is None:
        return []
    try:
        if (
            not isinstance(raw, dict)
            or not isinstance(tree, list)
            or len(tree) != 3
            or len(raw) != 3
        ):
            raise ValueError
        values = {
            _text(item["label"], "label"): _number(item["target"], "target") for item in tree
        }
        if set(raw) != set(values):
            raise ValueError
        bounds = {}
        for label, pair in raw.items():
            if not isinstance(pair, list) or len(pair) != 2:
                raise ValueError
            a, b = (_number(x, "range") for x in pair)
            if a > b:
                raise ValueError
            bounds[label] = [a, b]
    except (KeyError, TypeError, ValueError):
        return ["source_invalid"]
    row["source_ranges"] = bounds

    def fits(k: str, scale: float) -> bool:
        a, b = bounds[k]
        return a - 1e-10 <= scale * values[k] <= b + 1e-10

    issues = []
    outside = [k for k in values if not fits(k, 1)]
    if outside:
        issues.append("source_range")
        row["outside_labels"] = outside
        if len(outside) >= 2:
            for f in (100.0, 0.01):
                if all(fits(k, f) for k in values):
                    issues.append("scale_candidate")
                    row["candidate_factor"] = f
                    break
    if any(max(x[0], y[0]) <= min(x[1], y[1]) for x, y in combinations(bounds.values(), 2)):
        issues.append("overlap")
    return issues


def _scale_checks(rows: list[Row]) -> None:
    """Compare magnitude with the preceding 50 distinct events, strictly before each issue."""
    history: dict[str, dict[str, float]] = defaultdict(dict)
    for _, batch in groupby(rows, key=lambda x: x["issued_at"]):
        updates = []
        for row in batch:
            if not row.get("scenarios"):
                continue
            value = max(abs(x["target"]) for x in row["scenarios"])
            past = history[row["group"]]
            samples = [size for key, size in past.items() if key != row["event_id"]]
            if len(samples) >= 10 and value > 0:
                typical = median(samples)
                if typical > 0 and (value <= typical / 25 or value >= typical * 25):
                    row["checks"].append("scale_jump")
                    row["prior_median"] = typical
                    row["target_magnitude"] = value
                    row["past_events"] = len(samples)
            if row["status"] != "excluded":
                updates.append((row["group"], row["event_id"], value))
        for group, event, value in updates:
            past = history[group]
            if event not in past:
                past[event] = value
                if len(past) > 50:
                    del past[next(iter(past))]


def _inspect(r: Row, issued: str, cutoff: str | None, gap: float, tolerance: float) -> Row:
    direction = r.get("direction")
    if direction not in (None, "up", "down", "neutral"):
        raise ValueError("expected direction up, down or neutral")
    if (r.get("resolved_at") is None) != (r.get("actual") is None):
        raise ValueError("supply actual and resolved_at together")
    resolved = utc(r["resolved_at"]) if r.get("resolved_at") is not None else None
    if resolved and resolved <= issued:
        raise ValueError("resolution must follow issue time")
    closed = bool(resolved and (not cutoff or resolved <= cutoff))
    row: Row = dict(
        id=r["id"],
        issued_at=issued,
        group=_text(r.get("group", "all"), "group"),
        event_id=_text(r.get("event_id", r["id"]), "event_id"),
        direction=direction,
        status="scored" if closed else "pending",
        checks=[],
        observations=[],
    )
    if not resolved and ("stored" in r or "checkpoint" in r):
        raise ValueError("stored scores and checkpoint checks require a resolved record")
    if "middle_label" in r:
        row["middle_label"] = _text(r["middle_label"], "middle_label")
    if "unavailable" in r:
        if resolved is not None:
            raise ValueError("unavailable records cannot have an outcome")
        row["unavailable"] = _text(r["unavailable"], "unavailable")
    ordered, issues = _items(r["scenarios"], r.get("middle_label"))
    row["checks"].extend(issues)
    row["checks"].extend(_source_checks(r.get("source_ranges"), row, r["scenarios"]))
    row["checks"].extend(_probability_checks(r.get("probability_ranges"), row, r["scenarios"]))
    if "unavailable" in row:
        row["checks"].append("unavailable")
    if row["checks"]:
        row["status"] = "excluded"
    if not ordered:
        # Preserve only validated scalar fields, never arbitrary raw payloads.
        try:
            items = (
                [Scenario(**x) for x in r["scenarios"]]
                if isinstance(r["scenarios"], list) and len(r["scenarios"]) <= 3
                else []
            )
            if items:
                row["supplied"] = [asdict(x) for x in items]
        except (ValueError, TypeError):
            pass
        return row
    p = [s.probability for s in ordered]
    row["scenarios"] = [asdict(s) for s in ordered]
    try:
        row["expected_target"] = fsum(s.target * s.probability for s in ordered)
    except OverflowError as error:
        raise ValueError("weighted target overflow") from error
    if (direction == "up" and row["expected_target"] <= -tolerance) or (
        direction == "down" and row["expected_target"] >= tolerance
    ):
        row["checks"].append("direction_conflict")
    _reference(r.get("reference"), issued, row, p, gap)
    if not closed or row["status"] == "excluded":
        return row
    value = _number(r["actual"], "actual")
    loss = score(ordered, value)
    row.update(actual=value, resolved_at=resolved, **asdict(loss))
    winner = ROLES.index(loss.role)
    row["realized_probability"] = p[winner]
    if "source_ranges" in row:
        matches = [k for k, (a, b) in row["source_ranges"].items() if a <= value <= b]
        row["matching_ranges"] = matches
        if not matches:
            row["observations"].append("range_uncovered")
        elif loss.winner not in matches:
            row["observations"].append("range_miss")
    if p[winner] <= 0.10:
        row["observations"].append("rare_outcome")
    if max(p) >= 0.60 and p[winner] < max(p):
        row["observations"].append("confident_miss")
    if "stored" in r:
        old = r["stored"]
        if not isinstance(old, dict) or not old or set(old) - {"brier", "rps"}:
            raise ValueError("expected stored brier and/or rps")
        row["stored"] = {k: _number(v, k) for k, v in old.items()}
        if any(abs(row[k] - v) > 0.000050000001 for k, v in row["stored"].items()):
            row["observations"].append("stored_mismatch")
    if "checkpoint" in r:
        event = r["checkpoint"]
        if not isinstance(event, dict) or set(event) != {"at", "value"}:
            raise ValueError("expected checkpoint at and value")
        when = utc(event["at"])
        if not issued < when < str(resolved):
            raise ValueError("checkpoint must fall between issue and resolution")
        earlier = _number(event["value"], "checkpoint")
        row["checkpoint"] = dict(at=when, value=earlier)
        if (earlier < 0 < value) or (value < 0 < earlier):
            row["observations"].append("checkpoint_flip")
    if "reference" in row:
        q = row["reference"]
        for name, weights in (
            ("reference", q),
            (
                "review",
                [(a + b) / 2 for a, b in zip(p, q, strict=True)]
                if "reference_gap" in row["checks"]
                else p,
            ),
        ):
            s = score(
                [Scenario(x.label, v, x.target) for x, v in zip(ordered, weights, strict=True)],
                value,
            )
            row[name + "_brier"], row[name + "_rps"] = s.brier, s.rps
    return row


def _compare_issues(peers: list[Row]) -> None:
    """Link successive, unambiguous issues within a group and event, never break a time tie."""
    previous: Row | None = None
    for _, batch in groupby(peers, key=lambda x: x["issued_at"]):
        items = list(batch)
        if previous is not None and previous.get("scenarios"):
            old = previous["scenarios"]
            for row in items:
                if "scenarios" not in row:
                    continue
                current = row["scenarios"]
                info: Row = dict(
                    id=previous["id"],
                    issued_at=previous["issued_at"],
                    cutoffs=[old[j]["target"] for j in (0, 2)],
                )
                row["earlier"] = info
                aligned = info["cutoffs"] == [current[j]["target"] for j in (0, 2)]
                if aligned:
                    info["probability_delta"] = [
                        v["probability"] - u["probability"]
                        for u, v in zip(old, current, strict=True)
                    ]
                else:
                    row["checks"].append("boundary_change")
                if previous["status"] != "scored" or row["status"] != "scored":
                    continue
                if previous["resolved_at"] <= row["issued_at"]:
                    row["observations"].append("known_result")
                if previous["actual"] != row["actual"]:
                    row["observations"].append("outcome_conflict")
                elif aligned and previous["resolved_at"] > row["issued_at"]:
                    row["score_delta"] = {k: row[k] - previous[k] for k in ("brier", "rps")}
        previous = items[0] if len(items) == 1 else None


def _summary(rows: list[Row]) -> Row:
    settled = [x for x in rows if x["status"] == "scored"]
    paired = [x for x in settled if "reference" in x]

    def means(data: list[Row], prefix: str = "") -> Row:
        return {k: fmean(x[prefix + k] for x in data) if data else None for k in ("brier", "rps")}

    events: dict[tuple[str, str], list[Row]] = defaultdict(list)
    for row in settled:
        events[row["group"], row["event_id"]].append(row)
    event_means = [means(items) for items in events.values()]
    original, reference, trial = (
        means(paired),
        means(paired, "reference_"),
        means(paired, "review_"),
    )
    paired_events = len({(x["group"], x["event_id"]) for x in paired})
    if not paired:
        check = "No comparable outcomes. Save a dated reference when issuing the next forecast."
    elif all(reference[k] <= trial[k] + 1e-12 for k in original):
        check = "The reference alone matches or beats the trial on both averages. Keep it as a separate baseline."
    elif any(trial[k] >= original[k] - 1e-12 for k in original):
        check = "The trial did not improve both scores over the original. Inspect the losses before changing anything."
    else:
        check = "The trial improved both averages versus the original here. Test it prospectively against both alternatives."
    return dict(
        total=len(rows),
        scored_events=len(events),
        flagged_inputs=sum(bool(x["checks"]) for x in rows),
        equal_event_scores=means(event_means),
        scored=len(settled),
        pending=sum(x["status"] == "pending" for x in rows),
        excluded=sum(x["status"] == "excluded" for x in rows),
        sample_status="INSUFFICIENT DATA" if len(events) < 200 else "DESCRIPTIVE",
        checks=dict(Counter(c for x in rows for c in x["checks"])),
        observations=dict(Counter(c for x in rows for c in x["observations"])),
        scores=means(settled),
        calibration={
            role: dict(
                n=len(settled),
                predicted=fmean(x["scenarios"][i]["probability"] for x in settled)
                if settled
                else None,
                realized=fmean(int(x["role"] == role) for x in settled) if settled else None,
            )
            for i, role in enumerate(ROLES)
        },
        paired=dict(
            n=len(paired),
            flagged=sum("reference_gap" in x["checks"] for x in paired),
            sample_status="INSUFFICIENT DATA" if paired_events < 200 else "DESCRIPTIVE",
            original=original,
            reference=reference,
            trial=trial,
            events=paired_events,
            assessment=check,
            helped=sum(x["review_brier"] < x["brier"] - 1e-12 for x in paired),
            hurt=sum(x["review_brier"] > x["brier"] + 1e-12 for x in paired),
        ),
    )


def review(
    records: Iterable[Row],
    *,
    as_of: str | None = None,
    gap: float = 0.10,
    direction_tolerance: float = 0.5,
    inputs_only: bool = False,
) -> Row:
    """Separate input checks from hindsight observations. Checkpoints and outcome changes use a signed, zero-centered scale."""
    if not isinstance(inputs_only, bool):
        raise ValueError("inputs_only must be a boolean")
    cutoff = utc(as_of) if as_of is not None else None
    gap = _number(gap, "gap")
    direction_tolerance = _number(direction_tolerance, "direction_tolerance")
    if not 0 < gap <= 1 or direction_tolerance <= 0:
        raise ValueError("gap must be in (0,1] and direction_tolerance positive")
    visible: list[Row] = []
    ids: set[str] = set()
    for i, r in enumerate(records, 1):
        try:
            if (
                not isinstance(r, dict)
                or not _REQUIRED <= r.keys()
                or r.keys() - _REQUIRED - _OPTIONAL
            ):
                raise ValueError("check required fields and remove unknown fields")
            key = _text(r["id"], "id")
            if key in ids:
                raise ValueError("duplicate id")
            ids.add(key)
            issued = utc(r["issued_at"])
            if cutoff and issued > cutoff:
                continue
            if inputs_only:
                r = {k: v for k, v in r.items() if k not in _OUTCOME_FIELDS}
            visible.append(_inspect(r, issued, cutoff, gap, direction_tolerance))
        except ValueError as error:
            raise ValueError(f"record {i}: {error}") from error
    if not ids:
        raise ValueError("no input records")
    visible.sort(key=lambda r: (r["issued_at"], r["id"]))
    _scale_checks(visible)
    groups: dict[str, list[Row]] = defaultdict(list)
    events: dict[tuple[str, str], list[Row]] = defaultdict(list)
    for row in visible:
        groups[row["group"]].append(row)
        events[row["group"], row["event_id"]].append(row)
    for peers in events.values():
        if len(peers) < 2:
            continue
        _compare_issues(peers)
        opposite = {"up", "down"} <= {x["direction"] for x in peers}
        for row in peers:
            row["checks"].append("same_event")
            if opposite:
                row["checks"].append("opposing_calls")
    watch = [x for x in visible if x["checks"]]

    def order(x: Row) -> tuple[int, float, str]:
        codes = set(x["checks"])
        if codes & {"scale_candidate", "overlap", "source_range", "scale_jump"}:
            tier = 0
        elif codes & {
            "invalid_scenarios",
            "tied_targets",
            "middle_mismatch",
            "probability_sum",
            "source_invalid",
            "probability_ranges_invalid",
            "probability_outside",
            "probability_infeasible",
            "opposing_calls",
            "boundary_change",
        }:
            tier = 1
        elif "unavailable" in codes:
            tier = 3
        else:
            tier = 2
        return tier, -x.get("gap", 0), x["id"]

    watch.sort(key=order)
    post = [x for x in visible if x["observations"]]
    post.sort(key=lambda x: ("stored_mismatch" not in x["observations"], -x["brier"], x["id"]))
    return dict(
        schema="scenariomark.review.v1",
        as_of=cutoff,
        inputs_only=inputs_only,
        gap=gap,
        direction_tolerance=direction_tolerance,
        summary=_summary(visible),
        groups={k: _summary(groups[k]) for k in sorted(groups)},
        input_queue=[x["id"] for x in watch],
        outcome_queue=[x["id"] for x in post],
        explanations=ADVICE.copy(),
        rows=visible,
    )
