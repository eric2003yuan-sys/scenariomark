# Changelog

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
