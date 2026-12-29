# Contributing

A useful bug report includes the Python version, a small synthetic input, the result you expected and the output you received. Please remove personal information, real forecasts, credentials and proprietary data from reports and screenshots.

For a change to the outcome rule or score convention, include a hand-calculated example, a regression test and any corresponding updates to the method and both quick starts.

## Local checks

From a fresh Python 3.10+ environment in the project root, run

```sh
python -m pip install -e .
python -m unittest discover -s tests -v
python -m scenariomark demo --html check.html
```

Open the HTML locally. Change the observation and reset it, inspect the role selector, check the pending list and export JSON. The exported scores should still describe the original outcomes. Also test an early cutoff with no known outcomes.

For packaging and optional development checks, use a temporary environment.

```sh
python -m pip install build twine ruff mypy
ruff check src tests examples
ruff format --check src tests examples
mypy src
python -m build
python -m twine check --strict dist/*
```

Keep the runtime dependency-free. Put private data and generated reports outside the repository. Review the files in each distribution before sharing. Contributions are licensed under the project's [MIT license](LICENSE).

The public demo is a static HTML file. If you change the report, run `python docs/build_demo.py` with the local package installed in editable mode. Check the report on mobile and desktop. Only use the built-in synthetic generator for this page.

For comparison changes, run `python docs/build_compare.py` to regenerate the two static pages. Their inputs are named explicitly under `examples/`. Use the supplied public samples for these builds. Never substitute a private export.

The optional `python web/test_browser.py` smoke test needs Playwright with Chromium. It compares browser results to the installed package for all 380 events under four policies. The HTML is self-contained and no data should leave the test page. See the [comparison rules](docs/compare.md) for timestamp handling and the browser subset.

For review changes, run `scenariomark review examples/review.jsonl --html local-review.html` with a fresh output path. Run `python docs/build_review.py` to rebuild the ten-row synthetic example. Verify the decision export and import, revision deltas and empty cutoff with `python web/test_review.py` using Playwright and Chromium. Keep reports generated from other inputs out of the public site.

Rebuild the landing page and calibration tool with `python docs/build_site.py`. Keep both CSV templates synthetic. Run `python web/test_site.py` for local file handling, incomplete summaries, duplicate events, responsive layouts and direct example links.

For 0.5 diagnostics, run `python docs/build_diagnosis.py` to rebuild the bundled example and `python web/test_diagnosis.py` to exercise the standalone report. Use only the built-in fictional deliveries for a public page.

Regenerate the Manifold and football pages with `python docs/build_trials.py`. The market fixtures are fictional and the football inputs are pinned, attributed public files. Run `node web/test_trials.js` for arithmetic and validation, then `python web/test_trials.py` for local browser imports and Python score parity. Do not publish API responses, personal forecast logs or exported reports.
