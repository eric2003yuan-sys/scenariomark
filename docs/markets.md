# Score a Manifold forecast log

[Try the built-in example](https://eric2003yuan-sys.github.io/scenariomark/markets.html) · [Start with empty inputs](https://eric2003yuan-sys.github.io/scenariomark/markets.html#paste) · [Forecast CSV](https://eric2003yuan-sys.github.io/scenariomark/market-log.csv) · [Fictional market JSON](https://eric2003yuan-sys.github.io/scenariomark/market-example.json)

This free browser tool joins your dated YES probabilities to Manifold resolutions by market ID. It accepts a single market response or an array of market objects. No API key, exchange connection or upload is needed. The supplied examples are fictional. The application does not include a historical market database, request live data or place orders.

## One public resolution in a minute

1. Open the [market JSON](https://api.manifold.markets/v0/market/3zspH9sSzMlbFQLn9GKR) for the example ID in the [Manifold API documentation](https://docs.manifold.markets/api). Save the JSON locally or copy the raw response.
2. In [How it works](https://eric2003yuan-sys.github.io/scenariomark/markets.html#how), choose **Load three fictional forecasts**. This replaces the working inputs. The dated estimates are synthetic and do not represent a trader or the market price.
3. Paste or load the response into the market box and choose **Run check**. In the response checked for this example, the market resolved NO and one update is exactly at close. The two eligible probabilities are 0.65 and 0.25. Loss falls from 0.4225 to 0.0625, a saving of 0.36. Under **Show**, choose **Excluded rows** to see the late update.

If the source changes, check the reported cutoff and label. Use the included fictional files for a fixed example with no external data. The two files in the download kit are `market-log.csv` and `market-example.json`.

## Your own data

Use one row per issue. IDs are case sensitive. Times must be UTC timestamps ending in Z, including seconds and optionally up to three fractional digits.

```csv
market_id,forecasted_at,p_yes
orchard,2025-01-02T09:00:00Z,0.35
orchard,2025-01-31T08:00:00Z,0.75
```

Each resolution record needs the Manifold fields shown below. JSON timestamps are milliseconds since the Unix epoch. Retain the market ID, not a URL or a slug.

```json
{"id":"orchard","outcomeType":"BINARY","createdTime":1735689600000,"closeTime":1738324800000,"isResolved":true,"resolution":"YES","resolutionTime":1738396800000}
```

- The import rejects duplicate market IDs in JSON and duplicate (market ID, issue time) pairs in the log. An unknown ID does not count as a NO.
- Each estimate must be at or after market creation and strictly before the earlier of close or resolution. A 24-hour or seven-day lead requires at least that much time remaining to the cutoff. Choose the lead before interpreting results.
- Only resolved binary YES and NO outcomes qualify. Unresolved, cancelled, fractional MKT and unsupported markets, invalid market times, missing matches and ineligible forecasts are reported separately. Missing or malformed inputs can stop the import. No probability is inferred from a resolved market.
- The main score takes the last eligible forecast for each market. A separate comparison uses only markets with at least two eligible forecasts and gives every pair one vote. Savings are first Brier minus last Brier. Binary Brier is (p − y)² with YES = 1 and NO = 0. Months refer to resolution in UTC.
- A better last forecast can reflect more information at a later time. Related markets and selective logging limit what the result can establish. This check cannot verify that the log was actually recorded at the stated time.

Outputs include local IDs, timestamps, scores and reasons for exclusion. Keep these files private. For [feedback](https://github.com/eric2003yuan-sys/scenariomark/issues/new?template=feedback.md), describe the format and use synthetic data only. ScenarioMark is an independent project with no affiliation to Manifold.
