"""Publish the reproducible fictional example. Never take input from a local report."""

import json
from pathlib import Path

from scenariomark import diagnose, diagnosis_example, render_diagnosis

here = Path(__file__).resolve().parent
repo = "https://github.com/eric2003yuan-sys/scenariomark"
site = "https://eric2003yuan-sys.github.io/scenariomark"


def build():
    rows, plan = diagnosis_example()
    result = diagnose(rows, plan=plan)
    assert len(rows) == 216 and all(r["id"].startswith("Parcel-") for r in rows)
    example = next(t for t in result["rules"] if t["name"] == "Transfer to on time")
    assert example["pattern"] == "repeated_harm"
    assert [r["n"] for r in example["periods"]] == [70] * 3
    report = render_diagnosis(result)
    report = report.replace(
        "<title>ScenarioMark · Forecast diagnostics</title>",
        f"""<title>Did a forecast correction stop helping? · ScenarioMark</title>
        <meta name="description" content="Explore 216 fictional deliveries. Check when a correction stopped helping, compare earlier labels and test how scoring cutoffs affect the result.">
        <link rel="canonical" href="{site}/diagnosis.html">
        <meta property="og:title" content="Did a forecast correction stop helping?">
        <meta property="og:image" content="{site}/diagnosis.png">
        <style>.local-links{{display:flex;flex-wrap:wrap;gap:7px 16px;font-size:14px;margin:5px 0 20px}}.local-links a{{color:#096650;font-weight:600;text-decoration:underline;text-underline-offset:4px}}.local-links a:hover{{color:#a14120}}.local-links code{{overflow-wrap:anywhere}}.local-links p{{margin:0}}</style>""",
    )
    report = report.replace(
        "<main>",
        f"""<main><div class="local-links">
        <a href="index.html">← Home</a>
        <a href="#rules">See the reversal</a>
        <a href="#regrading">Test the labels</a>
        <a href="#edges">Change the cutoff</a>
        <a href="parcels.jsonl" download>Example JSONL ↓</a>
        <a href="plan.json" download>Plan ↓</a>
        <a href="{repo}/blob/main/docs/diagnose.md">Use your own history</a>
        <a href="{repo}/issues/new?template=feedback.md">Give feedback</a>
        <p>Fictional deliveries · The same change helped in month 1 and hurt in months 2 and 3. Choose <strong>Transfer to on time</strong> to inspect the 210 pairs. Want to paste a table? Try <a href="markets.html">Manifold</a>, <a href="football.html">football</a> or <a href="calibration.html#paste">binary events</a>.</p>
        </div>""",
    )
    assert "Fictional deliveries" in report and 'id="regrading"' in report
    for file, content in [
        ("diagnosis.html", report),
        ("parcels.jsonl", "".join(json.dumps(r, allow_nan=False) + "\n" for r in rows)),
        ("plan.json", json.dumps(plan, allow_nan=False, indent=2) + "\n"),
    ]:
        (here / file).write_text(content, encoding="utf-8", newline="\n")


if __name__ == "__main__":
    build()
