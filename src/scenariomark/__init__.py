"""ScenarioMark — local evaluation for ordered three-scenario forecasts."""

from .analysis import audit
from .bounds import loss_bounds, range_effect
from .comparison import compare_csv
from .demo import demo_records
from .diagnosis_demo import diagnosis_example
from .diagnosis_report import render_diagnosis
from .diagnostics import diagnose
from .records import read_jsonl
from .report import render_html
from .review import review
from .review_report import render_review
from .scoring import Scenario, Score, score
from .stability import calibration_stability

__all__ = [
    "Scenario",
    "Score",
    "audit",
    "calibration_stability",
    "compare_csv",
    "demo_records",
    "diagnose",
    "diagnosis_example",
    "render_diagnosis",
    "loss_bounds",
    "range_effect",
    "read_jsonl",
    "render_html",
    "review",
    "render_review",
    "score",
]
