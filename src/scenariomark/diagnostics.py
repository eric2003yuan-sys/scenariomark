"""Explain score movements and audit recorded or hypothetical forecast changes."""

from __future__ import annotations

from collections import Counter, defaultdict
from collections.abc import Iterable
from math import fsum
from statistics import fmean
from typing import Any

from .bounds import range_effect
from .records import utc
from .review import review
from .scoring import ROLES, _number, _text
from .stability import calibration_stability

Row = dict[str, Any]
EPS = 1e-12
UNSET = "(missing)"


def _role(name: Any) -> int:
    if name not in ROLES:
        raise ValueError("role must be low, middle or high")
    return ROLES.index(name)


def _plan(plan: Row) -> tuple[list[tuple[str, str]], list[Row]]:
    if not isinstance(plan, dict) or plan.keys() - {"periods", "rules", "expected_counts"}:
        raise ValueError("expected periods, rules or expected_counts in plan")
    starts = plan.get("periods", [])
    rules = plan.get("rules", [])
    if not isinstance(starts, list) or not isinstance(rules, list):
        raise ValueError("periods and rules must be lists")
    times: list[tuple[str, str]] = []
    for item in starts:
        if not isinstance(item, dict) or set(item) != {"name", "start"}:
            raise ValueError("each period needs name and start")
        name = _text(item["name"], "period")
        t = utc(item["start"])
        if (times and t <= times[-1][0]) or name in [x[1] for x in times]:
            raise ValueError("periods must have unique names and increasing starts")
        times.append((t, name))
    validated = []
    names = set()
    for rule in rules:
        if not isinstance(rule, dict) or "name" not in rule or "kind" not in rule:
            raise ValueError("each rule needs name and kind")
        key = _text(rule["name"], "name")
        if key in names:
            raise ValueError("duplicate rule name")
        names.add(key)
        r = dict(rule)
        kind = r["kind"]
        if kind not in ("shift", "transfer", "smooth"):
            raise ValueError("unknown rule kind")
        fields = {"name", "kind", "amount"}
        amount = _number(r.get("amount"), "amount")
        if not 0 < abs(amount) <= 1 or (kind != "shift" and amount < 0):
            raise ValueError("invalid adjustment size")
        r["amount"] = amount
        if kind == "shift":
            fields.update(("low", "high"))
            lo, hi = (_number(r.get(k), k) for k in ("low", "high"))
            if not 0 <= lo <= hi <= 1:
                raise ValueError("invalid probability range")
            if "role" in r:
                _role(r["role"])
                fields.add("role")
        elif kind == "transfer":
            fields.update(("from", "to"))
            if _role(r.get("from")) == _role(r.get("to")):
                raise ValueError("transfer needs two different roles")
        if "available_at" in r:
            r["available_at"] = utc(r["available_at"])
            fields.add("available_at")
        if set(r) != fields:
            raise ValueError("unknown or missing rule fields")
        validated.append(r)
    return times, validated


def _changed(p: list[float], rule: Row) -> tuple[list[float] | None, str]:
    d = rule["amount"]
    if rule["kind"] == "smooth":
        out = [(1 - d) * x + d / 3 for x in p]
    elif rule["kind"] == "transfer":
        i, j = _role(rule["from"]), _role(rule["to"])
        out = p.copy()
        size = min(d, p[i])
        out[i] -= size
        out[j] += size
    else:
        lo, hi = rule["low"], rule["high"]
        hits = [
            i
            for i, x in enumerate(p)
            if ("role" not in rule or rule["role"] == ROLES[i])
            and (abs(x - lo) <= EPS if lo == hi else lo <= x < hi or x == hi == 1)
        ]
        if len(hits) != 1:
            return None, "ambiguous" if hits else "not_triggered"
        i = hits[0]
        z = p[i] + d
        if not -EPS <= z <= 1 + EPS or p[i] >= 1 - EPS:
            return None, "outside_domain"
        z = max(0.0, min(1.0, z))
        out = [z if j == i else x * (1 - z) / (1 - p[i]) for j, x in enumerate(p)]
    if abs(fsum(out) - 1) > 1e-10 or min(out) < -EPS or max(out) > 1 + EPS:
        return None, "outside_domain"
    if max(abs(x - y) for x, y in zip(p, out, strict=True)) <= EPS:
        return None, "no_change"
    return out, "paired"


