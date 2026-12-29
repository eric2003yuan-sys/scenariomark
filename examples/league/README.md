# Data and attribution

These three files are a derived sample of 380 Premier League matches from the 2022/23 season. The [FiveThirtyEight SPI field guide](https://github.com/fivethirtyeight/data/tree/master/soccer-spi) describes the original match probabilities. The [original data license](https://github.com/fivethirtyeight/data#license) is [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). Keep attribution with copies. The repository's MIT license covers the software.

- A is a [third-party copy preserved in July 2022](https://github.com/pablolopez2733/Sports_Viz/tree/9365d63ab6a7da903c390224717c3d99b1b3a8f4/Soccer/Predictability/data).
- B and final scores come from the [Internet Archive copy of the SPI match file captured in March 2025](https://web.archive.org/web/20250306125411id_/https://projects.fivethirtyeight.com/soccer-api/club/spi_matches.csv).
- All 380 final scores and dates were checked against [OpenFootball](https://github.com/openfootball/football.json/blob/74f91dec7bc4c1ff3cd9f69efd756628498c5b1d/2022-23/en.1.json).

The transformation selects league 2411 and season 2022, builds a unique key from the season and ordered clubs, converts dates to ISO format, reorders probabilities to away win, draw, home win and subtracts away goals from home goals. Original probability values remain unchanged. The inclusive thresholds are -1 and +1. This key is unique in this sample only.

Capture dates are not issue times. A later snapshot can use more information. This example demonstrates coverage and revision effects, not model improvement. No data provider endorses this project.

## One-file replay

[Open the match check](https://eric2003yuan-sys.github.io/scenariomark/football.html) or [download the combined CSV](https://eric2003yuan-sys.github.io/scenariomark/football.csv). The derived file joins B to the final margin by event and date, replaces the margin with 1, X or 2 for home, draw or away, and retains the original probability precision. [Scoring and rounding guide](https://github.com/eric2003yuan-sys/scenariomark/blob/main/docs/football.md). Please retain this attribution with copies.
