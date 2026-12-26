"""Score an existing three-target forecast in percentage points. Synthetic inputs only."""

from scenariomark import Scenario, score

# Here "favorable" means a reduction in operating cost.
data = [
    {"label": "favorable", "probability": 0.5, "target_pct": -4},
    {"label": "base", "probability": 0.3, "target_pct": 0},
    {"label": "adverse", "probability": 0.2, "target_pct": 8},
]
scenarios = [Scenario(x["label"], x["probability"], x["target_pct"]) for x in data]
result = score(scenarios, actual=-5)
print(result)
