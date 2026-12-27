# Review three-way forecasts

Use `scenariomark review` to find rows worth checking, separate evidence available at forecast time from later surprises, and test a simple competing estimate. The program runs offline and leaves the input unchanged. All example data on this page are fictional.

## Try a ten-row investigation

With Python 3.10 or newer, run

```sh
python -m pip install -U scenariomark
scenariomark review --example --save-input deliveries.jsonl --html review.html --json review.json
```

Open `review.html`. You should see five scored records, one pending and four excluded. Try these steps.

1. Choose **scale candidate**. For ETA-06 the stored outer targets are −0.02 and 0.06 hours. Both miss the supplied intervals. Multiplying by 100 would fit all three targets, but you still need to confirm the unit with the source.
2. Select **midpoint sum** in the input checks. The source intervals admit a valid distribution. Their individual midpoints add to 103%. Ask for a coherent point forecast. The original record stays excluded. Inspect the feasible alternative without replacing the source.
3. Select **Outcome checks** and **range miss**. ETA-08 arrived one hour late. The boundary rule assigns B while the source interval containing that value is C. Determine which definition the probabilities describe. The saved Brier score also differs from the recomputed one.
4. Under **All records**, search for `order-3` and select ETA-04. The two forecasts share the same observation and cutoffs. Inspect the probability and loss changes relative to ETA-03. Different issue times can reflect new information.
5. Compare the two rows with a dated reference. The trial helps one and hurts one. Never decide on a policy with this little evidence.

In the report, select a reason, mark a decision and enter a short note. **Export decisions** before closing the tab. Import the JSON into the same report to resume. The file contains record IDs, reasons, decisions, notes and a digest identifying the report. Conflicting imports are rejected as a whole. Nothing is saved to browser storage. The HTML and result JSON contain the underlying data. Keep these files and any notes private.

## Input

The installed example writes a copy of the ten records when requested. Use a fresh output name to review a file of your own, such as `scenariomark review deliveries.jsonl --html second.html`. The remaining commands use paths from the source checkout.

Each nonblank UTF-8 JSON Lines record contains a unique `id`, an `issued_at` timestamp and three `scenarios`. The [full example](../examples/review.jsonl) fits on ten lines.

```json
{"id":"eta-415","group":"Delivery hours","event_id":"order-415","issued_at":"2026-01-02T10:00:00Z","scenarios":[{"label":"A","target":-2,"probability":0.6},{"label":"B","target":0,"probability":0.3},{"label":"C","target":6,"probability":0.1}],"middle_label":"B","reference":{"as_of":"2026-01-01T18:00:00Z","low":0.3,"middle":0.5,"high":0.2},"resolved_at":"2026-01-02T20:00:00Z","actual":7}
```

All timestamps require a time zone and seconds. Labels and IDs are trimmed, printable and at most 120 characters. Use finite numbers. A forecast needs three distinct targets, three distinct labels and probabilities in [0, 1] summing to one within 1e−12. Supply probabilities as fractions. Targets and observations must use the same unit.

Use **inclusive outer cutoffs** only when they were defined in advance. A result equal to the lowest target belongs to the low category. A result equal to the highest belongs to the high category. The open interval between them belongs to the middle category. Point estimates and narrative branches do not automatically define these events. See [scoring conventions](method.md).

| Optional fields | Meaning and checks |
|---|---|
| `group`, `event_id` | Default to `all` and the record ID. Use separate groups for incomparable units or horizons. Repeated group/event pairs and opposing directions are flagged across the visible file. |
| `middle_label` | Requires this label to be the median target. A mismatch blocks scoring. |
| `source_ranges` | An object with each original label mapped to a closed target interval, e.g. `{"A":[-3,-1],"B":[-0.5,0.5],"C":[4,8]}`. Missing or invalid ranges, overlaps including a shared endpoint, and targets outside their own supplied interval block scoring. Omit the entire field if unavailable. |
| `probability_ranges` | The same three keys with [minimum, maximum] pairs in [0, 1]. Invalid intervals, an impossible unit sum or any point outside its interval block scoring. Overlapping probability intervals are fine. |
| `direction` | `up`, `down` or `neutral`. On a signed, zero-centered scale, the probability-weighted target pointing the other way by at least `--direction-tolerance` (default 0.5 input units) prompts review. A weighted boundary is a diagnostic proxy. It need not equal an expected outcome. |
| `actual`, `resolved_at` | Supply both once known. Resolution must follow issue. Use the time the result became available. Omit both for an open forecast. |
| `unavailable` | A short explanation of missing or unsuitable evidence, e.g. `"Unverified start"`. Cannot be combined with an outcome. Excludes this row while preserving its input checks. |
| `reference` | A distribution on the exact same events with keys `low`, `middle`, `high` and `as_of`. The timestamp must be no later than issue. Late or malformed references are ignored with a flag. The original can still be scored. |
| `stored` | A resolved record may supply saved `brier` and/or `rps`. A difference above 0.00005, allowing for floating point rounding, prompts reconciliation. |
| `checkpoint` | A resolved record may supply `{"at":"2026-01-02T12:00:00Z","value":-1}` strictly between issue and resolution. Opposite nonzero signs at the checkpoint and endpoint trigger a warning. |

