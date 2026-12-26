"""Reproduce the coverage case from pinned CSV snapshots. See README for attribution."""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
import unicodedata
from datetime import datetime
from pathlib import Path
from statistics import fmean

from scenariomark import compare_csv

HASHES = {
    "fa-all.csv": "b45f907ff00114e6fab6ecb3cb997ff181a6631e27dc3e0981f2aab6bd1e4a07",
    "futlo-11.csv": "24830feb2d8deb9e9d0a11ee418d0d8188d5a1c1ef11a6463d2666d293e60f17",
    "futlo-12.csv": "37631cc6448ec2fdf00a707803900ff643cd1a8712989a2d078ae08197a59ce6",
}


def read(path):
    if path.name in HASHES and hashlib.sha256(path.read_bytes()).hexdigest() != HASHES[path.name]:
        raise ValueError(f"Wrong snapshot: {path.name}")
    with path.open(encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def kickoff(row):
    return datetime.fromisoformat(
        (row.get("kickoff_utc") or row["date_utc"]).replace("Z", "+00:00")
    )


def key(row, aliases):
    league = row["league"].removeprefix("UEFA ")
    if row["country"] == "Austria":
        league = "Bundesliga AT"
    league = {
        "La Liga": "LaLiga",
        "Primeira Liga": "Liga Portugal",
        "Superliga": "Superligaen",
    }.get(league, league)
    names = []
    for v in (row["home_team"], row["away_team"]):
        name = unicodedata.normalize("NFD", aliases.get(v, v).casefold())
        names.append("".join(c for c in name if c.isalnum()))
    return "|".join([kickoff(row).date().isoformat(), league, *names])


def indexed(items, aliases):
    rows = {}
    for r in items:
        if "2026-11-26" <= kickoff(r).date().isoformat() <= "2026-12-09":
            event = key(r, aliases)
            if event in rows:
                raise ValueError(f"Non-unique event: {event}")
            rows[event] = r
    return rows


def goals(row):
    return tuple(int(row.get(k + "_score") or row[k + "_goals"]) for k in ("home", "away"))


def probability(row):
    return [row[k] for k in ("p_away", "p_draw", "p_home")]


def stats(rows):
    def loss(r):
        home, away = goals(r)
        outcome = 0 if home < away else 2 if home > away else 1
        return sum((float(p) - int(i == outcome)) ** 2 for i, p in enumerate(probability(r)))

    return dict(n=len(rows), brier_sum_raw=fmean(loss(r) for r in rows))


def pair(a, b, ids):
    keys = sorted(ids)
    return dict(fa=stats([a[k] for k in keys]), futlo=stats([b[k] for k in keys]))


def export(folder, name, index):
    with (
        (folder / f"{name}.csv").open("x", encoding="utf-8", newline="") as f,
        (folder / f"{name}-results.csv").open("x", encoding="utf-8", newline="") as g,
    ):
        w, z = csv.writer(f), csv.writer(g)
        w.writerow(["event_id", "event_date", "p_low", "p_mid", "p_high"])
        z.writerow(["event_id", "event_date", "actual"])
        for event, row in sorted(index.items()):
            day = kickoff(row).date().isoformat()
            w.writerow([event, day, *probability(row)])
            home, away = goals(row)
            z.writerow([event, day, home - away])


def main(src, dest):
    fa = read(src / "fa-all.csv")
    fu = read(src / "futlo-11.csv") + read(src / "futlo-12.csv")
    aliases = {r["FA"]: r["FUTLO"] for r in read(Path(__file__).with_name("aliases.csv"))}
    a, b = indexed(fa, aliases), indexed(fu, aliases)
    common = a.keys() & b.keys()
    agreed = {k for k in common if goals(a[k]) == goals(b[k])}
    conflicts = common - agreed
    if len(conflicts) != 1 or a[next(iter(conflicts))]["fixture_id"] != "5868088":
        raise ValueError("The pinned conflict list changed. Inspect sources first.")
    # Only the sensitivity check uses the club report. Do not modify the input.
    dispute = next(iter(conflicts))
    corrected = {**a, dispute: {**a[dispute], "home_score": "0", "away_score": "5"}}
    same_time = {k for k in agreed if kickoff(a[k]) == kickoff(b[k])}
    exact = {k for k in agreed if key(a[k], {}) == key(b[k], {})}
    study = dict(
        full=dict(fa=stats(fa), futlo=stats(fu)),
        window=dict(fa=stats(a.values()), futlo=stats(b.values())),
        agreed=pair(a, b, agreed),
        time_agreed=pair(a, b, same_time),
        official=pair(corrected, b, common),
        no_alias=pair(a, b, exact),
    )
    dest.mkdir(parents=True, exist_ok=False)
    export(dest, "A", a)
    export(dest, "B", b)
    report = compare_csv(
        dest / "A.csv",
        dest / "B.csv",
        dest / "A-results.csv",
        check_outcomes=dest / "B-results.csv",
        low=-1,
        high=1,
        allow_rounding=True,
    )
    included = {x["event_id"] for x in report["events"] if x["included"]}
    if included != agreed or len(included) != 215:
        raise ValueError("Unexpected pair selection")
    for name, item in (("study", study), ("audit", report)):
        (dest / f"{name}.json").write_text(
            json.dumps(item, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
        )
    print(json.dumps(study, indent=2))


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("inputs", type=Path)
    cli.add_argument("new_folder", type=Path)
    args = cli.parse_args()
    main(args.inputs, args.new_folder)
