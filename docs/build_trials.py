"""Build two local web tools. Only synthetic and pinned public data enter these pages."""

import csv
import io
import json
import re
from datetime import datetime
from hashlib import sha256
from pathlib import Path

from build_site import foot, head, nav

here = Path(__file__).resolve().parent
web = here.parent / "web"
repo = "https://github.com/eric2003yuan-sys/scenariomark"
public = "https://eric2003yuan-sys.github.io/scenariomark"
sample_market = "3zspH9sSzMlbFQLn9GKR"
market_link = f"https://api.manifold.markets/v0/market/{sample_market}"
hashes = {
    "B.csv": "a7692b87865b0a6cbec02f9ddb7be0da72c4596e2ad5b25552d256337ec359cc",
    "outcomes.csv": "8e526bbbb42a8da5c1cf6bed4a6f645c60ba34a2827d50a1dbd8c9f2286b3950",
}


def league():
    path = here.parent / "examples" / "league"

    def read(key):
        content = (path / key).read_bytes()
        if sha256(content).hexdigest() != hashes[key]:
            raise ValueError("Unexpected football input. Verify the public source.")
        return list(csv.DictReader(io.StringIO(content.decode("utf-8-sig"))))

    scores = {(r["event_id"], r["event_date"]): int(r["actual"]) for r in read("outcomes.csv")}
    rows = read("B.csv")
    assert len(rows) == len(scores) == len({r["event_id"] for r in rows}) == 380
    buf = io.StringIO()
    writer = csv.writer(buf, lineterminator="\n")
    writer.writerow(["event_id", "event_date", "p_away", "p_draw", "p_home", "result"])
    for r in rows:
        y = scores[r["event_id"], r["event_date"]]
        writer.writerow(
            [
                r["event_id"],
                r["event_date"],
                r["p_low"],
                r["p_mid"],
                r["p_high"],
                "1" if y > 0 else "2" if y < 0 else "X",
            ]
        )
    return buf.getvalue()


def epoch(s):
    return int(datetime.fromisoformat(s + "+00:00").timestamp()) * 1000


def market(name, label, end, resolved=None, kind="BINARY"):
    result = dict(
        id=name,
        outcomeType=kind,
        createdTime=epoch("2025-01-01T00:00:00"),
        closeTime=epoch(end),
        isResolved=label is not None,
    )
    if label is not None:
        result.update(resolution=label, resolutionTime=epoch(resolved or end))
    return result


