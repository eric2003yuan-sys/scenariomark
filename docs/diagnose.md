# Diagnose a change in forecast quality

Use a single history of ordered three-way forecasts. Keep the probabilities that were actually issued and the outcome that was eventually recorded. Earlier probabilities, earlier labels and text ranges are optional. The tool runs locally and creates a self-contained report. The report and the machine-readable output include supplied data.

[Open the interactive example](https://eric2003yuan-sys.github.io/scenariomark/diagnosis.html#rules) · [Download the example](https://eric2003yuan-sys.github.io/scenariomark/parcels.jsonl) · [Download the plan](https://eric2003yuan-sys.github.io/scenariomark/plan.json)

## Walk through the fictional example

Install with `python -m pip install -U scenariomark` or run `python -m pip install .` in a source checkout. Use a fresh folder for the outputs.

```sh
scenariomark diagnose --example --html check.html --json results.json --save-input parcels.jsonl --save-plan plan.json
scenariomark diagnose parcels.jsonl --plan plan.json --html replay.html
```

Open `check.html` offline. All 216 deliveries are fictional. The example generates its own input counts to illustrate validation. Only counts obtained independently can detect missing source rows.

1. Choose **Transfer to on time**. Compare the first and last periods. The change helped early, then increased mean loss in both later periods. The original values were recorded in the sample. Simulations start from the issued probabilities.
2. Select **scan** to see where the outcomes differ. Check the size of each group before acting. The subgroup association does not establish a cause.
3. Look at the outcome definition. Of 171 records with two earlier verdicts, 33 have different labels on one measurement. Another comparison against the primary result changes 15 labels. For the 168 matched transfers, even the sign of the mean saving changes.
4. Inspect a range disagreement. A measurement of 5 is inside the stated late range of 4 to 8. The issued cutoff for late is 6, so the standard result is still on time. Decide which event the forecast actually promised before using these labels to adjust future forecasts.
5. Open the interval checks. They show what is and is not known without an earlier point estimate. **Late timestamp** shows what happens when a prior value was recorded after issue.

## Files and timing

The base row follows the [review format](review.md). One UTF-8 JSON object per line. Use numeric probabilities from 0 to 1 with a total of 1. Targets must be distinct and all measurements must have the same unit. The lowest and highest targets are inclusive cutoffs. The middle class is the open interval between them. Named scenarios can appear in any input order.

```json
{"id":"parcel-1","group":"delivery","event_id":"order-7","cluster":"route-4-day-1","issued_at":"2025-01-01T08:00:00Z","scenarios":[{"label":"Early","target":-2,"probability":0.15},{"label":"On time","target":0,"probability":0.65},{"label":"Late","target":6,"probability":0.2}],"tags":{"lane":"North","scan":"Absent"},"change":{"name":"Transfer to on time","known_at":"2025-01-01T08:00:00Z","cutoffs":[-2,6],"before":[0.15,0.55,0.30]},"source_ranges":{"Early":[-4,-2],"On time":[-1,1],"Late":[4,8]},"actual":5,"resolved_at":"2025-01-03T08:00:00Z","regrade":{"known_at":"2025-01-04T00:00:00Z","actual":5,"original":"On time","revised":"Late"}}
```

- `id` uniquely identifies one issue. Keep `group` and `event_id` fixed across revisions of a single outcome. `cluster` defaults to the event ID. Equal-cluster summaries give each distinct (group, cluster) one vote, without asserting independence.
- `tags` maps short dimension names to nonempty strings. The dimension `group` and the value `(missing)` are reserved. Use information known at issue for a forward test. The software cannot verify the provenance of your inputs.
- `change` describes the change made before this forecast was issued. `known_at` must be no later than issue and `cutoffs` must equal the two issued outer targets. `before` follows increasing target order. Alternatively provide `before_ranges` such as `[[0.10,0.20],[0.50,0.60],[0.25,0.35]]`. Use `[0,1]` for unknown components. Impossible distributions or late inputs are excluded from the paired comparison. A range-only row does not count as a recorded point pair.
- `source_ranges` supplies a range for each label. Ranges must not touch or overlap and must contain their own published targets. These checks affect eligibility. The **range edges** stress test keeps the probabilities, cases and observations fixed and uses the inner endpoints of the two outer ranges as cutoffs. It also shows a smaller outcome-selected sample. Do not estimate prevalence from the smaller sample.
- `regrade` supplies two earlier labels for one archived measurement in the same unit. Both labels must exist in this forecast. `known_at` is the first time both labels were available, after issue. The triad includes only scored rows with both labels visible. Original to revised holds the archived measurement fixed. Revised to primary can also reflect a different endpoint, timing, instrument or data source. These comparisons rescore the same probability vectors using the supplied labels. They cannot verify that a label is true.
- `--as-of` requires an explicit UTC offset. A later issue is invisible and a later resolution is pending. Use the real time the result became available, including any publication or import delay. Do not backdate historical imports. The cutoff masks outcomes, not user-provided text or metadata.

## Plan

```json
{
  "periods": [
    {"name":"Early","start":"2025-01-01T00:00:00Z"},
    {"name":"Late","start":"2025-02-01T00:00:00Z"}
  ],
  "expected_counts": {"Early": 1, "Late": 0},
  "rules": [
    {"name":"Raise a tail","kind":"shift","low":0.1,"high":0.2,"role":"low","amount":0.05},
    {"name":"Move to middle","kind":"transfer","from":"high","to":"middle","amount":0.1},
    {"name":"Blend","kind":"smooth","amount":0.1,"available_at":"2025-01-15T00:00:00Z"}
  ]
}
```

All three keys are optional. Period starts increase in time and are inclusive. They partition visible issues, including incomplete periods. Without a plan, calendar months in UTC are used, retaining empty months between the first and last issue or cutoff. Use explicit starts when an empty leading or trailing period matters. `expected_counts` must match all visible input rows per period including pending and excluded records. Supply counts for the requested cutoff. Balanced omissions and substitutions can evade count checks.

Set parameters before reviewing results. A rule can include `available_at`, the first instant it was available to use. No rule is fitted to the evaluation data. Keep logged and simulated names distinct.

| Rule | Interpretation |
|---|---|
| `shift` | Add a signed amount to exactly one matching class, redistributing the rest in the original ratio. Use a lower-inclusive and upper-exclusive range, including 1 if the upper bound is 1. Equal limits specify an exact point within 1e-12. The optional role is `low`, `middle` or `high`. |
| `transfer` | Move up to the given amount from one role to another. |
| `smooth` | Mix the given fraction of a uniform distribution into the forecast. |

Ambiguous, unchanged, out-of-domain and unavailable proposals are counted separately. Rules are tested separately, never compounded. Simulated savings concern the effect of applying a change to the issued probabilities. A model may already have adjusted these values.

## Reading the results

- Brier is the mean of three squared probability errors. Ranked probability score (RPS) is the mean of two cumulative squared errors. Lower is better. **Savings** equal earlier loss minus later loss, so positive is better. **Change in loss** for a group is later loss minus earlier loss, so positive is worse.
- For each outcome, contribution is its mean squared probability error divided by three. The three contributions add to the period Brier under both row and equal-cluster weighting. A gap means observed frequency minus mean forecast. Compare gaps and contributions together. An outcome can be more common and more variable. Neither implies that the forecasting process itself changed.
- Recent patterns compare the last two adjacent issue periods. An empty period breaks the comparison. Fewer than 200 paired clusters per period or 100 clusters in a single descriptive segment is flagged as insufficient. These are review thresholds, not tests of statistical significance. Repeated forecasts, pending outcomes, changing coverage and multiple trials all matter.
- For groups present at both endpoints, mix equals the change in share times mean endpoint loss. Within-group contribution equals the change in loss times mean endpoint share. Groups entering or leaving are recorded separately at their full weighted contribution. These components sum to the change in average Brier. Different dimensions describe the same total and must not be added together.
- Range bounds optimize each loss over the interval box intersected with the probability simplex. A change is conclusive for a given metric only if every feasible earlier vector supports that direction or all losses are equal. Keep the cutoffs and outcome fixed. Bounds do not recover the actual earlier vector.
- Equal-probability sensitivity compares an unpooled row-wise isotonic fit in issue order, reverse order and two extreme tie orderings with a fit that pools identical values using count weights. Probe estimates are in-sample diagnostics. The displayed spread is over the four tested orderings only.
- Exit codes are 0 for at least one scored record, 1 for no scored records and 2 for invalid input or an output error. Output paths must be new. Save the plan alongside the data for a reproducible replay.

## Python

```python
from pathlib import Path

from scenariomark import diagnose, diagnosis_example, render_diagnosis

records, plan = diagnosis_example()
result = diagnose(records, plan=plan)
print(result["regrading"]["brier"])
print(result["range_stress"]["brier"])
with Path("review-results.html").open("x", encoding="utf-8") as stream:
    stream.write(render_diagnosis(result))
```

For a prospective check, preserve the unmodified forecast, the proposed change, the frozen settlement definition and the time each was available. Record both outcomes even when a correction looks bad. Revisit on fresh observations before deciding whether to adopt a rule.
