# Check one probability band over time

[Open the calibration tool](https://eric2003yuan-sys.github.io/scenariomark/calibration.html#paste) in a browser. Use **Choose files** or paste a spreadsheet with the header. No installation or account is required. The calculation runs locally. The [offline kit](https://github.com/eric2003yuan-sys/scenariomark/releases/download/v0.5.0/ScenarioMark-trial-0.5.0.zip) contains the same calculator and templates.

For home-win forecasts in the monthly format, [test a fixed probability change](https://eric2003yuan-sys.github.io/scenariomark/forward.html) or [read the worked example](https://github.com/eric2003yuan-sys/scenariomark/tree/main/examples/home-win).

[Check the monthly match count](https://eric2003yuan-sys.github.io/scenariomark/forward.html#counts) against a separate register. An omitted probability band can reverse which correction looks better. The check runs in the home-win replay.

## Quick example

In the synthetic late-arrival example, choose the 50–60% band. Four months contain 800 forecasts. Their mean probability is 55.00% and arrivals were late 58.25% of the time. The observed rate minus the mean prediction is **+3.25 percentage points**. Larger months contribute proportionally more.

Follow a band you decided to inspect before seeing the next month's results. Make sure the population, lead time, event definition and binning policy stay comparable. A persistent gap is a reason to check the data and forecast process. It cannot identify the cause on its own.

## Three input formats

**Event CSV or spreadsheet.** [Download the event template](https://eric2003yuan-sys.github.io/scenariomark/events.csv). Each event must have a unique ID within a series. Supply one probability for the named event and a resolved binary outcome, 1 for yes or 0 for no. Leave pending events out of this table.

```csv
event_id,month,market,probability,outcome
order-1,2026-01,Late arrival,55%,1
order-2,2026-01,Late arrival,0.52,0
```

The tool bins events in ten-percentage-point bands. A value on an interior boundary goes to the higher band. Exactly 100% is in the last band.

**Monthly summary CSV or spreadsheet.** [Download the monthly template](https://eric2003yuan-sys.github.io/scenariomark/calibration.csv). The series name goes in `market`. Use one row per month, market and non-overlapping band. The header is required and its order matters. Leave the mean field blank when it is unavailable.

```csv
month,market,bin_low,bin_high,n,mean_predicted,observed_rate
2026-01,Late arrival,0.5,0.6,200,0.55,0.61
2026-02,Late arrival,0.5,0.6,100,0.57,0.59
```

**Monthly JSON scorecards.** Choose one or more files, or paste an array of monthly objects. Use one consistent series per import. An optional top-level `count` must equal the sum of bucket counts. Empty buckets are skipped and counted separately. Leave their actual rate null.

```json
{
  "month": "2026-01",
  "market": "Late arrival",
  "count": 200,
  "calibration_buckets": [
    {"bucket_lo": 0.5, "bucket_hi": 0.6, "count": 200, "actual_rate": 0.61}
  ]
}
```

If the mean is missing, the predicted rate could be anywhere within the stated band. With an observed rate of 61% and a 50–60% band, the possible gap runs from +1 to +11 percentage points, before any rounding adjustment. This is a bound on a missing value. It is independent of sampling uncertainty. Add `mean_predicted` to the bucket for a point estimate.

## Interpretation and privacy

The tool pools only identical boundaries. Each month's observed and predicted rates are weighted by its count. Where a mean is missing, each limiting value is weighted separately. Months with no observations in that band are absent from the calculation. Never combine overlapping data snapshots. Aggregate rows cannot recover paired event scores, individual Brier losses or an exact average forecast without additional information.

Keep each import under 12 MB. Tab-separated tables and ordinary CSV quoting work. Use one record per line. **Export selected summary** saves the series name, selected band, monthly aggregates, counts and calculated gaps as JSON. It excludes individual IDs. **Clear data** or **Reset example** clears the active results. Do not post sensitive inputs or exports to public issue trackers.

If a check is hard to repeat, [share a description and a fictional row](https://github.com/eric2003yuan-sys/scenariomark/issues/new?template=feedback.md).