def _score(p: list[float], winner: int) -> tuple[float, float]:
    residuals = [(x - int(i == winner)) ** 2 for i, x in enumerate(p)]
    return fsum(residuals) / 3, (residuals[0] + residuals[2]) / 2


def _pair(row: Row, old: list[float], new: list[float]) -> Row:
    idx = _role(row["role"])
    a, b = _score(old, idx)
    c, d = _score(new, idx)
    return dict(
        id=row["id"],
        group=row["group"],
        event_id=row["event_id"],
        cluster=row["cluster"],
        period=row["period"],
        before=old,
        after=new,
        brier_before=a,
        brier_after=c,
        brier_saved=a - c,
        rps_before=b,
        rps_after=d,
        rps_saved=b - d,
    )


def _units(rows: list[Row]) -> dict[tuple[str, str], list[Row]]:
    result: dict[tuple[str, str], list[Row]] = defaultdict(list)
    for row in rows:
        result[(row["group"], row["cluster"])].append(row)
    return result


def _paired(rows: list[Row]) -> Row:
    batches = _units(rows)

    def avg(key: str) -> float | None:
        return fmean(r[key] for r in rows) if rows else None

    def eq(key: str) -> float | None:
        return (
            fmean(fmean(x[key] for x in batch) for batch in batches.values()) if batches else None
        )

    return dict(
        n=len(rows),
        events=len(batches),
        brier_before=avg("brier_before"),
        brier_after=avg("brier_after"),
        brier_saved=avg("brier_saved"),
        rps_before=avg("rps_before"),
        rps_after=avg("rps_after"),
        rps_saved=avg("rps_saved"),
        event_brier_saved=eq("brier_saved"),
        event_rps_saved=eq("rps_saved"),
        helped=sum(r["brier_saved"] > EPS for r in rows),
        hurt=sum(r["brier_saved"] < -EPS for r in rows),
        tied=sum(abs(r["brier_saved"]) <= EPS for r in rows),
        evidence="descriptive" if len(batches) >= 200 else "insufficient_data",
    )


def _pattern(periods: list[Row], kind: str) -> Row:
    """Use adjacent periods only. Never extrapolate from the last non-empty period."""
    if not periods or not periods[-1]["n"]:
        return dict(pattern="no_recent_pairs", action="wait_for_observations")
    seq = [p["brier_saved"] for p in periods]
    last = seq[-1]
    if len(seq) < 2 or seq[-2] is None:
        return dict(pattern="no_adjacent_comparison", action="collect_another_period")
    if min(x["events"] for x in periods[-2:]) < 200:
        limit = "insufficient_data"
    else:
        limit = "descriptive"
    if last < -EPS and seq[-2] > EPS:
        pattern = "reversal"
    elif last < -EPS and seq[-2] < -EPS:
        pattern = "repeated_harm"
    elif last < -EPS:
        pattern = "recent_harm"
    elif last > EPS and seq[-2] < -EPS:
        pattern = "recovery"
    elif last > EPS and seq[-2] > EPS:
        pattern = "repeated_gain"
    else:
        pattern = "mixed_or_tied"
    conflict = any(
        p["brier_saved"] * p[k] < 0 and abs(p[k]) > EPS and abs(p["brier_saved"]) > EPS
        for p in periods[-2:]
        for k in ("event_brier_saved", "rps_saved")
    )
    action = "keep_testing"
    if last < -EPS:
        action = "do_not_automate" if kind == "simulation" else "review_recorded_change"
    elif conflict:
        action = "check_weighting_and_metrics"
    return dict(
        pattern=pattern, action=action, recent_evidence=limit, metric_or_weight_conflict=conflict
    )


