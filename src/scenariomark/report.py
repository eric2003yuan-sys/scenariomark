"""Single-file HTML report. Results and counterfactual scores come from Python."""

from __future__ import annotations

import json
from dataclasses import asdict
from importlib.resources import files
from typing import Any

from .scoring import Scenario, score


def render_html(result: dict[str, Any], *, lang: str = "en", demo: bool = False) -> str:
    """Render an audit result. The file embeds all visible records, including pending ones."""
    if lang not in ("en", "zh"):
        raise ValueError("lang must be en or zh")
    alternatives = []
    for row in result["rows"]:
        items = [Scenario(**x) for x in row["scenarios"]]
        alternatives.append([asdict(score(items, x.target)) for x in items])
    payload = json.dumps(
        dict(result=result, alternatives=alternatives, demo=demo, lang=lang),
        ensure_ascii=True,
        allow_nan=False,
        separators=(",", ":"),
    )
    # Never interpolate user-provided labels into executable code, CSS or markup.
    payload = payload.replace("<", r"\u003c").replace(">", r"\u003e").replace("&", r"\u0026")
    root = files("scenariomark")
    template = root.joinpath("report.html").read_text(encoding="utf-8")
    return (
        template.replace("<!--STYLE-->", root.joinpath("report.css").read_text(encoding="utf-8"))
        .replace("<!--SCRIPT-->", root.joinpath("report.js").read_text(encoding="utf-8"))
        .replace("<!--DATA-->", payload)
    )
