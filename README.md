# ScenarioMark

[**Try the interactive demo**](https://eric2003yuan-sys.github.io/scenariomark/) · [Download the release](https://github.com/eric2003yuan-sys/scenariomark/releases/latest) · [Share a use case](https://github.com/eric2003yuan-sys/scenariomark/issues/new/choose)

**Which scenario actually happened, and how much probability did you give it?**

ScenarioMark scores three-scenario forecasts against numeric observations. Use the Python library for one forecast or turn a JSON Lines file into an interactive, offline report. Python 3.10+ · No runtime dependencies · [中文说明](README.zh-CN.md) · [MIT](LICENSE)

A delivery model puts 60% on arriving at least two hours early, 30% on the middle interval and 10% on arriving at least six hours late. The package arrives **three hours early**. A symmetric six-hour cutoff would pick the middle. ScenarioMark uses each boundary as written and picks the early scenario.

![A synthetic delivery audit showing scores, a replay slider, a reliability curve and recent error](docs/report.png)

## Try the offline report

In a Python 3.10+ virtual environment, install the wheel directly from GitHub. No checkout is needed for the demo.

```sh
python -m pip install https://github.com/eric2003yuan-sys/scenariomark/releases/download/v0.1.0/scenariomark-0.1.0-py3-none-any.whl
scenariomark demo --html demo.html --save-input demo.jsonl
```

Open `demo.html` in a browser. Move the slider on `ETA-240` from three hours early to six hours late. The outcome changes from A to C. The normalized ranked probability score (RPS) rises from **0.085 to 0.585** because the forecast placed only 10% on C and 60% on the opposite end. The aggregate scores stay fixed.

The demo contains 240 synthetic resolutions and four pending records. The generator deliberately makes recent forecasts less informative. These numbers illustrate the software.

## Score one forecast

```python
from scenariomark import Scenario, score

scenarios = [
    Scenario("C", probability=0.10, target=6),
    Scenario("A", probability=0.60, target=-2),
    Scenario("B", probability=0.30, target=0),
]
result = score(scenarios, actual=-3)
print(result.winner, round(result.brier, 4), round(result.rps, 4))
# A 0.0867 0.085
```

The lowest and highest targets must be **inclusive event boundaries**. The middle scenario covers everything strictly between them. Its target sets the order. Only use this rule for scenarios defined that way. Three point estimates, quantiles or unrelated events require different scoring rules.

## Replay a series

The first command below uses [sample.jsonl](examples/sample.jsonl) from the repository. From a source checkout you can also install with `python -m pip install .`. The second command uses the demo file generated above.

```sh
scenariomark audit examples/sample.jsonl --json scores.json --html scores.html
scenariomark audit demo.jsonl --as-of 2026-05-15T12:00:00Z --html may.html
```

`--as-of` hides later forecasts and masks outcomes that were unknown at the cutoff. `--bins` sets the number of equal-width calibration bins (default 10). `--window` sets the size of the recent group (default 30). `--lang zh` starts the report in Chinese. Choose fresh output paths for each run.

```python
from pathlib import Path
from scenariomark import audit, read_jsonl, render_html

with Path("examples/sample.jsonl").open(encoding="utf-8") as source:
    report = audit(read_jsonl(source), as_of="2026-01-02T10:00:00Z")
assert report["summary"]["resolved"] == 1
assert report["summary"]["pending"] == 1
html = render_html(report)
```

The result includes per-record decisions, mean class-wise Brier loss, normalized RPS, equal-probability references, pooled and role-specific calibration, a Brier decomposition and a comparison of recent errors with earlier history. All forecasts get equal weight. Smaller scores indicate smaller errors.

## Bring your own data

Supply one JSON object per line. Use one unit, one outcome definition and a comparable forecast horizon per file. A pending forecast omits both `actual` and `resolved_at`.

```json
{"id":"ETA-01","issued_at":"2026-01-01T08:00:00Z","resolved_at":"2026-01-01T20:00:00Z","actual":-3,"scenarios":[{"label":"A","probability":0.6,"target":-2},{"label":"B","probability":0.3,"target":0},{"label":"C","probability":0.1,"target":6}]}
```

Invalid rows stop the run. The report embeds every included record and runs locally without a server or API key. Check both HTML and JSON before sharing them.

- [Format, formulas, references and limitations](docs/method.md)
- [Small JSONL fixture](examples/sample.jsonl) and [percentage target example](examples/percent_targets.py)
- [Contributing and local checks](CONTRIBUTING.md)
