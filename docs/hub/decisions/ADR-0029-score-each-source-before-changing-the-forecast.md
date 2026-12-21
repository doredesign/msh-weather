---
id: ADR-0029
title: Score each forecast source against the stations before changing the forecast math
status: accepted
date: 2026-12-20
decision-makers: [peter]
topics: [forecast, pipeline, data-sources]
---

## Context

The middle forecast is the median of five sources read off their own grids. Peter asked whether research says which are more accurate in the western Cascades, how to do better, and whether measurements could come into it. A research pass (plan 13, with its sources) found no study that ranks these models on the south Washington Cascades, that the proven gain is correcting each source against local measurements before combining, and that the page kept no record a source could be checked against: each refresh worked out seven days per source at all six SNOTEL stations and the next refresh overwrote it.

## Options

1. **Measure first:** log what every source says at the stations, score it against what the stations measure, and change the forecast math one rule at a time on those scores.
2. **Apply the research's fixes now** (wet-bulb for rain or snow, a new snow ratio, ECMWF at 0.1 degree). None was measured here, and two pull against each other: the ratio and the precipitation bias.
3. **Fit weights for the sources.** About 5% at best in the research, and fitted weights often lose to equal ones on short histories.

## Outcome

Option 1, as plan 13's decisions (Peter, 2026-12-20, when he said to amend stage A and build stages A and B):

1. Measure before changing anything.
2. The truth is station measurements only. NOAA's gridded analyses are left out: their ground is 2,100 ft too low at the summit and they are built from the same models and stations.
3. The NWS gridpoint forecast is the benchmark the middle forecast has to beat.
4. Equal weights stay; a source is dropped or added by a plan.
5. New rules go in new modules under the full checks. The forecast math in `forecast.py` changes only in stage D, each change with the goldens remade.
6. The log is kept in the state and never grows one file without end.
7. No back-test on past winters (Peter, the same day: not convinced it helps).

Peter also had stage A widened before the build: it logs each source's own 3-hourly steps and the inputs the candidate rules need (humidity for each source, ECMWF at 0.1 degree, RRFS), so that every candidate matures over the same weeks instead of each waiting its own month.

## Consequences

Nothing the page shows changes in stages A and B. Stage D may start on a change only when the scorecard's minimums for it are met, and adopts it only if it beats today's rule on days it was not fitted to (plan 10's test). The summit and mid-mountain cannot be scored against the mountain: nothing measures them (Q-0026). Whether a correction may update itself each refresh is still open (Q-0025). How the build did it is ADR-0030.
