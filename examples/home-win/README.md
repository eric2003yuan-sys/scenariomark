# Would a fixed probability change have helped?

[Run the home-win replay](https://eric2003yuan-sys.github.io/scenariomark/forward.html) · [Try a new monthly file](https://eric2003yuan-sys.github.io/scenariomark/forward.html#next) · [Inspect the affected bands](https://eric2003yuan-sys.github.io/scenariomark/forward.html#november)

One monthly table is sufficient to compare the original binary Brier loss with the loss after a constant probability shift. The replay uses public pre-match aggregates. It never edits forecasts, contacts a data provider or sends an imported file to a server.

## Try the published example

1. Compare the September home-win gaps. The 50–60% band was 6.44 percentage points below the observed rate. The entire schedule was 3.13 points below.
2. Keep those shifts fixed on the original band assignments. October’s 2,177 forecasts in the band imply 1,227 home wins. The larger adjustment needed at least 1,248 for a lower binary Brier score. The smaller one needed 1,212.
3. Switch to **Whole schedule**. This view counts unchanged forecasts as zero improvement and uses every match in the denominator.
4. Select **See affected bands**. From November 1 through 18, the overall score improved with the uniform 3.13-point increase, but four groups covering 3,590 of 7,413 matches had higher mean loss. This figure counts matches in those groups. It cannot recover individual mistakes.

September determines the illustrative adjustments. The backtest is retrospective and November is incomplete. Adjustments to expected goals were reported on November 18, the last day covered by the source. The sample cannot establish how the current model performs.

## Bring a monthly file

Use the exact header of [monthly.csv](monthly.csv). The original full export works as well. Supply one row per month, market and non-empty 10-point band. Use fractions rounded to four decimal places, as published. A home-win event means a home lead at 90 minutes including stoppage time. Extra time and penalties are excluded.

- `1X2_home` is required. The optional `1X2_draw` and `1X2_away` series allow a separate three-way check. Other markets are ignored.
- September 2026 and earlier rows are excluded from evaluation. If only October and November are available, they are shown as historical replay. When later rows are present, only December 2026 onward appears in the new results. December 2026 is also historical. A calendar date alone cannot establish prospective testing.
- Forecasts stay in their original bands. Enter a complete batch for the same model version, sample definition and cutoff. No missing observations are filled in. Keep exports private.
- [synthetic.csv](synthetic.csv) demonstrates two hypothetical months. The broad correction helps in one and hurts in the other. These fictional rows do not describe any real forecasts.

## Check independent monthly totals

[Try the missing-band example](https://eric2003yuan-sys.github.io/scenariomark/forward.html#counts). This fictional export has 2,000 matches. A separate register lists 5,000. The tool withholds the result until you restore the missing 40–50% band.

1. Load the forecast table. For each month, enter the number of **settled home-win forecasts** from an independent register, using the same model version, cutoff and settlement rules. Count each eligible match once. Summing the same export cannot detect a missing row.
2. For multiple months choose **Choose totals CSV** or paste two columns. Use the exact header below, with one row per month and positive whole numbers without separators. The blank template lists the displayed months. Add any missing months from your register.
3. Review the count status before interpreting a score. Changing the forecast file clears its independent totals. **Clear totals** returns to a provisional replay. **Clear import** also forgets the previous local comparison.

```csv
month,expected_n
2027-01,5000
```

| Status | Result |
|---|---|
| Unchecked | No independent count was supplied. The calculation is provisional and the JSON records that limitation. |
| Counts match | Imported and independent counts agree. This alone cannot verify match identity, model versions or genuinely new observations. |
| On hold | A month is missing, a total is absent after checking has started, or the counts differ. Only matched months can display scores. The export contains counts only. |
| Pending or invalid | Edited or invalid input clears the previous scores and export. Check corrected rows or clear the totals to start again. |

**Try it with three synthetic files.** Load [missing-band.csv](missing-band.csv), then [independent-counts.csv](independent-counts.csv). Expect **3,000 missing** and no score. Replace the first file with [complete-month.csv](complete-month.csv) and supply the same independent total again. Expect 5,000 matches, a match on counts, and a worse result for the broad correction. Each example uses fictional dates and results.

With a positive saving the mean loss is lower (**Better**). A negative saving means higher loss (**Worse**). **Unclear** covers signs that cannot be determined given rounding or clipping. Small changes retain their sign. All forecasts keep their original bands.

The page compares home-band counts, means and rates against the published rows, the synthetic template and the previous local import in this tab. A repeated or revised month replaces its previous result. A copied pattern under a different month is a reason to check the source. It does not prove the same matches were reused. The UTC month is a timing check only. Nothing is stored across reloads or sent to a server.

## What can be calculated

For a probability p, binary outcome y and constant shift d, the squared error saved is

```text
(p − y)² − (p + d − y)² = 2d(y − p) − d²
```

Average over the selected rows using the original counts. Multiply by the selected share of the full schedule to report the effect per match on the entire batch. Positive means less loss. The individual squared errors are unknown, but the terms requiring them cancel. If clipping at one might be necessary, the unclipped saving is a lower bound on the clipped saving. This identity does not apply to arbitrary recalibration curves.

With a positive increase the gap must exceed d/2 to reduce mean loss without clipping. A reported rate r rounded to four decimals allows integer win counts from ceil(n × (r − 0.00005)) through floor(n × (r + 0.00005)), intersected with [0,n]. For October the allowed count is unique. The two break-even counts remain unchanged across the rounding range of the input mean. These limits describe rounding only. They are not statistical confidence intervals.

For the three-way illustration, apply the constant offsets (+3.13, −1.565, −1.565) in percentage points across the same matches and average the three marginal savings. Project each resulting vector to the nearest non-negative probability vector summing to one. Euclidean projection cannot increase the distance to a one-hot outcome in that simplex, so the pre-projection saving is a lower bound. The actual projected result requires the original triplets. Matching totals are necessary but do not prove row alignment. This bound does not cover arbitrary normalization or a shift selected by a different market’s band.

## Source and licence

[**VAKYR (vakyr.com)**](https://vakyr.com/) · [Pre-match reliability tables](https://github.com/vakyr/vakyr-football-calibration/tree/da04f023f8e896b42f516d488de44bd988d8a549) · [Original monthly CSV](https://github.com/vakyr/vakyr-football-calibration/blob/da04f023f8e896b42f516d488de44bd988d8a549/calibration_by_month.csv) · [Table builder](https://github.com/vakyr/vakyr-football-calibration/blob/da04f023f8e896b42f516d488de44bd988d8a549/build_tables.py) · [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/)

The source covers 38,241 matches from September 1 to November 18, 2026. We retained the 68 monthly home, draw and away rows in their original order, normalized line endings, reweighted rates, inferred integer counts where unique and computed hypothetical score changes. Retain this attribution with copies. ScenarioMark is independent of VAKYR. No endorsement or financial return is implied.

## Reproduce

Run `python docs/build_forward.py` from the repository root. The script pins both fixture hashes and uses decimal arithmetic. Then run `node web/test_forward.js` to compare the browser calculations with those results. The optional `python web/test_forward.py` exercises the interface with Playwright and Chromium.
