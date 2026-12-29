# Check a single file of football forecasts

[Open the 380-match example](https://eric2003yuan-sys.github.io/scenariomark/football.html) · [Download the CSV](https://eric2003yuan-sys.github.io/scenariomark/football.csv) · [Use your own CSV](https://eric2003yuan-sys.github.io/scenariomark/football.html#paste)

You need one row per settled match. Use a CSV or copy tab-separated spreadsheet rows, including the header. The page runs locally, with no account, server or Python installation.

```csv
event_id,event_date,p_away,p_draw,p_home,result
fixture-1,2025-04-01,0.20,0.30,0.50,1
fixture-2,2025-04-02,0.35,0.35,0.30,X
fixture-3,2025-04-03,0.45,0.25,0.30,2
```

Use 1 for a home win, X for a draw and 2 for an away win. Keep probabilities in **away, draw, home** order. Each fixture ID must be unique. The date is the event date in YYYY-MM-DD format. Keep the result definition fixed, including any extra-time rules.

The browser also accepts the original 19-column [Football Analytics settled CSV](https://github.com/serayd61/football-predictions-open-data) schema. Download `data/all.csv` or a competition file and load it directly. The page uses fixture IDs, UTC kickoff times, league, final scores, published probabilities and result. It checks the score against the result column. Choose **Competition** to review the imported leagues separately. No rows from this external feed are bundled in the example.

## Read one score

For the first fictional row, the result vector is (0, 0, 1). Mean Brier is (0.20² + 0.30² + 0.50²) ÷ 3 = 0.12667. Some sites show the sum, 0.38. Ranked probability score uses the cumulative errors at the two boundaries, (0.20² + 0.50²) ÷ 2 = 0.145. Lower is better for both scores.

The trial mixes each probability with 10% uniform weight. At p = 0.50, this gives 0.90 × 0.50 + 0.10 ÷ 3 = 0.48333. The report pairs each trial with its own original forecast and shows the difference in mean Brier. Positive means the trial reduced error. Click **Increased error** to inspect adverse matches.

## Reproduce the season

The included example is a derived [FiveThirtyEight SPI archive](https://github.com/eric2003yuan-sys/scenariomark/tree/main/examples/league), 2022/23 Premier League. The original data is licensed [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). The software is MIT. Retain the source credit and description of changes when redistributing the CSV.

The [builder](https://github.com/eric2003yuan-sys/scenariomark/blob/main/docs/build_trials.py) checks two pinned inputs and joins snapshot B to final score margins by fixture and date. It converts the margins to 1/X/2, keeps the original probability precision and rewrites column names.

1. Download the CSV, then open **Check my CSV**. Strict mode flags a rounded total. Allow rounding and run again. The tolerance is 0.0001 around one, with proportional rescaling. Exactly 74 of 380 rows need this adjustment.
2. The report shows mean Brier 0.19192 and RPS 0.20028. The 10% blend increases mean Brier to 0.19234. Four of ten match months improve, but the full-season score gets worse. The trial hurts 217 matches.
3. Compare the average draw probability of 22.74% with 87 draws in 380 matches (22.89%). A close aggregate figure can conceal differences by month.

Match dates do not establish when the forecasts were made. The season is a retrospective illustration. Testing other weights on the same results would introduce selection bias. No future skill, trading returns or endorsement by data providers is implied.

For a different question, [compare two snapshots](https://eric2003yuan-sys.github.io/scenariomark/compare.html#paste) or [check monthly summary tables](https://eric2003yuan-sys.github.io/scenariomark/forward.html).
