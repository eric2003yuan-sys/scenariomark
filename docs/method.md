# Input contract and scoring conventions

## Records

Each line is a UTF-8 JSON object. Blank lines are ignored. The CLI accepts an optional initial UTF-8 BOM. Keys are case sensitive. The parser rejects unknown fields and duplicate JSON keys.

| Field | Meaning |
| --- | --- |
| `id` | Unique identifier within the input. IDs and labels must be trimmed printable strings of 1–120 characters. |
| `issued_at` | Timestamp when the forecast was fixed. |
| `scenarios` | Array of exactly three objects. Each has a distinct `label`, a `probability` and a distinct `target`. |
| `actual` | Observation in the same units and sign convention as targets. |
| `resolved_at` | First timestamp when the observation was available. Must follow issuance. |

For pending forecasts keep `actual` and `resolved_at` both absent or null. Use timestamps like `2026-01-10T08:00:00.123Z` or `2026-01-10T16:00:00+08:00`, including seconds and at most six fractional digits. The report normalizes times to UTC. With `as_of`, issuance and resolution at the cutoff are inclusive. All rows undergo schema validation before time filtering. A replay cannot detect a backdated record or restore earlier versions of edited probabilities. Keep immutable, timestamped forecasts and use observed outcomes available at the evaluation date.

Numbers use finite double precision. Supply probabilities in [0, 1], summing to 1 within an absolute tolerance of 1e-12. Inputs outside that tolerance fail validation. For ratios expressed as percentages, keep target and actual on the same scale, e.g. both as 5 for five percent.

## Decisions

Sort by numeric target. Denote the ordered scenarios by L, M and H. The observation belongs to L at or below the low target, H at or above the high target and M otherwise. The middle target only establishes order. A label can change position across forecasts. The original winning label is retained alongside its numerical role. Missing or tied targets are rejected.

Define the thresholds, horizon, units and inclusion rules **before** observing the outcome. This contract is unsuitable for three isolated point estimates, quantile forecasts, overlapping scenarios or intraperiod path events. Scores measure assigned category probabilities. They do not evaluate the numeric error inside a category. Changing cutoffs changes the task and may change the scores.

## Losses

Let `p` be the three probabilities in ascending target order and `y` a one-hot indicator of the realized category. Both scores are losses with optimum zero.

- **Brier** = `sum((p[i] - y[i])²) / 3`. Range 0 to 2/3. Multiply by three to compare with the unscaled [multiclass sum](https://scikit-learn.org/stable/modules/generated/sklearn.metrics.brier_score_loss.html). The equal-probability forecast scores 2/9 for any outcome.
- **Normalized RPS** = `((p[L] - y[L])² + (p[H] - y[H])²) / 2`. This is the [mean squared cumulative error across two cutpoints](https://www.ecmwf.int/sites/default/files/elibrary/2007/15489-verification-probability-forecasts.pdf). The second cumulative error equals the negative high-category error. Range 0 to 1. The equal-probability reference scores 1/9 for M and 5/18 for L or H. Its report value averages those losses over the same observed outcomes.

A series contributes one loss per resolved forecast. An empty snapshot has null scores. No rounding is applied before aggregation.

## Diagnostics

**Reliability.** Each resolved forecast supplies three probability–indicator pairs. Split [0,1] into `bins` equal-width intervals, left-closed and right-open except the final interval includes 1. Empty bins are omitted. `gap` is observed frequency minus average forecast probability. Expected calibration error (ECE) averages absolute gaps weighted by bin counts. Reported values depend on binning. Check `by_role` as pooled reliability may hide opposite biases. The 3N pairs from N forecasts are dependent.

**Brier decomposition.** In the pooled binary pairs, group equal probabilities before fitting nondecreasing empirical frequencies by the pool-adjacent-violators algorithm. With raw loss B, fitted loss Q and constant event-rate loss U, [CORP](https://pmc.ncbi.nlm.nih.gov/articles/PMC7923594/) gives miscalibration B − Q, discrimination U − Q and uncertainty U. The identity B = (B − Q) − (U − Q) + U holds up to floating-point error. With all three roles pooled, U = 2/9. This fit is a retrospective diagnostic. Using the fitted frequencies on the same records to claim predictive improvement would leak outcomes.

**Drift.** Sort by resolution time, breaking ties by ID. The curve uses overlapping trailing windows. The summary compares the latest W forecasts with the disjoint earlier history. It returns a difference only if each group contains at least W forecasts. A positive delta means recent Brier loss increased. Inspect changes in forecast horizon, mix of events and overlapping observations before interpreting it.

**Limits.** Scores describe the supplied observations. The report marks fewer than 200 resolutions as `INSUFFICIENT DATA` as a display precaution. There is no automatic statistical significance threshold. The tool performs no significance test, optimization, forecast generation or live monitoring. Record the trials you run and evaluate model changes on fresh data.

## Output

`audit` returns JSON-compatible data with `schema_version` 1. `summary` contains means and counts. `calibration`, `by_role`, `decomposition` and `drift` contain the diagnostics above. `rows` retains each resolved forecast, actual value, winner, role and scores. `pending` includes only the identifier, forecast time and ordered scenarios. The report builder embeds these rows plus precomputed scores for the three possible outcomes. Simulating a different outcome leaves the exported JSON unchanged. All records are held in memory.
