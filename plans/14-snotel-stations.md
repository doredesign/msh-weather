# 14. Snow at the stations

**Status:** Not started
**Blocked by:** Nothing in the plan. Its boxes are unticked only because `npm run verify` stops in the pipeline's lint on a file of plan 13's session (`candidate_grib.py`); see the Log for what is built and proved.
**Lands in:** `mockups/snotel-stations/` (done), `pipeline/` (a new fetch module and a new published part), `schemas/`, `src/lib/`, `src/client/`, `src/components/`, `e2e/`, `docs/Data-sources.md`, `docs/hub/`
**Last touched:** 2026-12-20, built on both pages (session 2026-12-20-03, ADR-0031).

## Problem and approach

The page fetches six SNOTEL stations twice a day and uses them to work out the sno-park estimates, but a reader sees almost none of it: a picker inside the season chart draws one station's depth, and a table sits folded away under "More about this page". Peter asked for the stations to be shown properly: where each one is on the mountain, how high, what it reads now (snow depth, temperature and the rest), and how that has changed lately, with the whole season a tap away, on desktop and above all on a phone.

What a skier or climber wants from the stations, in order:

1. **How deep is it, and how high does the snow start?** Depth against elevation. The stations run from 2,140 ft (Pepper Creek) to 4,440 ft (Swift Creek); the sno-parks sit at 2,700 and 3,160 ft, in among them.
2. **Is it building or melting?** The change in 24 hours and 7 days, and a line of the last weeks.
3. **Is it snowing or raining up there now?** The temperature against freezing, and how much precipitation fell.
4. **Where is that?** Three of the page's stations are on the mountain (Swift Creek and June Lake on the south side, Sheep Canyon on the west). Three are 13 to 22 miles east, toward Lone Butte. The page has to be honest that half of them are not on the mountain. A seventh, **Spirit Lake** (777:WA:SNTL, 3,520 ft, 4.9 mi north of the summit, running since 1983; NRCS station list, read 2026-12-20), is the only one on the north side. The page does not use it; Peter asked for it to be shown (2026-12-20).

Checked with NRCS on 2026-12-20 (the AWDB station service): the page's six stations record the same things, hourly and daily: snow depth (SNWD), the water in the snow (WTEQ), precipitation as a running total (PREC), and air temperature (TOBS hourly; TMAX, TMIN, TAVG daily). None records wind, humidity or soil readings, so there is nothing else to show.

Five layouts are mocked up with real readings in `mockups/snotel-stations/` (open `index.html`). They share one view of a single station: three charts stacked on one time axis (depth, temperature with a freezing line, precipitation each day), a switch for 7 days, 6 weeks or the whole season, and a readout that follows a finger dragged across.

**Recommended: layout 5, a map over the profile.** Peter's favorite of the first four was layout 1, stakes on the profile: the ground seen from the south, west to east, with a snow stake at each station, planted at its elevation and as tall as its snow is deep. It answers how high and how deep at once and speaks the page's own language (the skyline in "Weather on the mountain"), and the stations and the two sno-parks are listed under it from the highest down, which shows the estimates sitting in among the measurements they come from. He asked for a map on top, the sno-park estimates drawn on both pictures, and Spirit Lake. Layout 5 is that:

- **The map and the profile are drawn to the same width**, so each station's dot on the map sits straight above its stake, and a dotted line joins the chosen one. The map says which side of the mountain; the profile says how high.
- **A sno-park is a hollow diamond and a hollow stake with its estimate in italics** on both, since its depth is an estimate.
- **Spirit Lake is drawn like every other station.** It is on the north side, which the view from the south cannot show, so the map above is what says which side it is on. A dotted stake with a line in the key to explain it was tried and dropped: Peter found the wording unclear and asked for it to match the others (2026-12-20).
- **Nothing moves when a station is picked.** The first version of layout 5 opened a row in place, and Peter found the page jumped (2026-12-20): a row closing above the one tapped shifts everything under the finger. Now picking a station on the map or the profile only marks it and names it in one line of fixed height under them. Its readings and charts open over the page, never inside it: on a phone in the site's bottom sheet (the one "More" uses), on a wide screen in place of the list while the two pictures stay put. The sheet and the panel keep one size, with arrows to step to the next station up or down, so stepping moves nothing either. Measured in a browser: the page's scroll and the place of every row are the same before and after picking, stepping and closing.

**The profile's heights are stretched, and it says so.** The view is 32 mi across and the ground in it rises about 1.4 mi, so at true scale the mountain would be some 20 px tall. Heights are drawn about 7 times taller than distances on a desktop and about 10 times on a phone, and a line under the picture gives the number. It is also not a slice through the ground: it is the highest ground anywhere in each column of the map, a skyline with no perspective, which is why hills stand behind stations that sit in valleys.

The other three: the map alone (layout 2) is the prettiest on a wide screen but shows no elevations; a small chart each (layout 3) compares trends best and has the weakest sense of place; one chart and a table (layout 4) is the densest and the least like the rest of the page.

