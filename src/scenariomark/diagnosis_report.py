"""Self-contained offline monitoring report."""

from __future__ import annotations

import json
from importlib.resources import files
from typing import Any


def render_diagnosis(result: dict[str, Any]) -> str:
    if result.get("schema") != "scenariomark.diagnose.v1":
        raise ValueError("expected diagnosis result")
    raw = (
        json.dumps(result, ensure_ascii=True, allow_nan=False, separators=(",", ":"))
        .replace("<", r"\u003c")
        .replace(">", r"\u003e")
        .replace("&", r"\u0026")
    )
    return (
        files("scenariomark")
        .joinpath("diagnosis.html")
        .read_text(encoding="utf-8")
        .replace(
            "/* RENDER */",
            files("scenariomark").joinpath("diagnosis.js").read_text(encoding="utf-8"),
        )
        .replace("<!--DATA-->", raw)
    )
