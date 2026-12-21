---
id: ADR-0031
title: Build details for "Snow at the stations", decided by the session
status: proposed
date: 2026-12-20
decision-makers: [claude]
topics: [ui, pipeline, architecture, data-sources]
---

## Context

Peter approved plan 14 with "build what you have on the page" (2026-12-20), after choosing layout 5 and asking that nothing move when a station is picked. Building it left choices the plan did not settle, and turned up three things the plan did not know. Each choice is reversible.

## Options

Each choice below names the other way.

## Outcome

What research changed from the plan:

1. **Spirit Lake is a context station, in a new optional list `context_stations` in the mountain's config, not a seventh entry in `stations`.** The plan's decision 0 put it in `stations`. But `forecast.py` and `update.py` read that list, so a seventh station would add model fetches at its point to every refresh and change `data.json` and `forecast.json`, which the golden tests pin byte for byte; remaking the goldens needs a fresh recorded refresh. A context station is fetched only by the new stations step and shown only in the new section. The other way (in `stations`) would also put it in the season chart's picker and give it past seasons.
2. **`update.py` keeps its own depth requests.** The plan's decision 3 moved them onto the shared fetch. `update.py` is pinned byte for byte, and the two run as separate steps, so they could share only the function, not the answers. NRCS is asked four times a refresh, not two. The shared function exists and plan 13 calls it.
3. **A daily value's date is the day it ends.** Recorded from NRCS's answers on 2026-12-20 for June Lake and Swift Creek, Dec 15 to 19: the daily depth, water and precipitation total dated d equal the hourly reading at 00:00 on d + 1, as Q-0021 found for depth. So day d's precipitation is the total dated d less the total dated d - 1, and a daily depth is drawn at the end of its day. The mockups drew both a day early.

The refresh:

4. **The stations part is written by its own step, `msh-stations`,** after the parts are split and before the checks, with `continue-on-error`: a failed NRCS fetch holds only this part. The other way was inside `msh-update`, which is pinned.
5. **The part holds what NRCS sent and nothing else:** no smoothing, no filling, no dropped spike. The page's rules decide how to show it. Its lists are read by position from `daily_from` and `hourly_from_utc`; the refresh checks that they agree in length before writing and before publishing, since JSON Schema cannot say it.
6. **The command is registered through a gate patch** (`pipeline/pyproject.toml`), which Peter applies.

The page:

7. **The relief map and the skyline are kept in git** (`src/assets/stations/`, `src/lib/stationsGround.json`), made by `scripts/stations-ground.py`. The plan's decision 6 kept them in the bucket beside the heightmap. A component imports them at build time, they are 180 KB together, and the page then never waits on the bucket for them. The other way suits more mountains better and stays plan 14's stage D.
8. **A depth is old once it is 12 hours behind the newest reading any station sent,** not behind the clock: a part held back whole is the freshness tag's to say. An old depth is greyed, dated ("no depth since Dec 18") and shows no change.
9. **The glitch rule is the scoring step's** (more than 12 in above both neighbors, or below both), applied to hourly and daily readings alike, on the page only.
10. **A change "in 24 hours" needs a reading within 6 hours of 24 hours earlier,** and "in 7 days" one within a day; with none, no change is shown. Depth goes missing for hours in storms.
11. **What the reader picked in this section lives in `stationsSection.ts`,** not in the page's one state value: no other section reads it, both pages share the section, and `page.ts` is near its length limit.
12. **The list sits beside the pictures, and a station opens in its place, from Tailwind's `xl` (1280 px).** Below that a station opens in the bottom sheet, iPads included, since the column beside the pictures would be under 300 px wide there. The list and the panel are one height, and the sheet and the panel keep one size.
13. **The phone's four tabs stay as they were;** the section is in the More sheet. In climbing season the section stays, after the mountain: the stations still measure the snow a climber meets.
14. **The history is read with the page's one readout box,** as every other chart is, not with the mockup's values that followed the finger in the strips' headings.
15. **The old table in "More about this page" keeps what only it said** (which sno-park's estimate each station is used for) and loses its depth and change columns, with a link to the section. The plan said it would become a link alone.
16. **A sno-park's row carries the page's give or take chip** when this run's data says how the estimate was worked out, and the plain words otherwise.

## Consequences

Spirit Lake has no past seasons and no projection, and is not in the season chart's picker; putting it there is a config move and a fresh set of goldens. Number positions beside crowded marks are set by hand per station (`stationSettings.ts`), so another mountain needs its own or a placing rule (plan 14, stage D). The stations section says it could not load until the first refresh after the gate patch publishes `parts/stations.json`.
