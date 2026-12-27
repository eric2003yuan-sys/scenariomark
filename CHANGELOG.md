# Changelog

## 0.4.0 · 2026-12-27

- Add `review` and `render_review` to the Python API and `scenariomark review` to the CLI.
- Run a built-in ten-row review with `scenariomark review --example` and save a working input template.
- Add a browser tool for checking a probability band over time from event rows, monthly tables or JSON scorecards. Report bounds when a mean is missing.
- Support input-only screening and an optional failure exit code for invalid batches.
- Separate input concerns from outcome surprises. Trace inconsistent units, target and probability ranges, changed event boundaries and stored-score differences.
- Compare original, reference and trial scores on paired outcomes. Report equal-event scores alongside raw averages.
- Inspect synthetic examples and export per-reason decisions in an offline report. Existing audit, comparison and scoring APIs retain their behavior.

## 0.3.0 · 2026-12-26

- The comparison, case study, reports and documentation now use English throughout.
- Reports still display Unicode labels supplied in data. Existing calls that explicitly select English continue to work. Remove other language arguments when upgrading.
- Forecast scoring, input formats and the JSON audit schema are unchanged.

## 0.2.0 · 2026-12-26

- Compare two sets of three-way forecasts on a shared, inspectable sample with `compare_csv` and `scenariomark compare`.
- Keep dates, source line numbers, rejected events, original values and explicit rounding decisions. Optionally check a second outcome source.
- Select timestamped revisions at a cutoff in the Python API or CLI. Add an opt-in coverage check for CI.
- Compare two CSV snapshots locally in the browser. Reproduce a public coverage study from pinned inputs.
- Retain the existing single-forecast API, JSON Lines format and scoring conventions.

## 0.1.0 · 2026-12-26

Initial release with ordered scenario resolution, calibration diagnostics, as-of replay, the CLI and an offline HTML report.