### What the real readings showed

The mockups were built on Dec 20 in a storm, and the stations misbehaved in ways the design has to carry:

- **Hourly depth has long gaps in storms.** Over 15 days June Lake sent 204 of 360 hourly depths and Surprise Lakes 68. Water, precipitation and temperature were complete. So a line goes dashed across a gap, and a change "in 24 hours" is left blank when there is no reading near 24 hours ago.
- **A depth sensor can be plainly wrong for days.** Surprise Lakes went 32, 84, 7 in on Dec 17 to 18 and has sent no depth since, while the water in its snow kept rising (5.8 to 8.3 in). The 84 is a spike the scoring step's rule already drops (`STATION_SPIKE_IN`); the 7 is not a spike and no rule catches it. The page says "no depth since Dec 18" and greys the number. The live Lone Butte estimate is using that 7 today (R-0009).
- **The newest daily values are often missing** until NRCS fills them, so "now" comes from the hourly readings, as the estimate's `latest` already does.

## Decisions (proposed; approved when Peter says go)

0. **Spirit Lake joins the mountain's config** as a seventh station, shown in this section and in the season chart's picker. It feeds no estimate: the fitted formulas do not use it.
1. **A section of its own, "Snow at the stations"**, after "Snow depth this season" on the main page and on Lone Butte's page, each leading with its own nearest stations selected. No new bottom tab on phones: it sits under the Depth tab.
2. **One new published part, `stations`** (`data/parts/stations.json`, plan 11's contract): for each station, daily depth, water, precipitation total, high and low since Oct 1, and hourly depth, water, precipitation total and temperature for the last 14 days, as lists aligned to one list of days and one of hours, null where the station sent nothing. Values are as NRCS sent them. About 60 KB before compression.
3. **One fetch module, `pipeline/src/pipeline/station_readings.py`**: one function that takes its window (begin, end), its duration and its list of elements, and this plan's two AWDB requests a refresh through it (one daily, one hourly) for every station in the mountain's config. `update.py`'s own depth fetch moves onto it, so the stations are fetched once. Plan 13's scoring calls the same function with its own window, the season so far (agreed with that session on 2026-12-20). Whichever plan lands first creates the module.
4. **Every number shown is a rule over fetched readings** (`src/lib/`, pure, tested): the change in 24 hours and 7 days, the 24 hour low and high, each day's precipitation from the running total. Nothing is smoothed or filled in.
5. **Messy readings are shown as messy, by fixed rules:** a spike is dropped by the scoring step's rule and its one setting; a gap is drawn dashed; a depth older than 12 hours is greyed and dated. A check for a depth that disagrees with the water in the snow is left out here (R-0009 asks for it where it matters most, in the estimate).
6. **The elevation profile and the relief map are made once per mountain** by the terrain setup script from the USGS elevation it already fetches (a wider box, to reach the eastern stations), kept in the bucket beside the heightmap. Plan 08's new mountains get it from the same script.
7. **One convention per job:** the folded "SNOTEL stations behind the estimate" table in "More about this page" goes, replaced by a link to the new section. The season chart's station picker stays (it shows a station against past seasons and its projection, which this section does not).

## Read first

- `mockups/snotel-stations/index.html`, then the layout Peter picked and `_shared/stations.js` (the rules to move into `src/lib/`).
- `plans/11-one-data-contract.md` (how a part is added and checked), `pipeline/src/pipeline/parts_settings.py`, `src/lib/dataParts.ts`.
- `pipeline/src/pipeline/update.py` (`awdb`), `score_settings.py` (`STATION_SPIKE_IN`, and Q-0021 on what a daily reading's date means).
- `src/client/snowDepthView.ts` and `src/lib/chartTip.ts` (the page's chart and tooltip conventions).

## Tasks

### A. Pick the layout (Peter)

- [ ] Peter picks a layout, or parts of several (Q-0027).

### B. The readings (must)

- [ ] ~~Spirit Lake in `mountains/mt-st-helens.json`, through `scripts/mountain-setup.py` (its NWS grid cell and NOHRSC id), with its past seasons in `climo.json`. The golden test and `check.py` take a seventh station.~~
      Struck: a seventh entry in `stations` changes what `forecast.py` and `update.py` fetch and write, which the goldens pin (ADR-0031, item 1).
- [ ] Spirit Lake in `mountains/mt-st-helens.json` under a new optional list, `context_stations`: shown in the section, used by no estimate or forecast.

- [ ] `station_readings.py`: the fetch function (window, duration and elements as arguments) and the two requests through it, parsed into the part's shape, with tests on saved answers (a gap, a missing newest day, a spike).
- [ ] The `stations` part: its id, file, contract and schema; held back on its own if it fails, like the others.
- [ ] ~~`update.py` takes its depths from the same fetch. The golden test still passes.~~
      Struck: `update.py` is pinned byte for byte and runs as its own step, so it could share the function but not the answers (ADR-0031, item 2).
- [ ] The refresh's new step, `msh-stations`, in `.github/workflows/refresh.yml`, and its command registered in `pipeline/pyproject.toml` (a gate file: Peter applies the patch).
- [ ] `docs/Data-sources.md`: the SNOTEL row says what is fetched now.
- [ ] Confirm what date a daily PREC, TMAX and TMIN value belongs to (Q-0021 settled it for depth only). Done from NRCS's own answers, not its documentation: ADR-0031, item 3.

### C. The section (must)

- [ ] The rules in `src/lib/` with tests: now, the changes, stale, gaps, each day's precipitation, the spike rule.
- [ ] The chosen layout in Astro and Tailwind, reusing the pill switch, the chip and the chart colors; real tap targets; dark mode.
- [ ] The single station view: three charts on one time axis, the range switch, the dragged readout, keyboard reachable, in the bottom sheet on a phone (the `<dialog>` convention of `BottomTabs.astro` and `menus.ts`) and in place of the list on a wide screen.
- [ ] A browser test that holds the rule: picking a station, stepping to the next and closing leave the page's scroll and the rows where they were.
- [ ] Screenshots at phone, iPad and desktop, light and dark, shown to Peter before the browser tests are written.
- [ ] Browser tests: the section draws from the part, picking a station, the range switch, a held back part.
- [ ] The "More about this page" table becomes a link. Lone Butte's page gets the section.

### D. Should

- [ ] The elevation profile and the relief map from the terrain setup script, for any mountain (decision 6), with a rule that places each number clear of its neighbors (the mockup's are placed by hand per station). Until then St. Helens' are fixed files made by the mockup's build script.
- [ ] A second switch that compares all six on one scale (layout 3's idea) if Peter wants it beside layout 1.

## Left out on purpose

- **Past seasons at each station** (the median band): the season chart's picker already does it.
- **Snow density, or calling snow heavy or light:** it would need thresholds nobody has asked for.
- **Guessing new snow from precipitation and temperature:** that is a model, not a reading. The three charts side by side let a reader see rain on snow for themselves.
- **Fixing the estimate when a station's depth is broken:** real, and separate (R-0009). It changes the estimate math, so it needs its own plan.
- **Stations as pins in the 3D view:** only three of the six are inside its frame.

## Done when

- [ ] On a phone, the section shows where each station is, its elevation, its depth, the change in 24 hours and the temperature without a tap, and one tap opens its last weeks with the whole season a second tap away.
- [ ] A station that has gone quiet says since when, and never shows an old depth as current.
- [ ] `npm run verify` and `npx playwright test` pass.

## Log

- 2026-12-20: Written with four layouts mocked up on real readings (session 2026-12-20-03). Layout 1 recommended. Numbered 14 because the avalanche and forecast accuracy sessions took 12 and 13 the same morning.
- 2026-12-20: Peter: "build what you have on the page." Built (ADR-0031 lists what the build decided). Boxes are not ticked, by the plans' rule: `npm run verify` passes typecheck, lint and the site's 500-odd tests, then stops in the pipeline's `ruff check` on `candidate_grib.py`, which is plan 13's. Evidence so far, for whoever ticks them once verify passes whole:
  - B, the readings: `pipeline/tests/test_station_readings.py`, `test_stations_part.py`, `test_stations_check.py`, `test_mountain.py` (context stations), `test_check.py`, `test_contract_check.py`; `src/lib/dataContract.test.ts`, `pageParts.test.ts`, `dataRoute.test.ts`, `refreshSettings.test.ts` (the workflow's step); `schemas/stations.schema.json`. The command's registration waits on the gate patch.
  - C, the section: `src/lib/stationReadings.test.ts`, `stationText.test.ts`, `stationsModel.test.ts`, `stationDrawings.test.ts`, `seasonView.test.ts`; `e2e/stations.spec.ts` (33 runs at the three widths: every station on the map, the skyline and the list; an old depth; picking, opening, stepping and closing move nothing; the readout; a missing part; a held back part; "More about this page"; Lone Butte's page). The whole browser suite passes.
  - Done when: all three hold but for verify stopping where it does.
- 2026-12-20: Peter: skip the special mark for the north side station, keep it the same as the others. Spirit Lake's stake is now drawn like the rest and the key line is gone.
- 2026-12-20: Peter likes the map and profile stacked, not the page jumping when a row opens, and asked what "Behind the mountain" meant. Layout 5's rows no longer open in place: a station opens in the bottom sheet on a phone and in place of the list on a wide screen. The key now says "Station on the north side, which the mountain hides from the south".
- 2026-12-20: Peter: layout 1 is probably his favorite; asked for layout 4's small map above the profile, the sno-park estimates on both pictures, the north side station, and whether the profile is exaggerated. Layout 5 added with all of it, Spirit Lake confirmed with NRCS and added to the mockup data, and the stretch stated under the profile. Layout 5 recommended.
