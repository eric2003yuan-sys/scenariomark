"""ScenarioMark — local evaluation for ordered three-scenario forecasts."""

from .analysis import audit
from .demo import demo_records
from .records import read_jsonl
from .report import render_html
from .scoring import Scenario, Score, score

__all__ = ["Scenario", "Score", "audit", "demo_records", "read_jsonl", "render_html", "score"]
