---
id: Q-0028
title: Does sunny or cloudy come from the NWS forecast alone, or from the models too?
status: answered
ask: [peter]
raised: 2026-12-21
topics: [forecast, data-sources, ui]
answered: 2026-12-21
answer: "The models too: the NWS and GFS, HRRR, ECMWF IFS and AIFS, by the median, with a split shown when they disagree, scored against GOES-18 and Sentinel-2 (ADR-0032)."
---

Plan 15 puts the sky on the 7-day cards: sunny, mostly sunny, partly sunny, mostly cloudy or cloudy on a day nothing falls, in place of the sun the cards draw today for every dry day.

Two places the number could come from:

- **The NWS forecast alone (first proposed).** Its gridpoint response, which the refresh already downloads for every place, carries the percent of the sky covered by cloud, 7 days out. No new source, no new request. One number, no range.
- **The models as well.** GFS, HRRR, IFS and AIFS all publish cloud cover (checked in the runs of 2026-12-21), so the page could show a middle and a range as it does for snow. That is four more fields fetched each refresh and new forecast math. The first draft said there was nothing to score them against; that was wrong, since GOES-18 and Sentinel-2 both see cloud.

Peter (2026-12-21): take the other sources' view too. Answered in ADR-0032.
