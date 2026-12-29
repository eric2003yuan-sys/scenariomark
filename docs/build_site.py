"""Regenerate the landing page and local calibration calculator from synthetic inputs."""

import json
from pathlib import Path

here = Path(__file__).resolve().parent
web = here.parent / "web"
repo = "https://github.com/eric2003yuan-sys/scenariomark"
head = """<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; script-src 'unsafe-inline'; style-src 'unsafe-inline'; base-uri 'none'; form-action 'none'">
<meta name="theme-color" content="#103d3d">"""
nav = f"""<header class="header"><div class="wrap">
<a class="brand" href="index.html"><svg aria-hidden="true" viewBox="0 0 32 32"><rect fill="#124a42" width="32" height="32" rx="8"/><path d="M8 23V16M16 23V9M24 23V14" stroke="#c6f292" stroke-width="3.4" stroke-linecap="round"/><circle cx="24" cy="7" r="2.6" fill="#ffac7f"/></svg>ScenarioMark<span class="ver">v0.5</span></a>
<nav class="nav" aria-label="Main"><a href="diagnosis.html">Diagnose</a><a href="review.html">Review</a><a href="calibration.html">Calibration</a><a href="compare.html">Compare</a><a href="markets.html">Manifold</a><a href="football.html">Football</a><a href="{repo}">GitHub ↗</a></nav></div></header>"""
foot = f"""<footer class="wrap foot"><span>ScenarioMark 0.5.0 · MIT software · Built by eric</span><div class="actions"><a href="{repo}/blob/main/docs/diagnose.md">Docs</a><a href="{repo}/releases/tag/v0.5.0">Release</a><a href="{repo}/issues/new?template=feedback.md">Give feedback</a><a href="https://pypi.org/project/scenariomark/">PyPI</a></div></footer>"""


def build():
    for page, dest in [("home", "index"), ("calibration", "calibration")]:
        text = (web / f"{page}.html.in").read_text(encoding="utf-8")
        text = (
            text.replace("<!--HEAD-->", head)
            .replace("<!--NAV-->", nav)
            .replace("<!--FOOT-->", foot)
        )
        text = text.replace("/* THEME */", (web / "site.css").read_text(encoding="utf-8"))
        if page == "calibration":
            text = text.replace(
                '<a href="calibration.html">Calibration',
                '<a href="calibration.html" aria-current="page">Calibration',
            )
            fixtures = {
                k: (here / f"{f}.csv").read_text(encoding="utf-8")
                for k, f in [("monthly", "calibration"), ("events", "events")]
            }
            assert (
                len(fixtures["monthly"].splitlines()) == 13
                and len(fixtures["events"].splitlines()) == 7
            )
            code = "\n".join(
                (web / f"{f}.js").read_text(encoding="utf-8")
                for f in ["delimited", "bands", "calibration"]
            )
            text = text.replace("/* CODE */", code).replace(
                "<!--SAMPLES-->", json.dumps(fixtures, ensure_ascii=True).replace("<", r"\u003c")
            )
        (here / f"{dest}.html").write_text(text, encoding="utf-8", newline="\n")


if __name__ == "__main__":
    build()
