"""Render a standalone review with no external scripts, storage or network calls."""

from __future__ import annotations

import hashlib
import json
from importlib.resources import files
from typing import Any


def render_review(result: dict[str, Any]) -> str:
    if result.get("schema") != "scenariomark.review.v1":
        raise ValueError("expected a review result")
    raw = json.dumps(result, ensure_ascii=True, allow_nan=False, separators=(",", ":")).replace(
        "<", r"\u003c"
    )
    template = files("scenariomark")
    return (
        template.joinpath("review.html")
        .read_text(encoding="utf-8")
        .replace(
            "/*ANNOTATIONS*/", template.joinpath("review_notes.js").read_text(encoding="utf-8")
        )
        .replace("REPORT_DIGEST", hashlib.sha256(raw.encode()).hexdigest())
        .replace("<!--DATA-->", raw)
    )
