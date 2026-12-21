---
id: R-0009
title: A station's broken depth reading feeds the estimate as if it were real
status: open
likelihood: high
impact: medium
topics: [estimate, data-sources]
mitigation: Check each station's depth against the water in its snow before the formula uses it, and fall back to the outcome without that station
---

Seen on 2026-12-20 while building plan 14's mockups. Surprise Lakes sent daily depths of 25, 32, then 7 in (Dec 15 to 17), an hourly 84 in between, and no depth since Dec 18 3 AM, while the water in its snow rose steadily from 5.8 to 8.3 in through a storm. The other five stations gained 4 to 8 in over the same day. The 7 is almost certainly wrong.

The refresh accepts any depth from 0 to 400 in, so the Lone Butte formula is using 7 in for Surprise Lakes today. Recorded: the live estimate was 9.6 in at 5:10 AM on Dec 20. Inferred, not measured: with Surprise Lakes near 35 in the same formula gives about 14.5 in, so the page is likely some 5 in low at Lone Butte. Marble Mountain's formula does not use this station.

The scoring step already drops a one day spike (`STATION_SPIKE_IN`), but only when scoring, and a wrong value that stays is not a spike.

If it is to be fixed: a fixed rule, not a guess. For example, a depth that falls by more than half in a day while the station's water rises is refused, the station counts as missing, and the estimate uses its outcome without that station (the config already has one, "Spencer Meadow only", give or take 9 in). That changes the estimate math, so it needs Peter's go and its own plan or a stage in plan 10.
