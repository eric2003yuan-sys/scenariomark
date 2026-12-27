# Comparing two forecast snapshots

[Compare in your browser](https://eric2003yuan-sys.github.io/scenariomark/compare.html) · [Try the sample files](../examples/league/) · [Case study](../examples/coverage/)

Use this when two forecasters predict the same numeric quantity, over the same horizon, with the same two inclusive cutoffs. A forecast assigns probabilities to low, middle, and high outcomes in that order. An event at exactly the lower cutoff is low. An event exactly at the upper cutoff is high. Define both cutoffs before seeing outcomes. Do not reinterpret ordinary point forecasts or quantiles as boundaries.

## One spreadsheet in the web app

[Open the paste panel](https://eric2003yuan-sys.github.io/scenariomark/compare.html#paste) and copy the header plus rows from the [template](https://eric2003yuan-sys.github.io/scenariomark/template.csv). Paste them as tab-separated cells or comma-separated text. The live page accepts explicit percentages like `60%` as well as `0.6`. Enter outcomes and thresholds in the same numeric units. Keep event dates in YYYY-MM-DD format.

Each row represents one unique ID on one event date. Leave a missing forecast's three cells empty and leave a pending outcome blank. Partial triplets are invalid. A pasted table shares one date across the two versions. Use separate files for rescheduled events or conflicting observations. The published 0.3.0 offline trial uses the separate-file flow.

The tool processes the text in the current browser tab. **Clear input** clears the text box. **Reset example** also removes the imported comparison from the page. Exported JSON is a separate file and includes the input values.

## First run

From a source checkout with the project installed, run

```sh
scenariomark compare examples/league/A.csv examples/league/B.csv examples/league/outcomes.csv --low -1 --high 1 --allow-rounding --json pairs.json
```

Or call the Python API from the same directory.

```python
from pathlib import Path
from scenariomark import compare_csv

root = Path("examples/league")
result = compare_csv(root / "A.csv", root / "B.csv", root / "outcomes.csv",
                     low=-1, high=1, allow_rounding=True)
assert result["summary"]["paired"] == 380
assert result["summary"]["flags"]["date_mismatch"] == 135
```

### Forecast A and B

One UTF-8 CSV per forecast, with exactly these columns in order. Each row is an event. Use fractions in [0,1]. The default requires the sum to equal 1 within 1e−12. The forecast date column is the date of the **event** as understood by that snapshot.

```csv
event_id,event_date,p_low,p_mid,p_high
order-07,2026-01-10,0.2,0.5,0.3
```

### Actuals

Use the same event IDs. The observation must use the same units as the cutoffs. Here the outcome is two hours early. Leave an event out of this file while its outcome is unknown.

```csv
event_id,event_date,actual
order-07,2026-01-10,-2
```

Use `--check-outcomes alternate.csv` to check another outcome source. Both actuals must agree numerically. Keep conflicting rows for review and resolve disagreements upstream. The check compares the **numeric target** alone. Equal goal differences do not guarantee identical scorelines.

### Policies

| Setting | Effect |
|---|---|
| Default | Exact, case-sensitive event ID after CSV decoding. Differing dates are flagged. Confirm that the ID still names the same event before accepting a rescheduled pair. |
| `--match-date` | Require equal YYYY-MM-DD event dates in all sources. |
| `--allow-rounding` | Only if each value is on the four-decimal grid and the sum misses 1 by at most 0.00015 (plus 1e−12 for floating-point error), divide each by that sum. Original strings remain in the audit. This is a user-approved assumption about rounding. |
| `--as-of TIME` | Select the latest visible revision at or before TIME. All files must contain timestamps. |
| `--require-complete` | Exit 1 if any event is excluded or no pair is usable. Reports are written first. Input and file errors exit 2. By default a successful comparison exits 0 even with excluded rows. |

### Time-aware revisions in Python and the CLI

Append `issued_at` to each forecast header and `resolved_at` to each outcomes header. Timestamps need seconds and a UTC marker or offset, e.g. `2026-01-09T14:00:00Z`. With no cutoff, the latest available row in each timestamped file is selected. A repeated ID without timestamps, or an equal-latest timestamp tie, excludes that event. A newer invalid row never falls back to a previous valid version. A selected forecast issued at or after the first known numeric outcome in either source (even before a correction) is excluded when those times are supplied.

To replay a historical decision, provide only forecasts available by the decision time (or prepare frozen snapshots), then join the appropriate outcomes for evaluation. A single `--as-of` hides **both** forecasts and outcomes after the cutoff. It does not reconstruct lost versions, detect backdating or enforce matched lead times. Supplied timestamps and the time at which a source actually published evidence can differ.

### Reading the result

The summary uses the union of visible IDs as its denominator. Per-source coverage is the number paired divided by that source's distinct visible IDs. Both versions' means use only included pairs, equally weighted. Brier is the mean across three categories. RPS is normalized by two. A negative B − A means B had less error on those pairs. [Formulas and limitations](method.md)

The JSON includes rules, selected line numbers, original values, any adjusted probabilities, and all visible candidate rows. Exclusion counts can overlap. Missing outcomes appear as exclusions and never count as losses. Headers, malformed CSV, invalid IDs or timestamps prevent safe grouping and stop the command. Valid IDs with bad dates, probabilities or actuals remain visible as event-level problems. An empty or small sample cannot support a claim of predictive superiority.

### Browser scope and privacy

The comparison page uses ordinary one-row-per-event CSV snapshots, up to 5 MB per file. Use the CLI for timestamps, embedded newlines or revision selection. The browser exports a separate JSON inspection format. It works locally after download without uploading CSV data. Exports include the original rows, so review them before sharing. Use generated or anonymized examples in public issues.
