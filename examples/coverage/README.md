# Do two forecasts cover the same events?

[Explore six samples](https://eric2003yuan-sys.github.io/scenariomark/case.html) · [Run the comparison](https://eric2003yuan-sys.github.io/scenariomark/compare.html) · [Computed values](study.json)

The average score order reverses when we restrict two public archives to a common date window. It stays reversed on shared fixtures, even if we exclude a disputed score. Use this as a lesson in sample selection. It cannot establish which model is more skillful.

| Sample | Football Analytics | FUTLO |
|---|---:|---:|
| Each full archive | 0.5948 (2,147) | 0.6181 (485) |
| Nov 26 – Dec 9, 2026, UTC | 0.6426 (249) | 0.6203 (483) |
| Shared matches, matching final scores | 0.6381 (215) | 0.6150 (215) |
| Also require identical kickoff times | 0.6400 (214) | 0.6165 (214) |
| Include the conflict using the club result | 0.6386 (216) | 0.6151 (216) |
| Omit manual team aliases, exclude conflict | 0.5873 (105) | 0.5600 (105) |

The table follows both sources' convention of averaging each match's **sum** of three squared errors from the unmodified published probabilities. The ScenarioMark audit divides by three and, when enabled, explicitly rescales four-decimal rounding discrepancies. Both forms are included so the difference can be checked. Lower is better.

The full archives run from June 7 to December 22 and November 8 to December 9, respectively. We start the overlap analysis on November 26 because FUTLO describes regular coverage from that point. Lead times may still differ. Overlapping dates and competitions create dependencies. We make no significance claim.

### Matching and exceptions

Within this narrow window we aligned UTC day, competition and ordered team names, with Unicode normalization and a [manual name table](aliases.csv). We checked the resulting keys for uniqueness. Neither goals nor probabilities were used to form pairs. Prefer stable IDs for snapshots of one source.

Of 516 distinct keys, 33 belonged only to the first archive, 267 only to the second, and 216 to both. One fixture had inconsistent scores (Football Analytics 5868088, FUTLO 245015). The primary analysis excludes it. A sensitivity analysis substitutes the [club's published result](https://www.rayovallecano.es/noticias/rayo-vallecano-0-athletic-club-5) for both sources without editing the input. One other game differed in scheduled time. All results concern the pinned snapshots.

## Reproduce

From a checkout with ScenarioMark installed, use an empty directory for the three input files. The following commands fetch the public source data from GitHub. The comparison then runs offline and verifies the input digests.

```sh
mkdir snapshots
curl -fsSL -H 'Accept: application/vnd.github.raw+json' 'https://api.github.com/repos/serayd61/football-predictions-open-data/contents/data/all.csv?ref=6d7a04aed6065eefcdd00745ac01a2513363b667' -o snapshots/fa-all.csv
curl -fsSL -H 'Accept: application/vnd.github.raw+json' 'https://api.github.com/repos/FUTLO-io/futlo-predictions-log/contents/data/predictions_2026-11.csv?ref=8f614bc4ef49f29c89a49669bc1ee337220586ac' -o snapshots/futlo-11.csv
curl -fsSL -H 'Accept: application/vnd.github.raw+json' 'https://api.github.com/repos/FUTLO-io/futlo-predictions-log/contents/data/predictions_2026-12.csv?ref=8f614bc4ef49f29c89a49669bc1ee337220586ac' -o snapshots/futlo-12.csv
python examples/coverage/study.py snapshots reproduced
scenariomark compare reproduced/A.csv reproduced/B.csv reproduced/A-results.csv --check-outcomes reproduced/B-results.csv --low -1 --high 1 --allow-rounding --json pairs.json
```

The script creates `reproduced` and refuses to overwrite it. It verifies the 215 common event IDs against the comparator. Output CSVs use home minus away goal difference. You can open the four files in the browser comparison and select four-decimal rounding.

## Sources and transformations

- Football Analytics. *Settled model predictions dataset: pre-match 1X2 probabilities and results.* [DOI](https://doi.org/10.5281/zenodo.24216824) · [Snapshot](https://github.com/serayd61/football-predictions-open-data/tree/6d7a04aed6065eefcdd00745ac01a2513363b667)
- FUTLO. *FUTLO predictions log.* [Snapshot](https://github.com/FUTLO-io/futlo-predictions-log/tree/8f614bc4ef49f29c89a49669bc1ee337220586ac)

The underlying data uses [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). We selected dates, aligned competitions and clubs, computed goal differences and recalculated scores. The sources do not sponsor this work. The MIT software license does not replace the data licenses.
