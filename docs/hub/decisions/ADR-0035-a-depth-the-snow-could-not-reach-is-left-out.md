---
id: ADR-0035
title: A station depth the snow could not have reached is left out of the estimate
status: accepted
date: 2026-12-21
decision-makers: [peter]
topics: [estimate, pipeline, data-sources]
---

## Context

A SNOTEL depth sensor sometimes sends a plainly wrong number, and the estimate used it (R-0009). A real storm can look wrong too. Peter, 2026-12-21: "allow for surprises / deviations from the pattern." Then, of plan 16: "yes build it."

## Options

1. **Judge a depth by the station's own water readings, with wide limits.** Catches only what the snow could not have done.
2. **Judge it by what is usual for the date, or by the other stations.** Refuses real surprises: storms differ between stations up to 22 miles apart.
3. **Judge it by whether it lasts.** Spencer Meadow repeated a wrong 173 in for two days, so lasting proves nothing by itself.

## Outcome

Option 1, in `pipeline/src/pipeline/depth_check.py`, with every limit in `depth_check_settings.py`.

- A depth is compared with the station's last good one. It is refused when it is more than 24 in above it, after allowing 20 in of snow for each inch of water gained, or more than 24 in below it.
- The water gained is the larger of what the snow's scale and the precipitation gauge say. With no water reading, the depth is kept.
- After 3 days with nothing good, the station's new level is believed, unless it has sent one number every time.
- The check is given 10 days of hourly readings. Since the first of them may be the wrong one, it also starts from each reading that disagreed and keeps the start that refuses fewest.
- In place of a refused depth the estimate uses the station's last good one from the two days it already looked back, or counts the station as missing (ADR-0033). The run's log names each one, and the note behind the give or take chip names a station's newest depth when it was left out.

Replayed at the time of every refresh from October 2021 to 2026-12-21 (October through June, six stations, raw hourly readings), the newest depth was refused 30 times in 17,379. All 30 were wrong: no station stayed near a refused depth. With 5 days of readings in place of 10, one refresh trusted Spencer Meadow's 173 over its real 46.

## Consequences

- A wrong depth within 24 in of the right one still gets through. At worst that moves Marble Mountain about 37 in and Lone Butte about 10.
- The season's daily depths, which draw the chart, are not checked. "Snow at the stations" still shows what NRCS sent.
- Changing a limit means running `pipeline/scripts/replay_depth_check.py` again first.