Unknown top-level keys, duplicate IDs, invalid metadata or times and unreadable JSON stop the run. Invalid scenario structures and supplied interval problems are recorded per row wherever possible. Missing optional fields leave their checks unavailable. Source intervals are supplied by the analyst. ScenarioMark does not parse natural-language evidence or retrieve missing observations.

## Read the output

- `input_queue` lists IDs by review priority, with scaling and source-range concerns first, structural checks next, then other warnings and unavailable-only records. Within each tier, larger reference gaps come first. A flag can have a reasonable explanation.
- `outcome_queue` puts stored-score disagreements first, then higher Brier losses. It includes low-probability outcomes (at most 10%), misses on a most likely class of at least 60%, sign changes, and disagreements between literal ranges and the cutoff rule. A rare event alone does not prove a forecasting error.
- `rows` contains the evidence for each ID. `checks` and `observations` distinguish input issues and hindsight. `explanations` suggests what to verify. Counts overlap. Every visible row has one status of `scored`, `pending` or `excluded`.
- `summary` and `groups` show the denominator, class-wise mean probabilities and frequencies, plus mean Brier and normalized RPS. Both losses are lower when better. `equal_event_scores` averages within each group/event pair before averaging across pairs. This sensitivity check does not establish independence.
- A scale warning compares the largest absolute target to the median magnitude of up to 50 recent distinct events in the same group. It requires 10 prior events, excludes the current event, uses the first eligible issue per retained event, and tests a 25-fold difference in either direction. Simultaneous issues cannot inform each other. This heuristic alone leaves scores unchanged. A separate candidate factor of 100 or 0.01 requires at least two targets outside supplied ranges and all three back inside under the same multiplier. No values are repaired.
- `earlier` links the immediately preceding issue for the group/event if unambiguous. Matching outer cutoffs allow a three-way probability delta. `score_delta` is current loss minus earlier loss only if both records are scored, the observation is identical and the earlier result was unknown at the later issue. Changed cutoffs, conflicting outcomes and previously known results get separate flags. Review event identity and model changes yourself. Two versions can differ for more than one reason.

### When the midpoints do not sum to one

If the saved values match the quoted probability midpoints and their sum is invalid, `midpoint_sum` flags the row. With feasible bounds, `midpoint_candidate` shows one illustrative distribution. It shifts all free midpoints equally until their total reaches one, fixing any value that would cross an interval endpoint at that endpoint and redistributing the remainder. This minimizes the sum of squared changes to the midpoints. The candidate does not use the outcome. It is never scored or substituted for the forecast. Infeasible intervals have no candidate. Reject the example when labels, source versions or event definitions disagree.

## Compare an adjustment fairly

For each valid dated reference, take the largest absolute probability difference across the three categories. If it reaches `--gap` (default 0.10, or ten percentage points), the illustrative trial averages the two distributions equally. Otherwise the trial keeps the original estimate. The three averages in `summary.paired` use exactly the same resolved records. `helped` and `hurt` compare trial Brier with the original, ignoring ties within 1e−12. Check the reference alone and both losses before considering a trial. No adjustment is written back.

Fewer than 200 distinct scored or paired group/event combinations receive an **INSUFFICIENT DATA** notice. Larger samples remain descriptive. For a real change, record a baseline at issue time, preselect cost and error targets, test on fresh events and retain the existing method if the results do not hold up. Reconstructed historical references only support simulated comparisons.

## Check inputs before settlement

~~~sh
scenariomark review examples/review.jsonl --inputs-only --require-valid --html checks.html
~~~

The example intentionally exits 1. It still writes the report. `--inputs-only` (Python `inputs_only=True`) discards `actual`, `resolved_at`, `stored`, `checkpoint` and `unavailable` before evaluation, including when selecting prior observations for the scale check. Valid rows appear as unblocked in the report and have JSON status `pending`. Use a frozen forecast-time export for all other fields, particularly source intervals and reference probabilities. `--require-valid` exits 1 if any row is excluded. Warnings alone allow the check to pass.

## Replay and Python API

```sh
scenariomark review examples/review.jsonl --as-of 2026-01-02T11:00:00Z --gap 0.15 --html cutoff.html
```

A cutoff hides later issues and masks later outcomes, stored scores and checkpoints until resolution. Group comparisons use all issues visible at that cutoff. Use the original data snapshot at the cutoff to avoid later changes to input fields such as availability, targets or source ranges. A timestamp alone cannot verify provenance.

```python
from pathlib import Path
from scenariomark import read_jsonl, render_review, review

with Path("examples/review.jsonl").open(encoding="utf-8") as stream:
    result = review(read_jsonl(stream), gap=0.10, direction_tolerance=0.5)
print(result["summary"]["paired"])
print(result["input_queue"])
with Path("inspection.html").open("x", encoding="utf-8") as out:
    out.write(render_review(result))
```

The CLI prints the summary as JSON. Exit 0 means at least one visible row was scored or remains pending. Exit 1 means there were no visible records or all were excluded. Exit 2 indicates a usage, data or file error, including a completely empty input. Choose new output names for each run.
