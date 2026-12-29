# Changelog

## 0.5.0 · 2026-12-29

- Add `scenariomark diagnose`, a Python API and an offline report for a single forecast history.
- Check when a correction starts to hurt. Keep recorded earlier values, bounded ranges and hypothetical changes separate. Preserve missing periods, independent counts, timing and cluster weights.
- Hold predictions fixed while comparing archived labels, primary outcomes and alternative range boundaries.
- Split changes in mean loss into composition, within-group and entry or exit effects. Inspect individual examples and test the stability of equal-probability calibration fits.
- Include a fictional delivery example, a reusable plan and machine-readable paired evidence. No network service or new runtime dependency is required.
- Add browser-only import checks for Manifold resolutions with a dated forecast log and football match forecasts with outcomes. Both tools work locally and are included in the offline kit.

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
