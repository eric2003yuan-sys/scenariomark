# ScenarioMark

[**Try the diagnosis**](https://eric2003yuan-sys.github.io/scenariomark/diagnosis.html#rules) · [Manifold](https://eric2003yuan-sys.github.io/scenariomark/markets.html) · [Football CSV](https://eric2003yuan-sys.github.io/scenariomark/football.html) · [Calibration](https://eric2003yuan-sys.github.io/scenariomark/calibration.html) · [Documentation](https://github.com/eric2003yuan-sys/scenariomark/blob/main/docs/diagnose.md)

**Did the correction hold up?** Trace the error in one forecast history. Find the outcome that drove the change, check how much the scoring rule mattered and inspect the records where a correction made things worse.

Python 3.10+ · No runtime dependencies · [MIT software](https://github.com/eric2003yuan-sys/scenariomark/blob/main/LICENSE) · [PyPI](https://pypi.org/project/scenariomark/) · [Release notes](https://github.com/eric2003yuan-sys/scenariomark/releases/tag/v0.5.0) · [Report a trial](https://github.com/eric2003yuan-sys/scenariomark/issues/new?template=feedback.md)

## Try 0.5 in one minute

In a fictional delivery history, shifting 10 percentage points from late to on time helped in the first month and hurt in the next two. Each month has 70 matched forecasts. [Inspect the revision](https://eric2003yuan-sys.github.io/scenariomark/diagnosis.html#rules), [change the settlement definition](https://eric2003yuan-sys.github.io/scenariomark/diagnosis.html#regrading) or run the same report locally.

```sh
python -m pip install -U scenariomark
scenariomark diagnose --example --html diagnosis.html --save-input parcels.jsonl --save-plan plan.json
scenariomark diagnose parcels.jsonl --plan plan.json --html replay.html --json evidence.json
```

Open `diagnosis.html`. Select **Transfer to on time**, group by **scan**, then inspect the records with negative savings. Positive savings mean lower error. Reported earlier estimates, interval bounds and simulations stay separate. [Input format, examples and limits](https://github.com/eric2003yuan-sys/scenariomark/blob/main/docs/diagnose.md).

## Start with your own file

| What you have | What you can check |
|---|---|
| [A dated YES forecast log and Manifold JSON](https://eric2003yuan-sys.github.io/scenariomark/markets.html#paste) | Join local market resolutions, exclude late updates and compare your first and last eligible estimates. [One real resolution with a fictional log](https://eric2003yuan-sys.github.io/scenariomark/markets.html#how). |
| [A football match CSV](https://eric2003yuan-sys.github.io/scenariomark/football.html#paste) | Score 1/X/2 probabilities by match month or competition. [Reproduce a 380-match example](https://github.com/eric2003yuan-sys/scenariomark/blob/main/docs/football.md). |
| [One three-way history](https://github.com/eric2003yuan-sys/scenariomark/blob/main/docs/diagnose.md) | Run `diagnose` to inspect changes by issue period, outcome and segment. Supply earlier probabilities or regraded observations when available. |

The Manifold and football importers are browser tools. [Download the offline kit](https://github.com/eric2003yuan-sys/scenariomark/releases/download/v0.5.0/ScenarioMark-trial-0.5.0.zip) to use them without a server. The bundled market examples are fictional. The browser never fetches market data automatically. An optional [standalone Python exporter](https://github.com/eric2003yuan-sys/scenariomark/blob/main/docs/markets.md#collect-several-public-resolutions) retrieves public Manifold resolution fields for the IDs you request or cleans a saved JSON file offline.

## Review inputs before settlement


```sh
python -m pip install -U scenariomark
scenariomark review --example --html review.html --save-input deliveries.jsonl
```

Open `review.html`. The [synthetic example](https://eric2003yuan-sys.github.io/scenariomark/review.html#midpoint_sum) has ten delivery forecasts. For ETA-07, the probability midpoints are 20%, 51% and 32%. Each is inside its source interval, yet together they add to 103%. Inspect a feasible alternative, mark a decision and export your notes. The original row stays excluded.

To inspect your own batch, follow the [JSON Lines example](https://github.com/eric2003yuan-sys/scenariomark/blob/main/examples/review.jsonl). Use `--inputs-only --require-valid` to hide outcome fields and fail a check when a record is excluded. Remove those flags to inspect resolved outcomes, earlier issues and paired reference scores.

```sh
scenariomark review deliveries.jsonl --html inspection.html --json review.json
```

## Use a browser without installing anything

[**Would a probability correction help?**](https://eric2003yuan-sys.github.io/scenariomark/forward.html) Replay a change on a single monthly table. [Check independent monthly totals](https://eric2003yuan-sys.github.io/scenariomark/forward.html#counts) to catch a missing band before interpreting the score. [Public data, worked example and assumptions](https://github.com/eric2003yuan-sys/scenariomark/tree/main/examples/home-win).

| Starting point | First step |
|---|---|
| One set of probabilities and outcomes | [Paste event rows](https://eric2003yuan-sys.github.io/scenariomark/calibration.html#paste) using the [five-column template](https://eric2003yuan-sys.github.io/scenariomark/events.csv). Pick a range and see where the frequency differed by month. |
| Monthly calibration summaries | [Inspect a band](https://eric2003yuan-sys.github.io/scenariomark/calibration.html) in a [summary CSV](https://eric2003yuan-sys.github.io/scenariomark/calibration.csv) or load several monthly JSON scorecards. Missing mean forecasts produce a range of possible gaps. [Formats and limits](https://github.com/eric2003yuan-sys/scenariomark/blob/main/docs/calibration.md) |
| Two three-way forecast snapshots | [Paste a table](https://eric2003yuan-sys.github.io/scenariomark/compare.html#paste) with the [nine-column template](https://eric2003yuan-sys.github.io/scenariomark/template.csv). Choose **Load a small example**, then **Compare rows** to see why two of four orders qualify. |
| Python notebook | [Run four orders in Colab](https://colab.research.google.com/github/eric2003yuan-sys/scenariomark/blob/main/examples/first-comparison.ipynb) or [read the notebook](https://github.com/eric2003yuan-sys/scenariomark/blob/main/examples/first-comparison.ipynb). Use synthetic data on hosted runtimes. |
| Offline work | [Download the offline kit](https://github.com/eric2003yuan-sys/scenariomark/releases/download/v0.5.0/ScenarioMark-trial-0.5.0.zip), extract it and open `index.html`. |

The browser tools run locally. No account, upload or analytics scripts. Your reports and exports can contain sensitive information. Keep them private. To share feedback, tell us which input format you tried and what you would use again. Please use fictional rows.

[![Forecast correction example and diagnostic tools](https://raw.githubusercontent.com/eric2003yuan-sys/scenariomark/main/docs/preview.png)](https://eric2003yuan-sys.github.io/scenariomark/)

## Compare a public example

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
result = compare_csv(
    folder / "A.csv",
    folder / "B.csv",
    folder / "outcomes.csv",
    low=-1,
    high=1,
    allow_rounding=True,
)
print(result["summary"]["paired"])  # 380
```

Use `--as-of` with timestamped revisions, `--check-outcomes` with an independent result source or `--require-complete` to fail a CI check when a pair is excluded. [CSV format, policies and exit codes](https://github.com/eric2003yuan-sys/scenariomark/blob/main/docs/compare.md)

[**Why coverage matters**](https://github.com/eric2003yuan-sys/scenariomark/blob/main/examples/coverage/README.md) · We reproduced two archives’ published Brier scores. The ordering reversed when we aligned the time window and stayed reversed on 215 shared matches with matching results. The example includes code, original sources and sensitivity checks. Different lead times prevent a claim about long-run superiority.

## Try the offline report

After installing the wheel, run

```sh
scenariomark demo --html demo.html --save-input demo.jsonl
```

Open `demo.html` in a browser or [try the interactive demo](https://eric2003yuan-sys.github.io/scenariomark/demo.html). Move the slider on `ETA-240` from three hours early to six hours late. The outcome changes from A to C. The normalized ranked probability score (RPS) rises from **0.085 to 0.585** because the forecast placed only 10% on C and 60% on the opposite end. The aggregate scores stay fixed.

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
