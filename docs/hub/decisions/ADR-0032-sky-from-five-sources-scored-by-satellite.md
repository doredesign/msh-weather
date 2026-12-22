---
id: ADR-0032
title: Sunny or cloudy comes from the same five sources as the forecast, by the median, scored against satellites
status: accepted
date: 2026-12-21
decision-makers: [peter]
topics: [forecast, data-sources, pipeline]
---

## Context

Plan 15 puts the sky on the 7-day cards. Its first draft took it from the NWS gridpoint forecast alone, since that number is already downloaded, and said the models could not be scored because nothing on the ground measures cloud. Peter asked why not take the other sources' view too, and whether to average them with the most reliable as a tie breaker (Q-0028). The scoring objection did not hold: GOES-18's clear sky mask is free on AWS every 5 minutes, and the Sentinel-2 passes the satellite view already reads see cloud too.

## Options

1. **The NWS alone.** No new fetch, one number, no range; and no way to show that forecasts disagree.
2. **The NWS and four models, averaged, the most reliable breaking ties.** Cloud is often all or nothing between forecasts, so a mean lands on a "partly sunny" none of them said, and which source is most reliable for cloud here is not known.
3. **The NWS and four models, by the median, with a split shown when they fall into two camps, scored against satellites.** About 85 MB more a refresh, a new step and a new part.

## Outcome

Option 3 (Peter, 2026-12-21: "yes rewrite it that way"):

1. The sources are the NWS gridpoint forecast, GFS, HRRR (48 hours), ECMWF IFS and ECMWF AIFS: the forecast's own five.
2. The day's sky is their median with equal weights, as for snow. Weighting or dropping one waits for the scores and goes through a plan (ADR-0029, item 4).
3. The truth is satellites, since the stations measure no cloud: GOES-18 every day, Sentinel-2 on the days it passes. The NWS forecast is the benchmark.

How a split is drawn, and the split rule's numbers, are plan 15's proposals until Peter picks a mockup.

## Consequences

The cards can say when forecasts disagree, and every source is scored from the first refresh that logs it. The sky gets its own step and part, so `forecast.py` and `update.py` and their goldens stay as they are. Revisit if the satellites prove unable to tell snow from cloud over the sno-parks often enough to score by.