def _roles(rows: list[Row], batches: dict[tuple[str, str], list[Row]]) -> Row:
    """Decompose the mean Brier into three contributions on a fixed denominator."""
    if not rows:
        return {}
    result: Row = {}
    for i, k in enumerate(ROLES):
        totals = []
        clusters = []
        for entries in batches.values():
            part = []
            for x in entries:
                p = x["p"][i]
                y = int(x["role"] == k)
                part.append((p, y, (p - y) ** 2 / 3))
            totals.extend(part)
            clusters.append(tuple(fmean(values) for values in zip(*part, strict=True)))
        p0, y0, c0 = (fmean(values) for values in zip(*totals, strict=True))
        p1, y1, c1 = (fmean(values) for values in zip(*clusters, strict=True))
        result[k] = dict(
            predicted=p0,
            observed=y0,
            gap=y0 - p0,
            hits=sum(z[1] for z in totals),
            contribution=c0,
            equal_cluster=dict(predicted=p1, observed=y1, gap=y1 - p1, contribution=c1),
        )
    return result


def _summary(rows: list[Row]) -> Row:
    n = len(rows)
    batches = _units(rows)
    return dict(
        n=n,
        events=len(batches),
        brier=fmean(r["brier"] for r in rows) if n else None,
        rps=fmean(r["rps"] for r in rows) if n else None,
        loss_sum=fsum(r["brier"] for r in rows),
        event_brier=fmean(fmean(x["brier"] for x in batch) for batch in batches.values())
        if n
        else None,
        evidence="descriptive" if len(batches) >= 100 else "insufficient_data",
        calibration=_roles(rows, batches),
    )


def _segments(rows: list[Row], periods: list[str], field: str) -> Row:
    groups: dict[str, list[Row]] = defaultdict(list)
    for row in rows:
        groups[row["tags"].get(field, UNSET)].append(row)
    slices = []
    for name, data in sorted(groups.items()):
        bytime = [
            dict(period=p, **_summary([r for r in data if r["period"] == p])) for p in periods
        ]
        slices.append(dict(name=name, **_summary(data), periods=bytime))
    result: Row = {"field": field, "groups": slices, "change": None}
    if len(periods) < 2:
        return result
    na = sum(x["periods"][0]["n"] for x in slices)
    nb = sum(x["periods"][-1]["n"] for x in slices)
    if not na or not nb:
        return result
    terms = []
    for segment in slices:
        a, b = segment["periods"][0], segment["periods"][-1]
        wa, wb = a["n"] / na, b["n"] / nb
        mix = within = other = 0.0
        if wa and wb:
            mix = (wb - wa) * (a["brier"] + b["brier"]) / 2
            within = (wa + wb) * (b["brier"] - a["brier"]) / 2
        else:
            other = b["loss_sum"] / nb - a["loss_sum"] / na
        terms.append(
            dict(
                name=segment["name"],
                mix=mix,
                within=within,
                entry_exit=other,
                total=mix + within + other,
            )
        )
    result["change"] = dict(
        early=periods[0],
        late=periods[-1],
        terms=terms,
        **{k: fsum(t[k] for t in terms) for k in ("mix", "within", "entry_exit", "total")},
    )
    return result


def _before(raw: Any, row: Row) -> list[float] | Row:
    if not isinstance(raw, dict) or set(raw) not in (
        {"name", "known_at", "before", "cutoffs"},
        {"name", "known_at", "before_ranges", "cutoffs"},
    ):
        raise ValueError("change needs name, known_at, before and cutoffs")
    if utc(raw["known_at"]) > row["issued_at"]:
        raise ValueError("change was recorded after issue")
    bounds = raw["cutoffs"]
    if (
        not isinstance(bounds, list)
        or len(bounds) != 2
        or [_number(x, "cutoff") for x in bounds]
        != [row["scenarios"][j]["target"] for j in (0, 2)]
    ):
        raise ValueError("change has different cutoffs")
    if "before_ranges" in raw:
        return range_effect(raw["before_ranges"], row["p"], row["role"])
    p = raw["before"]
    if not isinstance(p, list) or len(p) != 3:
        raise ValueError("expected three earlier probabilities")
    values = [_number(x, "before") for x in p]
    if min(values) < 0 or max(values) > 1 or abs(fsum(values) - 1) > EPS:
        raise ValueError("invalid earlier distribution")
    return values


