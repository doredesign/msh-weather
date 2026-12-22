# 16. Leave out a station depth that cannot be right

**Status:** Done
**Blocked by:** nothing
**Lands in:** `pipeline/` (a new pure module, its settings, `update.py`'s hourly request), the golden fixture, `docs/hub/`
**Last touched:** 2026-12-21, built (session 2026-12-21-02).

## Problem and approach

A station's depth sensor sometimes sends a number that is plainly wrong, and the estimate uses it as if it were real (R-0009). A wrong 7 in at Surprise Lakes made Lone Butte read about 5 in low on Dec 20.

A real storm can also send a number that looks wrong. Peter, 2026-12-21: "allow for surprises / deviations from the pattern." So the check refuses only what the snow could not have done, and when in doubt the reading is used.

**The approach:** each station weighs the water in its snow with a separate instrument. A new depth is compared with the last good one from the same station. If the depth moved much further than the water can explain, the reading is refused and the station's last good one is used instead.

### What five and a half seasons of raw readings show

Read from NRCS on 2026-12-21: every hourly depth with a water reading at the six stations, October through June, from October 2021 to 2026-12-21. 173,207 readings. The hourly ones matter because NRCS leaves errors in them that it corrects in the daily ones.

| Extra depth allowed, up or down | Refused, too high | Refused, too low | Refused, but the new level turned out real |
| ------------------------------- | ----------------- | ---------------- | ------------------------------------------ |
| 12 in up, 18 in down            | 270               | 7                | 4                                          |
| 18 in                           | 265               | 7                | 0                                          |
| **24 in**                       | **265**           | **7**            | **0**                                      |

"Turned out real" means the station did not come back to within 12 in of its earlier depth in the next five days.

- **The 4 real ones are the surprise to allow for.** Sheep Canyon went from 26 to 46 in and on to 49 in on the evening of 2025-01-04, while its water reading lagged hours behind. A 12 in limit refuses that storm for four hours. 24 in lets it through.
- **A wider limit costs almost nothing.** Nothing at all fell between 18 and 24 in. Against 12 in, 24 in lets through one more reading that did not last (Sheep Canyon, 12 to 29 in, 2021-11-11).
- **Most of the wrong ones are one number, over and over.** 237 of the 272 are Spencer Meadow sending 171 or 173 in. This season NOHRSC's copy had it at 172.
- **Both known errors this season are refused:** Surprise Lakes' 84 in (Dec 17) and 7 in (Dec 18).

## Decisions (proposed; approved when Peter says go)

1. **The limits.** Too high: more than 24 in above the last good depth, after allowing 20 in of new snow for each inch of water gained (5% water, lighter than any pack measured here). Too low: more than 24 in below the last good depth. Both are named settings.
2. **How surprises get through.** Four ways, each with its own test:
   - The 24 in allowance, on top of what the water explains. The largest one day rise beyond the water in ten seasons of daily readings was 6 in.
   - **The precipitation gauge counts too.** The water gained is the larger of the snow's own water and the gauge's total, so a stuck or lagging scale cannot refuse a real storm by itself.
   - **A new level that lasts is believed.** After 3 days of refused readings the station starts again from what it sends now, unless it has sent the same number every time, which is how a broken sensor looks. In the data no station needed this.
   - **No water reading, no refusal.** Without something to compare with, the depth is used as sent.
3. **What a refused reading does.** The station's last good reading in the two days the estimate already looks back is used. With none, the station counts as missing: the formula made for that case is used, or the last good estimate stays (ADR-0033).
4. **Nothing is hidden.** "Snow at the stations" keeps showing what NRCS sent. The run's log names each refused reading: the station, the time, the depth, the last good depth and the water gained.
5. **The season's daily depths are not checked.** They draw the chart and the formula's value on a report's date. NRCS corrects them within days, and a daily check would need its own limits.

## Read first

- R-0009 and ADR-0033, then `pipeline/src/pipeline/update.py` (`write_data`) and `station_readings.py`.
- `pipeline/tests/test_golden.py`: what may not change by a byte.

## Tasks

### A. The rule (must)

- [x] `depth_check.py`, pure: one station's hourly depths, water and precipitation in; the readings kept and those refused, each with its reason, out. Settings in a module of their own. Proved by `test_depth_check.py`.
- [x] Tests from real readings, saved as a small fixture: Surprise Lakes' 84 and 7 refused; Spencer Meadow's 173 refused for as long as it repeats; Sheep Canyon's storm of 2025-01-04 accepted at every hour; one test for each of the four ways in decision 2. Proved by `test_depth_check.py`.
- [x] A script in `scripts/` that replays the rule over past seasons and prints the table above, so a later change to a limit is checked the same way. Run it with the precipitation gauge counted, which the table above does not include. If that lets a known error through, stop and tell Peter. Run on 2026-12-21 as `replay_depth_check.py`: 30 of 17,379 refused, all of them wrong; no known error let through.

### B. In the estimate (must)

- [x] `update.py`'s hourly request asks for depth, water and precipitation over ~~5 days~~ 10 days, not depth over 2. The extra days only give the check its last good depth; the estimate still looks back 2. Proved by `test_update_outage.py`.
  - 5 was too few: on 2022-03-03 it held mostly Spencer Meadow's repeated 173 in, and the check trusted that over the real 46.
- [x] The golden fixture gains NRCS's answer to that request for the recorded refresh, with the recorded depths kept. `data.json` must stay the same byte for byte: nothing in that refresh should be refused. Proved by `test_golden.py`.
- [x] A failing test first: Lone Butte's estimate with Surprise Lakes at ~~7 in~~ 90 in, then the fix. Proved by `test_update_outage.py`: it read 16.7 in before the fix, 1.7 after.
  - The recorded refresh had too little snow for 7 in to be wrong. The real 84 and 7 are tested on the rule itself.
- [x] The refused readings in the run's log. Proved by `test_update_outage.py`.

### C. The record (must)

- [x] An ADR with the limits and the table; R-0009 closed or lowered; the `msh-update` row in `pipeline/README.md`; the SNOTEL row in `docs/Data-sources.md`.

### D. Should

- [x] The note on how an estimate was worked out says when a station's newest depth was left out. Its words and place go to Peter first. Proved by `test_update_outage.py`, `estimateBasis.test.ts` and `e2e/estimateMark.spec.ts`.

## Left out on purpose

- **Comparing with neighboring stations.** They are up to 22 miles apart and storms differ between them, so a disagreement is often real.
- **A list of each sensor's known bad numbers** (173 at Spencer Meadow). The rule already refuses them, and the number changes when a sensor is replaced.
- **Learning the limits by itself.** They are fixed and change by hand, like the estimate's math (ADR-0026).
- **Correcting a reading.** A depth is used as sent or not used.

## What it will not catch

A wrong depth within 24 in of the right one. At worst that moves Lone Butte about 10 in and Marble Mountain about 37 in, because Marble Mountain's formula counts each inch at Pepper Creek 1.5 times. The replay found one such jump, of 17 in, at Sheep Canyon, which no estimate uses; every wrong jump at Pepper Creek was over 55 in and is refused. If one ever gets through there, a tighter limit for Pepper Creek alone is the next step.

Surprise Lakes' 7 in is refused by a single inch (it fell 25). A smaller wrong fall passes.

A sensor that drifts slowly passes too.

## Done when

- [x] The replay refuses this season's two known errors and none of the readings that turned out real.
- [x] With a station sending a refused depth, the estimate uses its last good one, and the log says so.
- [x] `npm run verify` passes, with the golden output unchanged.

## Log

- 2026-12-21: Written. Peter asked how to tell a wrong number from a surprising one, said yes to a plan, and added that it must allow for surprises. The limit went from 12 to 24 in on the replay, because of Sheep Canyon's storm.
- 2026-12-21: Peter: "yes build it." Stages A to C built (ADR-0035). Added to the rule: the first reading given may be the wrong one, so the check also starts from each reading that disagreed and keeps the start that refuses fewest. A run on NRCS's live readings refused nothing and gave Lone Butte 29.3 in.
- 2026-12-21: Stage D built. Peter: "I don't want it to be in your face. maybe as a tooltip on an info icon or similar? you tend to be too wordy." So it is one gray line in the note the give or take chip already opens, there only when a newest depth was left out: "Not used: Surprise Lakes 7 in (Fri 3:00 AM). Likely a sensor error."
