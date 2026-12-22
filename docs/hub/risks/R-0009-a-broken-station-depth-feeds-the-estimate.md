---
id: R-0009
title: A station's broken depth reading feeds the estimate as if it were real
status: open
likelihood: low
impact: medium
topics: [estimate, data-sources]
mitigation: Each depth is checked against the water in the station's snow before the formula uses it (ADR-0035); what is left is an error within 24 in
---

Seen on 2026-12-20 while building plan 14's mockups. Surprise Lakes sent daily depths of 25, 32, then 7 in (Dec 15 to 17), an hourly 84 in between, and no depth since Dec 18 3 AM, while the water in its snow rose steadily from 5.8 to 8.3 in through a storm. The other five stations gained 4 to 8 in over the same day. The 7 is almost certainly wrong.

The refresh accepts any depth from 0 to 400 in, so the Lone Butte formula is using 7 in for Surprise Lakes today. Recorded: the live estimate was 9.6 in at 5:10 AM on Dec 20. Inferred, not measured: with Surprise Lakes near 35 in the same formula gives about 14.5 in, so the page is likely some 5 in low at Lone Butte. Marble Mountain's formula does not use this station.

The scoring step already drops a one day spike (`STATION_SPIKE_IN`), but only when scoring, and a wrong value that stays is not a spike.

If it is to be fixed: a fixed rule, not a guess. For example, a depth that falls by more than half in a day while the station's water rises is refused, the station counts as missing, and the estimate uses its outcome without that station (the config already has one, "Spencer Meadow only", give or take 9 in). That changes the estimate math, so it needs Peter's go and its own plan or a stage in plan 10.

**Seen again on 2026-12-21, worse, through the backup source.** Recorded: NRCS timed out during the 2:52 PM refresh, so the estimate fell back to NOHRSC, whose copy of the readings held 172 in for Spencer Meadow (NRCS: 27 in) and 227 in for June Lake on Dec 11, 16 and 21. The page showed 84.7 in at Lone Butte. The same formula on NRCS readings about 40 minutes later gave 29.3 in. The refresh's checks passed it, since they accept any depth under 400 in. That morning's 38.8 in at Lone Butte came the same way, without an outage: NRCS had no recent depth for Surprise Lakes, and NOHRSC filled in 129 in from Dec 18.

The backup half is closed by ADR-0033: the estimate reads NRCS alone, and an outage keeps the last good estimate, marked with its time. The other half stays open: a wrong depth that NRCS itself sends still feeds the estimate.

**What separates wrong from surprising (measured 2026-12-21).** The water in the snow is weighed by a separate instrument, so it can check the depth. Over the six stations' daily readings from October 2016 to 2026-12-21, October through June (16,743 with both values):

- The depth never rose more than 6 in in a day beyond what the water gained could make at 5% water, a very light snow. The largest real rises, 20 to 23 in, all came with 1.6 to 3.3 in of water.
- No pack of 12 in or more was lighter than 7.9% water.
- 18 days held more water than solid ice of that depth could, nearly all in packs of 7 in or less, so this test needs care on a thin pack.

Against the known bad readings: Surprise Lakes' 84 in on Dec 17 came with 0.5 in more water since midnight, when it was 32 in; its 7 in on Dec 18 came with 6.8 in of water, more than 7 in of solid ice holds (6.4). Both fail. Limits: NRCS corrects daily readings afterward, so the record shows few raw errors, and an hourly check needs its own margins. A wrong depth within a few inches of the right one passes.

**Lowered 2026-12-21.** The estimate now leaves out a depth the snow could not have reached (plan 16, ADR-0035). Both of Surprise Lakes' wrong depths above are refused. It stays open for what the check cannot see: a depth wrong by less than 24 in, or a sensor that drifts slowly.