def _regrade(raw: Any, row: Row, cutoff: str | None) -> Row | None:
    """Two classifications of one archived observation, supplied by the caller."""
    if not isinstance(raw, dict) or set(raw) != {"known_at", "actual", "original", "revised"}:
        raise ValueError("regrade needs known_at, actual, original and revised")
    known = utc(raw["known_at"])
    if known <= row["issued_at"]:
        raise ValueError("regrade time must follow issue")
    if cutoff and known > cutoff:
        return None
    values = [x["label"] for x in row["scenarios"]]
    verdicts = [raw["original"], raw["revised"], row["winner"]]
    if any(v not in values for v in verdicts):
        raise ValueError("regrade winners must use the issued labels")
    return dict(
        known_at=known,
        actual=_number(raw["actual"], "archived observation"),
        original=verdicts[0],
        revised=verdicts[1],
        roles=[values.index(v) for v in verdicts],
    )


def _regrading(rated: list[Row], details: list[Row]) -> Row | None:
    """Hold each pair of probability vectors fixed across all three settlements."""
    common = {x["id"]: x for x in rated if "regrade" in x}
    if not common:
        return None

    def compare(data: list[Row], rule: bool) -> Row:
        versions = ("original", "revised", "primary")
        metric: dict[str, Any] = {}
        for j, key in enumerate(versions):
            values = []
            for p in data:
                idx = common[p["id"]]["regrade"]["roles"][j]
                x = _score(p["before"] if rule else p["p"], idx)[0]
                if rule:
                    x -= _score(p["after"], idx)[0]
                values.append(x)
            metric[key] = fmean(values) if values else None
        deltas = {}
        for key, a, b in (
            ("definition", "original", "revised"),
            ("endpoint", "revised", "primary"),
        ):
            deltas[key] = metric[b] - metric[a] if data else None
        return dict(
            n=len(data),
            clusters=len(_units(data)),
            label_changes=sum(
                common[p["id"]]["regrade"]["original"] != common[p["id"]]["regrade"]["revised"]
                for p in data
            ),
            endpoint_changes=sum(
                common[p["id"]]["regrade"]["revised"] != common[p["id"]]["winner"] for p in data
            ),
            **metric,
            **deltas,
        )

    return dict(
        brier=compare(list(common.values()), False),
        savings=[
            dict(
                name=r["name"],
                kind=r["kind"],
                **compare([p for p in r["pairs"] if p["id"] in common], True),
            )
            for r in details
        ],
        interpretation="Only the first comparison holds the archived observation fixed. The last comparison can also reflect changes in timing, source or definition.",
    )


