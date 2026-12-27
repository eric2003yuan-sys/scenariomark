# ScenarioMark

[**Paste a spreadsheet**](https://eric2003yuan-sys.github.io/scenariomark/compare.html#paste) · [Compare CSV files](https://eric2003yuan-sys.github.io/scenariomark/compare.html) · [Real-data case study](https://eric2003yuan-sys.github.io/scenariomark/case.html) · [Single forecast demo](https://eric2003yuan-sys.github.io/scenariomark/)

**Did the forecast improve, or did the sample change?** Compare two sets of low, middle and high probabilities on exactly the same resolved events. Inspect every dropped row, changed date and disputed outcome. Files stay local.

Python 3.10+ · No runtime dependencies · [MIT software](https://github.com/eric2003yuan-sys/scenariomark/blob/main/LICENSE) · [PyPI](https://pypi.org/project/scenariomark/) · [Releases](https://github.com/eric2003yuan-sys/scenariomark/releases) · [Send feedback](https://github.com/eric2003yuan-sys/scenariomark/issues/new/choose)

## Try it in one minute

| Starting point | First step |
|---|---|
| Excel or Google Sheets | [Paste a table](https://eric2003yuan-sys.github.io/scenariomark/compare.html#paste) with the [nine-column template](https://eric2003yuan-sys.github.io/scenariomark/template.csv). Choose **Load a small example**, then **Compare rows** to see why two of four orders qualify. |
| Python | [Run a four-order example in Colab](https://colab.research.google.com/github/eric2003yuan-sys/scenariomark/blob/main/examples/first-comparison.ipynb) or [read the executed notebook](https://github.com/eric2003yuan-sys/scenariomark/blob/main/examples/first-comparison.ipynb). Use synthetic data on hosted runtimes. |
| No installation or cloud | [Download the offline CSV trial](https://github.com/eric2003yuan-sys/scenariomark/releases/download/v0.3.0/ScenarioMark-trial-0.3.0.zip). The single-table paste option is in the live web app. |

[When a forecasted event moves, should the old prediction count?](https://github.com/eric2003yuan-sys/scenariomark/discussions/1) Share your matching rule or a step you had to do manually. Please use fictional examples only.

Open the [comparison](https://eric2003yuan-sys.github.io/scenariomark/compare.html) and click **ID + date**. The two public snapshots cover 380 matches, but exact dates match for only **245**. Switch back to **Event ID**, then click **Strict**. Just **227** pairs remain because some four-decimal probabilities sum to 0.9999 or 1.0001. Inspect any row to see both original forecasts. [Data and attribution](https://github.com/eric2003yuan-sys/scenariomark/blob/main/examples/league/README.md)

![ScenarioMark comparing two snapshots of Premier League forecasts](https://raw.githubusercontent.com/eric2003yuan-sys/scenariomark/main/docs/compare.png)

With your own data, choose **Compare my CSVs**. Download the three templates, replace the example rows, enter the two inclusive cutoffs and run. If two sources disagree on the outcome, supply a fourth file to surface conflicts. Browser exports contain your input values. Keep them private.

## Compare from Python or CI

Install from [PyPI](https://pypi.org/project/scenariomark/) in a Python 3.10+ virtual environment. For a local source checkout, use `python -m pip install .`.

```sh
python -m pip install scenariomark
```

With the [sample CSVs](https://github.com/eric2003yuan-sys/scenariomark/tree/main/examples/league/) from this repository, run

```sh
scenariomark compare examples/league/A.csv examples/league/B.csv examples/league/outcomes.csv --low -1 --high 1 --allow-rounding --json pairs.json
```

```python
from pathlib import Path
from scenariomark import compare_csv

folder = Path("examples/league")
result = compare_csv(folder / "A.csv", folder / "B.csv", folder / "outcomes.csv",
                     low=-1, high=1, allow_rounding=True)
print(result["summary"]["paired"])  # 380
```

Use `--as-of` with timestamped revisions, `--check-outcomes` with an independent result source or `--require-complete` to fail a CI check when a pair is excluded. [CSV format, policies and exit codes](https://github.com/eric2003yuan-sys/scenariomark/blob/main/docs/compare.md)

[**Why coverage matters**](https://github.com/eric2003yuan-sys/scenariomark/blob/main/examples/coverage/README.md) · We reproduced two archives’ published Brier scores. The ordering reversed when we aligned the time window and stayed reversed on 215 shared matches with matching results. The example includes code, original sources and sensitivity checks. Different lead times prevent a claim about long-run superiority.

## Try the offline report

After installing the wheel, run

```sh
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

The first command below uses [sample.jsonl](https://github.com/eric2003yuan-sys/scenariomark/blob/main/examples/sample.jsonl) from the repository. From a source checkout you can also install with `python -m pip install .`. The second command uses the demo file generated above.

```sh
scenariomark audit examples/sample.jsonl --json scores.json --html scores.html
scenariomark audit demo.jsonl --as-of 2026-05-15T12:00:00Z --html may.html
```

`--as-of` hides later forecasts and masks outcomes that were unknown at the cutoff. `--bins` sets the number of equal-width calibration bins (default 10). `--window` sets the size of the recent group (default 30). Choose fresh output paths for each run.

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

- [Format, formulas, references and limitations](https://github.com/eric2003yuan-sys/scenariomark/blob/main/docs/method.md)
- [Small JSONL fixture](https://github.com/eric2003yuan-sys/scenariomark/blob/main/examples/sample.jsonl) and [percentage target example](https://github.com/eric2003yuan-sys/scenariomark/blob/main/examples/percent_targets.py)
- [Contributing and local checks](https://github.com/eric2003yuan-sys/scenariomark/blob/main/CONTRIBUTING.md)