def build():
    matches = league()
    markets = [
        market("orchard", "YES", "2025-01-31T12:00:00", "2025-02-01T08:00:00"),
        market("bridge", "NO", "2025-02-22T17:00:00", "2025-02-21T17:00:00"),
        market("parcel", "YES", "2025-03-12T12:00:00"),
        market("tide", "NO", "2025-03-14T18:00:00"),
        market("open", None, "2025-05-01T12:00:00"),
        market("void", "CANCEL", "2025-02-01T00:00:00"),
        market("partial", "MKT", "2025-02-01T00:00:00"),
    ]
    log = """market_id,forecasted_at,p_yes
orchard,2025-01-02T09:00:00Z,0.35
orchard,2025-01-31T08:00:00Z,0.75
bridge,2025-02-02T15:00:00Z,0.20
bridge,2025-02-19T14:00:00Z,0.80
bridge,2025-02-21T17:00:00Z,0.01
parcel,2025-03-01T00:00:00Z,0.65
parcel,2025-03-11T14:00:00Z,0.55
tide,2025-03-02T20:00:00Z,0.35
open,2025-03-01T11:00:00Z,0.40
void,2025-01-21T08:00:00Z,0.55
partial,2025-01-22T12:00:00Z,0.50
unknown,2025-01-30T08:00:00Z,0.30
"""
    guide = f"""market_id,forecasted_at,p_yes
{sample_market},2022-07-01T12:00:00Z,0.65
{sample_market},2022-10-01T12:00:00Z,0.25
{sample_market},2022-11-08T07:59:00Z,0.01
"""
    market_json = json.dumps(markets, indent=2) + "\n"
    for name, data in [
        ("football.csv", matches),
        ("market-log.csv", log),
        ("market-example.json", market_json),
    ]:
        (here / name).write_text(data, encoding="utf-8", newline="\n")
    tools = [
        dict(
            PAGE="markets",
            KIND="Manifold",
            EYEBROW="Prediction markets · Manifold",
            TITLE="Did your last forecast beat your first?",
            DESC="Match a dated YES forecast log to Manifold resolutions. Catch updates made after close and compare revisions on the same binary markets.",
            PRIMARY="Check my markets",
            CSV="market-log.csv",
            CSVLABEL="1 · Your forecast log",
            HELP='Use a CSV or paste spreadsheet rows with a header. For the second input use a Manifold market JSON response or an array of responses. <a href="market-example.json" download>Download example JSON</a> or <a href="#collect">collect several public resolutions</a>.',
            PLACE="market_id,forecasted_at,p_yes",
            SECOND='<div><div class="row"><label for="json">2 · Manifold market JSON</label><input type="file" id="jsonFile" accept=".json" aria-label="Choose market JSON"></div><textarea spellcheck="false" autocomplete="off" id="json" placeholder="Paste a market object or an array"></textarea></div>',
            EXTRA='<a href="#how">Try one real resolution</a>',
            CONTROL='<label>Lead time <select id="lead"><option value="0">Before cutoff</option><option value="24">At least 24 hours</option><option value="168">At least 7 days</option></select></label>',
            EFFECT="First and last estimates",
            SERIES="By resolution month",
            GROUP="",
            NOTE="The last column compares only markets with at least two eligible forecasts. Empty months are omitted. The cutoff is the earlier of close and resolution.",
            GUIDE=f"""<p><strong>Try a real resolution without an account.</strong> Use the market ID from the <a rel="noreferrer" target="_blank" href="https://docs.manifold.markets/api">Manifold API guide</a>. The forecast log below is fictional. No private account or trading data is needed.</p>
<ol><li>Open the <a target="_blank" rel="noreferrer" href="{market_link}">public market response ↗</a> and save or copy the JSON.</li>
<li><button id="guide">Load three fictional forecasts</button> This replaces the current inputs.</li>
<li>Paste the response in the second box and run the check. The row at the cutoff should be excluded. Inspect the two earlier probabilities and their scores.</li></ol>
<p id="collect"><strong>Have a list of public market IDs?</strong> <a href="manifold_export.py" id="collector" download>Download the optional Python exporter</a> or <a href="{repo}/blob/main/docs/markets.md#collect-several-public-resolutions">see the batch instructions</a>. Its online modes send only the IDs you specify to Manifold. Your forecast log stays local. The offline mode cleans an existing export without a connection.</p>
<p><strong>For your own log</strong> use one row per forecast with the market ID, UTC issue time ending in Z and a YES probability between 0 and 1. Repeated market IDs are revisions. Equal issue times on a single market stop the import. Choose a lead time above to hold out late forecasts.</p>
<p>Use a saved <code>GET /v0/market/[ID]</code> response or an array of Manifold market objects, including the market ID, type, creation, close, resolution time and status. Keep timestamps in milliseconds. Only resolved BINARY markets with a YES or NO result qualify. Missing markets, unresolved, cancelled, fractional and nonbinary outcomes are listed separately.</p>
<p>Binary Brier is (forecast − outcome)², where YES is 1 and NO is 0. Each scored market counts once. No market price is substituted for your forecasts. This tool reads local exports. It does not connect to a trading account or fetch data automatically. <a href="{repo}/blob/main/docs/markets.md">Format and checks ↗</a></p>""",
            fixture=dict(csv=log, json=market_json, guide=guide, label="Fictional markets"),
        ),
        dict(
            PAGE="football",
            KIND="Football",
            EYEBROW="Football · 1X2 forecasts",
            TITLE="Where did the match forecast go wrong?",
            DESC="Inspect home, draw and away probabilities for 380 Premier League matches. Try your own match file and see whether a fixed confidence change would have helped.",
            PRIMARY="Check my CSV",
            CSV="football.csv",
            CSVLABEL="One row per settled match",
            HELP='Use the six-column template or the original <a href="https://github.com/serayd61/football-predictions-open-data" target="_blank" rel="noreferrer">Football Analytics data/all.csv</a>. Enter 1 for home, X for draw or 2 for away.',
            PLACE="event_id,event_date,p_away,p_draw,p_home,result",
            SECOND="",
            EXTRA='<label><input type="checkbox" id="round"> Allow totals within 0.0001 of 1 and rescale proportionally</label>',
            CONTROL='<a href="#how" class="small">Data credit and rounding</a>',
            EFFECT="Error by outcome",
            SERIES="Where did the trial help?",
            GROUP='<label>Group by <select id="group"><option value="month">Match month</option><option value="league">Competition</option></select></label>',
            NOTE="Positive savings mean lower loss after the simulated change. Each month uses the match date, not an inferred forecast date. Empty months are omitted. Compare only within the same scope.",
            GUIDE=f"""<p><strong>Bundled season.</strong> FiveThirtyEight SPI, 2022/23 Premier League, <a href="https://creativecommons.org/licenses/by/4.0/">CC BY 4.0</a>. We joined the archived B snapshot to final margins by fixture and date, converted margins to 1/X/2 and kept the published probabilities. The CSV preserves their original precision. <a href="{repo}/tree/main/examples/league">Source, license and checks ↗</a>.</p>
<p><strong>Rounding.</strong> The public example rescales each rounded row by its sum if it is within 0.0001 of one. Your own import starts in strict mode. If you enable rounding, the report counts every rescaled row. Duplicate IDs and incomplete results stop the calculation.</p>
<p><strong>Scoring.</strong> The order is away win, draw, home win. Mean Brier averages the three squared probability errors. The sum convention is three times that mean. Ranked probability score (RPS) averages the squared cumulative errors at the two boundaries. Lower scores are better. We show percentage-point gaps as pp.</p>
<p><strong>Trial.</strong> Replace each probability p with 0.9 × p + 0.1 ÷ 3. A positive saving means the trial reduced Brier error. Testing one rule on past matches cannot establish future improvement. These public archive timestamps do not establish when each forecast was issued.</p>
<p><a href="{repo}/blob/main/docs/football.md">File formats and hand calculation ↗</a> · <a href="compare.html#paste">Compare two versions</a></p>""",
            fixture=dict(csv=matches, label="Public example · 2022/23 Premier League"),
        ),
    ]
    for opt in tools:
        key = opt["PAGE"]
        data = opt.pop("fixture")
        data.update(type=key, primary=opt["PRIMARY"])
        opt.update(
            HEAD=head,
            NAV=nav.replace(f'href="{key}.html"', f'href="{key}.html" aria-current="page"'),
            FOOT=foot,
            FIXTURE=json.dumps(data, ensure_ascii=True).replace("<", r"\u003c"),
        )
        text = (web / "trial.html.in").read_text(encoding="utf-8")
        for k, v in opt.items():
            text = text.replace("<!--" + k + "-->", v)
        if re.search("<!--[A-Z]+-->", text):
            raise ValueError("Unfilled template field")
        for token, files in [
            ("THEME", ["site.css", "trial.css"]),
            ("MODULES", ["delimited.js", "trial-math.js", "trial-ui.js"]),
        ]:
            code = "\n".join((web / file).read_text(encoding="utf-8") for file in files)
            text = text.replace("/* " + token + " */", code)
        (here / (key + ".html")).write_text(text, encoding="utf-8", newline="\n")


if __name__ == "__main__":
    build()
