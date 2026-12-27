"""Build the home-win replay from two explicit, hash-pinned public fixtures."""

import csv
import hashlib
import io
import json
from decimal import ROUND_HALF_UP, Decimal
from math import ceil, floor
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
WEB = ROOT / "web"
DATA = ROOT / "examples" / "home-win"
FIXTURES = {
    "independent-counts.csv": "f3ac23630e2fb3344302dbc206edc05db6749ba216d9aa175aeec563f295c71c",
    "missing-band.csv": "e9167b6fcfdf5e031299a4a1eb2302a29a7f9dc387e1b9b65360d7944cb5658c",
    "complete-month.csv": "bfcf9607f5f821fb924f5d19b4e85c32a9f81306c92f248febc3f6e645a82fe8",
    "monthly.csv": "050f09a177067a10cfdc9a98ede00460d2b79edfba8834d2178efe62791caf75",
    "synthetic.csv": "1d9fcdac03692c91f727112c4cf2f8cd8ac06dd1f4c5ab01cfacec66336a0182",
}
WINDOWS = {"sep": [9], "oct": [10], "nov": [11], "later": [10, 11], "all": [9, 10, 11]}
EPS = Decimal("0.00005")


def fixture(name):
    text = (DATA / name).read_text(encoding="utf-8")
    if hashlib.sha256(text.encode()).hexdigest() != FIXTURES[name]:
        raise ValueError(f"Check the published data version before rebuilding {name}")
    return text


def combine(group):
    n = sum(x["n"] for x in group)
    predicted = sum(x["p"] * x["n"] for x in group)
    actual = sum(x["y"] * x["n"] for x in group)
    # Only display an inferred integer count when the published precision fixes it uniquely.
    wins = sum(x["wins"] for x in group)
    return dict(
        n=n,
        p=predicted / n,
        y=actual / n,
        gap=(actual - predicted) / n,
        res=actual - predicted,
        low=(wins - predicted) / n - EPS,
        high=(wins - predicted) / n + EPS,
        obsLo=wins,
        obsHi=wins,
    )


def replay(text):
    cells = []
    for raw in csv.DictReader(io.StringIO(text)):
        n = int(raw["n"])
        p, y = (Decimal(raw[key]) for key in ("mean_predicted", "observed_rate"))
        lo, hi = (Decimal(raw[key]) for key in ("bin_low", "bin_high"))
        wins = max(0, ceil((y - EPS) * n))
        if wins != min(n, floor((y + EPS) * n)):
            raise ValueError("The event total is ambiguous at this precision")
        cells.append(
            dict(
                n=n,
                p=p,
                y=y,
                wins=wins,
                bin=int(lo * 10),
                month=int(raw["month"][-2:]),
                market=raw["market"],
                max_p=min(hi, (p + EPS) * n - lo * (n - 1)),
            )
        )
    home = [x for x in cells if x["market"] == "1X2_home"]
    september = [x for x in home if x["month"] == 9]

    def offset(group):
        return combine(group)["gap"].quantize(Decimal(".0001"), rounding=ROUND_HALF_UP)

    local = offset([x for x in september if x["bin"] == 5])
    shared = offset(september)
    alternate = offset([x for x in september if x["bin"] != 5])
    if (local, shared, alternate) != (Decimal(".0644"), Decimal(".0313"), Decimal(".0270")):
        raise ValueError("The fixed September offsets no longer match")
    shifts = {"target": local, "shared": shared, "half": local / 2, "other": alternate}
    focus, distribution, policy, joint = {}, {}, {}, {}
    for key, window in WINDOWS.items():
        group = [x for x in home if x["month"] in window]
        total = combine(group)
        # In October the sole forecast above 90% was 90.94%. No broad shift requires clipping.
        if any(x["max_p"] + shared > 1 for x in group):
            raise ValueError("The old no-clipping identity needs a bound here")
        distribution[key] = [
            dict(bin=i, **combine(rows))
            for i in range(10)
            if (rows := [x for x in group if x["bin"] == i])
        ]
        focus[key] = {}
        for label, bins in (("all", range(10)), ("target", [5]), ("middle", [3, 4])):
            selected = combine([x for x in group if x["bin"] in bins])
            selected["share"] = selected["res"] / total["res"]
            if label == "target":
                selected["rest"] = combine([x for x in group if x["bin"] != 5])["gap"]
                if key in ("oct", "nov", "later"):
                    selected["trial"] = {
                        k: dict(mean_saved=h * (2 * selected["gap"] - h))
                        for k, h in shifts.items()
                    }
            focus[key][label] = selected
        if key in ("oct", "nov", "later"):
            policy[key] = {}
            for name, scope, d in (
                ("broad", "all", shared),
                ("local", "target", local),
                ("pooled_local", "target", shared),
                ("middle", "middle", shared),
            ):
                item = focus[key][scope]
                policy[key][name] = dict(
                    n=item["n"],
                    gain=d * (2 * item["gap"] - d) * item["n"] / total["n"],
                    low=d * (2 * item["low"] - d) * item["n"] / total["n"],
                    high=d * (2 * item["high"] - d) * item["n"] / total["n"],
                )
            margins = [
                combine([x for x in cells if x["month"] in window and x["market"] == outcome])
                for outcome in ("1X2_home", "1X2_draw", "1X2_away")
            ]
            if (
                any(x["n"] != total["n"] for x in margins)
                or sum(x["obsLo"] for x in margins) != total["n"]
            ):
                raise ValueError("Check the three outcome populations")
            vector = [shared, -shared / 2, -shared / 2]
            gain = sum(v * (2 * x["gap"] - v) for x, v in zip(margins, vector, strict=True)) / 3
            lower = (
                sum(
                    v * (2 * (x["low"] if v > 0 else x["high"]) - v)
                    for x, v in zip(margins, vector, strict=True)
                )
                / 3
            )
            joint[key] = dict(
                equal=dict(
                    n=total["n"],
                    gain=gain,
                    preclip_min=lower,
                    coarse_lower=gain - 4 * EPS * sum(map(abs, vector)) / 3,
                )
            )
    return dict(pre=dict(focus=focus, distribution=distribution, policy=policy), joint=joint)


def build():
    text = fixture("monthly.csv")
    seed = dict(
        **replay(text),
        demo=fixture("synthetic.csv"),
        original=text,
        missing=fixture("missing-band.csv"),
        complete=fixture("complete-month.csv"),
        totals=fixture("independent-counts.csv"),
    )
    payload = json.dumps(
        seed, default=float, ensure_ascii=True, allow_nan=False, separators=(",", ":")
    )
    template = (WEB / "forward.html.in").read_text(encoding="utf-8")
    scripts = "\n".join(
        (WEB / name).read_text(encoding="utf-8")
        for name in ("delimited.js", "forward-math.js", "forward-counts.js", "forward.js")
    )
    page = template.replace("/* STYLE */", (WEB / "forward.css").read_text(encoding="utf-8"))
    page = page.replace("/* SCRIPT */", scripts).replace(
        "<!--DATA-->", payload.replace("<", r"\u003c")
    )
    (ROOT / "docs" / "forward.html").write_text(page, encoding="utf-8", newline="\n")


if __name__ == "__main__":
    build()