def _range_stress(rated: list[Row], details: list[Row]) -> Row | None:
    """Compare two settlement conventions without changing probabilities or outcomes."""
    exposed: dict[str, Row] = {}
    for r in rated:
        if "source_ranges" not in r:
            continue
        labels = [t["label"] for t in r["scenarios"]]
        low, middle, high = [r["source_ranges"][k] for k in labels]
        if not low[1] < middle[0] <= middle[1] < high[0]:
            continue
        alternative = 0 if r["actual"] <= low[1] else 2 if r["actual"] >= high[0] else 1
        r["edge_winner"] = labels[alternative]
        r["edge_cutoffs"] = [low[1], high[0]]
        exposed[r["id"]] = r
    if not exposed:
        return None

    def summary(data: list[Row], rule: bool) -> Row:
        outcomes = []
        for p in data:
            row = exposed[p["id"]]
            labels = [t["label"] for t in row["scenarios"]]
            idx = labels.index(row["edge_winner"])
            x = _score(p["before"] if rule else p["p"], idx)[0]
            if rule:
                x -= _score(p["after"], idx)[0]
            outcomes.append(x)
        return dict(
            n=len(data),
            clusters=len(_units(data)),
            changed=sum(
                exposed[p["id"]]["winner"] != exposed[p["id"]]["edge_winner"] for p in data
            ),
            issued=fmean(p["brier_saved"] if rule else p["brier"] for p in data) if data else None,
            edge=fmean(outcomes) if data else None,
        )

    def run(data: list[Row], rule: bool) -> Row:
        eligible = [p for p in data if p["id"] in exposed]
        covered = [p for p in eligible if len(exposed[p["id"]]["matching_ranges"]) == 1]
        return dict(all=summary(eligible, rule), covered=summary(covered, rule))

    return dict(
        brier=run(rated, False),
        savings=[dict(name=r["name"], kind=r["kind"], **run(r["pairs"], True)) for r in details],
        interpretation="Sensitivity only. Enter each outer category at its nearest range edge. Outcomes inside one range form a selected subset. A price or measured value alone cannot settle a narrative.",
    )


def diagnose(records: Iterable[Row], *, plan: Row | None = None, as_of: str | None = None) -> Row:
    """Compare score changes within cohorts. Recorded changes and simulations are distinct."""
    cfg = {} if plan is None else plan
    starts, rules = _plan(cfg)
    cutoff = utc(as_of) if as_of is not None else None
    raw = list(records)
    if not all(isinstance(r, dict) for r in raw):
        raise ValueError("records must be objects")
    base = review(
        [
            {k: v for k, v in r.items() if k not in ("tags", "change", "cluster", "regrade")}
            for r in raw
        ],
        as_of=cutoff,
    )
    src = {r["id"]: r for r in raw}
    names = [name for start, name in starts if cutoff is None or start <= cutoff]
    rows = base["rows"]
    interval_checks: list[Row] = []
    logged: dict[str, list[Row]] = defaultdict(list)
    skipped: dict[str, Counter[str]] = defaultdict(Counter)
    for row in rows:
        t = row["issued_at"]
        if starts:
            periods = [name for start, name in starts if start <= t]
            if not periods:
                raise ValueError("a record precedes the first period")
            row["period"] = periods[-1]
        else:
            row["period"] = t[:7]
        r = src[row["id"]]
        row["cluster"] = _text(r.get("cluster", row["event_id"]), "cluster")
        extra = r.get("tags", {})
        if (
            not isinstance(extra, dict)
            or "group" in extra
            or UNSET in extra.values()
            or row["group"] == UNSET
        ):
            raise ValueError("tags must be a mapping without reserved names or values")
        row["tags"] = {
            "group": row["group"],
            **{_text(k, "field"): _text(v, "tag") for k, v in extra.items()},
        }
        if row["status"] == "scored":
            row["p"] = [x["probability"] for x in row["scenarios"]]
            if "regrade" in r:
                old_judgment = _regrade(r["regrade"], row, cutoff)
                if old_judgment is not None:
                    row["regrade"] = old_judgment
        if "change" in r:
            c = r["change"]
            if not isinstance(c, dict):
                raise ValueError("expected a change object")
            key = _text(c.get("name"), "change name")
            if key in {rule["name"] for rule in rules}:
                raise ValueError("logged and simulated names must differ")
            if row["status"] != "scored":
                skipped[key][row["status"]] += 1
                continue
            try:
                old = _before(c, row)
            except ValueError as exc:
                skipped[key][str(exc)] += 1
                row["change_error"] = str(exc)
                continue
            row["change_name"] = key
            row["change_known_at"] = utc(c["known_at"])
            if isinstance(old, dict):
                interval_checks.append(
                    dict(
                        name=key,
                        id=row["id"],
                        period=row["period"],
                        before_ranges=[list(t) for t in c["before_ranges"]],
                        bounds=old,
                    )
                )
            else:
                logged[key].append(_pair(row, old, row["p"]))
    if not starts:
        names = sorted({r["period"] for r in rows})
        if names:

            def index(month: str) -> int:
                return int(month[:4]) * 12 + int(month[5:7]) - 1

            start, end = index(names[0]), index(cutoff[:7] if cutoff else names[-1])
            if end - start > 1200:
                raise ValueError("supply explicit periods for spans longer than 100 years")
            names = [f"{i // 12:04d}-{i % 12 + 1:02d}" for i in range(start, end + 1)]
    counts = Counter(r["period"] for r in rows)
    expected = cfg.get("expected_counts")
    if expected is not None:
        if (
            not isinstance(expected, dict)
            or any(type(n) is not int or n < 0 for n in expected.values())
            or {k: counts[k] for k in names} != expected
        ):
            raise ValueError("independent period counts do not match visible input")
    rated = [r for r in rows if r["status"] == "scored"]
    dimensions = sorted({k for r in rated for k in r["tags"]})
    details: list[Row] = []

    def collect(name: str, kind: str, matched: list[Row], issues: Counter[str]) -> None:
        periods = [
            dict(period=w, **_paired([p for p in matched if p["period"] == w])) for w in names
        ]
        by_tag: dict[str, dict[str, Row]] = {}
        for k in dimensions:
            grouped: dict[str, list[Row]] = defaultdict(list)
            for p in matched:
                grouped[tagmap[p["id"]].get(k, UNSET)].append(p)
            by_tag[k] = {}
            for label, g in sorted(grouped.items()):
                recent = [
                    dict(period=w, **_paired([p for p in g if p["period"] == w]))
                    for w in names[-2:]
                ]
                by_tag[k][label] = {**_paired(g), "recent": recent, **_pattern(recent, kind)}

        details.append(
            dict(
                name=name,
                kind=kind,
                summary=_paired(matched),
                periods=periods,
                skipped=dict(issues),
                by_tag=by_tag,
                pairs=matched,
                **_pattern(periods, kind),
            )
        )

    tagmap = {r["id"]: r["tags"] for r in rated}
    for key in sorted(set(logged) | set(skipped)):
        collect(key, "recorded", logged[key], skipped[key])
    for rule in rules:
        pairs = []
        missed: Counter[str] = Counter()
        for row in rated:
            if rule.get("available_at", "") > row["issued_at"]:
                missed["rule_not_yet_available"] += 1
                continue
            proposal, reason = _changed(row["p"], rule)
            if proposal is None:
                missed[reason] += 1
                continue
            pairs.append(_pair(row, row["p"], proposal))
        collect(rule["name"], "simulation", pairs, missed)
        details[-1]["spec"] = rule
    versions = [x for x in rows if "score_delta" in x]
    return dict(
        schema="scenariomark.diagnose.v1",
        revision_pairs=len(versions),
        revision_delta={
            k: fmean(r["score_delta"][k] for r in versions) if versions else None
            for k in ("brier", "rps")
        },
        as_of=cutoff,
        summary={
            **base["summary"],
            "clusters": len(_units(rated)),
            "sample_status": "INSUFFICIENT DATA" if len(_units(rated)) < 200 else "DESCRIPTIVE",
        },
        input_counts={k: counts[k] for k in names},
        independent_counts_checked=expected is not None,
        periods=[
            dict(period=w, **_summary([r for r in rated if r["period"] == w])) for w in names
        ],
        dimensions=[_segments(rated, names, k) for k in dimensions],
        validity_notes=[
            "A period refers to issue time. Resolution must be visible at the cutoff.",
            "Patterns describe historical directions. They are insufficient to prove a causal effect.",
            "Simulations are not logged interventions. Check the original coverage and the comparator.",
        ],
        trials=len(details),
        interval_checks=interval_checks,
        regrading=_regrading(rated, details),
        range_stress=_range_stress(rated, details),
        order_check=calibration_stability(
            [(p, int(row["role"] == ROLES[i])) for row in rated for i, p in enumerate(row["p"])]
        )
        if rated
        else None,
        rules=details,
        rows=rows,
        explanations=base["explanations"],
    )
