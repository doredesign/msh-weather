# 12. Avalanche danger: NWAC's ratings by elevation, on the page and on the 3D mountain

**Status:** Not started
**Blocked by:** Stages D, E and F wait on written permission from NWAC and the National Avalanche Center (Q-0024). Stages A, B and C need nothing.
**Lands in:** `plans/drafts/` (the permission email), `src/lib/` and `src/client/` (saved layers, the section's rules, the 3D tint), `src/components/` (a new section, the sky bar), `mockups/avalanche/`, `pipeline/` (a new `msh-avalanche` step), `.github/workflows/` (a new small workflow), `src/worker.ts` and `wrangler.jsonc` (one more cron), `src/lib/dataContract.ts` and `schemas/` (a new part), `mountains/` (an optional block), `docs/Data-sources.md`, `docs/hub/`, `e2e/`
**Last touched:** 2026-12-20, written (session 2026-12-20-01). Nothing built.

## Problem and approach

Peter wants a brief avalanche section, not a replacement for NWAC: the danger rating at each of NWAC's three elevation bands in the scale's colors, drawn on the same outline of the mountain the weather section uses, a short summary, and a link out to NWAC for everything else. He also wants a layer on the header's 3D mountain that tints each elevation band in its rating's color, and the 3D view's layers remembered between visits.

Three things found on 2026-12-20 shape the plan:

1. **We may not fetch any of it yet.** NWAC's terms forbid scraping outright and forbid "applications that interact with our Services without our prior written consent". The avalanche.org API, which NWAC publishes through, says on its front page "Please contact avalanche.org / American Avalanche Associate for permission", and its documented part carries one rating per zone, not three bands. The three bands and the forecaster's summary sit on an open but undocumented address. Every app found that shows the ratings (Gaia GPS, CalTopo, onX) describes a partnership. So the plan starts with an ask, and the fetch waits for a yes. The detail and quotes are in `docs/Data-sources.md`.
2. **NWAC's bands are feet, not treeline.** Since winter 2023-24 NWAC calls them lower, middle and upper elevations and gives each zone's ranges. For West Slopes South, the zone Mount St. Helens is in: lower 3,500 to 5,500 ft, middle 5,500 to 6,500 ft, upper 6,500 to 8,000 ft. That is exactly what the 3D tint needs. The summit (8,363 ft) is above the top band and Marble Mountain Sno-Park (2,700 ft) is below the bottom one.
3. **"Not all year" has more cases than two.** What NWAC published over the last three seasons:

| When                                                                                                | What NWAC publishes                                                                                                                         |
| --------------------------------------------------------------------------------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------- |
| From the start of daily forecasts (Nov 25 to Dec 5 in five seasons; it waits for snow) to mid April | A forecast each evening at 6 PM Pacific for the next day, expiring at 6 PM that day. Sometimes a 7:30 AM update                             |
| Within that                                                                                         | A band can have no rating (the lower band on this season's first five forecasts), and a whole forecast can be unrated (seen in other zones) |
| Mid April (the last forecast went out on a Saturday, Apr 12 to 18, in four seasons) to mid November | One spring statement for every zone, no ratings, then a second statement in September                                                       |
| Mid November to the start                                                                           | General avalanche information on Monday, Wednesday and Friday evenings: a short summary, no ratings                                         |
| Now and then                                                                                        | Nothing valid at all (Dec 1 to 2, 2026: the last summary had expired a day before the first forecast)                                       |

The approach: **the page never works out the season from the calendar. It shows what NWAC's latest product is, and nothing once that product has expired.**

- **A rated forecast in force:** the three bands on the outline, each in its color with its number and name, NWAC's bottom line, the day it is for, when it was issued and expires, and the link.
- **A band with no rating:** that band is gray and says "No rating". The others show as usual.
- **Daily ratings not running** (statement or general information): the section shrinks to a few lines. It says NWAC is not issuing daily ratings now, that no rating does not mean no danger, gives the summary when NWAC wrote a short one, and links to NWAC. No colors, and the 3D layer is switched off with a line saying why. This is the state for most of the climbing season, when the mountain is busiest, so it gets as much care as the winter one.
- **Expired, or nothing valid:** the same small section, saying NWAC's last forecast was for which day and linking to NWAC. The page decides this from its own clock at the moment it is read, so a rating can never outlive its expiry, whatever the refresh did.

It is always worded as NWAC's rating for the West Slopes South zone, which runs from the Mount Rainier area to south of Mount St. Helens. It is never "the danger on Mount St. Helens", and never our forecast.

## Decisions (proposed; approved when Peter says go)

1. **Ask first, build the fetch after a yes.** One email to NWAC with the National Avalanche Center copied (`plans/drafts/12-permission-email.md`). Until then the page stays link only (ADR-0002). If the answer is no or never comes, stages D to F are dropped, and stage B still stands on its own.
2. **The summary is NWAC's own bottom line, word for word, as plain text.** It is already brief (226 to 622 characters for this zone, typically about 300). Not an AI summary: the API's own guidance says third parties must not "change the intent, understanding, or accuracy of the information", and a reworded danger message is the one place a wrong word can hurt someone. This is the opposite of the forecaster notes, which are AI summaries because those sources do not allow quoting. If NWAC allows the ratings but not its text, the summary is a sentence built by rule from the ratings ("High above 6,500 ft, considerable below.").
3. **Colors are the official scale's** (National Avalanche Center, `COLORS.md`): low `#50B848`, moderate `#FFF200`, considerable `#F7941E`, high `#ED1C24`, extreme `#231F20`. They become theme tokens. A rating is never shown by color alone: the number and name are always beside it. The scale's icons are used only if the answer to the email allows them.
4. **The fetch is its own small step on NWAC's clock, not part of the twice daily refresh.** NWAC issues at 6 PM for the next day, and the refresh runs at 4:52 AM and 2:52 PM Pacific, so riding the refresh would leave the page blank from 6 PM to 5 AM, which is when people plan tomorrow. A new workflow, `avalanche.yml`, runs `msh-avalanche` and uploads one part; the Worker's cron starts it three times a day (starting values 02:20, 03:20 and 15:40 UTC: after the evening issue, once more in case it was late, and after the 7:30 AM update slot). `refresh.yml` is not touched. The other ways: a third full refresh in the evening (66 NOMADS requests and a forecast log entry to fetch one small file), or the Worker fetching the API itself (no workflow, but a second producer outside the pipeline, with its own checking and its own writes to the bucket).
5. **One new part, `parts/avalanche.json`, under plan 11's contract.** The step reduces whatever NWAC's latest product is to a known shape: the center and zone with their links, the bands' ranges in feet, and either no product or one product with its kind (forecast or summary), issue and expiry times, each band's rating (1 to 5, or a named null for "NWAC gave this band no rating"), and the bottom line as checked plain text. Anything it cannot read holds the part, and the page then shows the expired state once the last good copy runs out.
6. **The bands' ranges come from NWAC each run,** read by a fixed pattern from the center's zone record ("Upper Elevations 8000-6500ft"), not typed into our settings. The mountain's config gains only an optional `avalanche` block naming the center and zone (plan 08, decision 6), so Mt. Hood later is one block (its zone and ranges were checked: upper band to 8,500 ft).
7. **The tint follows NWAC's ranges, with two edges settled here.** Ground below the lower band (under 3,500 ft) is left as the photo. The 363 ft above the upper band's top takes the upper band's color, so the rim is not a bare cap; the key still gives NWAC's own ranges. The color is multiplied into the photo, so bright snow takes it fully and dark forest barely changes, which is the look Peter described.
8. **The 3D layer is off when the page first opens, like the routes,** and sits in the same list. The sky bar's button is then about more than routes, so its label becomes "Layers".
9. **Layers are remembered in the browser's local storage,** one entry per mountain, holding the ids of the layers left on. Nothing leaves the browser. What is read back is checked against the known layer ids. The avalanche layer left on comes back on, and draws only while a rated forecast is in force.
10. **The picker's reserved rating slots go.** The weather section kept an empty slot beside each forecast level for a rating (`TREELINE_BAND`). NWAC's bands do not line up with our levels (the summit is above the top band, Marble Mountain below the bottom one), so a rating beside a level would be wrong for two of the four. The rating lives in its own section, once.
11. **Main page only.** Lone Butte's page gets no section: the sno-park is below the lower band.

## Read first

- `docs/Data-sources.md` (the NWAC and avalanche.org rows), ADR-0002, Q-0002, Q-0024, R-0007
- Plan 11 and `src/lib/dataParts.ts`, `src/lib/pageParts.ts`, `src/lib/freshness.ts` (parts, held parts, saying when)
- `src/lib/skyline.ts` and `src/client/mountainView.ts` (the outline and its scale)
- `src/client/mountain3dScene.ts`, `mountain3dStart.ts`, `src/components/MountainControls.astro` (the ground shader, the layers list)
- `pipeline/src/pipeline/bivouac.py` and `note_check.py` (settling scraped fields at the source; checking fetched text)

## Tasks

**A. The ask (must; Peter sends)**

- [ ] Peter reads `plans/drafts/12-permission-email.md`, changes what he likes and sends it. Q-0024 holds the answer when it comes.

**B. The 3D view remembers its layers (must; needs nothing, ships first)**

- [ ] `src/lib/savedLayers.ts`, pure: stored text to the set of known layers (anything else dropped, unreadable text is none) and back. Unit tests.
- [ ] `src/client/`: read on start, set the boxes, the lines and the routes credit to match, write on each change. A browser that refuses storage simply does not remember.
- [ ] Browser tests: tick a layer, reload, it is on with its box ticked; untick, reload, it is off; a junk entry is ignored.

**C. Mockups (must; made-up ratings, nothing fetched)**

- [ ] 3 to 5 layouts of the section in `mockups/avalanche/`, with an `index.html` table, at phone, iPad and desktop widths, each showing: a mixed day (so yellow on white and extreme's near black are both seen), a band with no rating, daily ratings not running, and expired. They settle where the section sits in each season view, whether it gets a bottom tab, and whether the next day's outlook shows.
- [ ] The tint on the real 3D view from a sample part in the local bucket, at two or three strengths, with the layers list and the key under the mountain. Screenshots for Peter; he picks.

**D. The fetch and the part (must; after permission)**

- [ ] `docs/Data-sources.md`: the rows change from "no" to what was granted, with the credit and limits NWAC asked for. Then the first real responses are recorded (kept out of the repo if NWAC's text may not be republished there; the tests use made-up fixtures of the same shape).
- [ ] `msh-avalanche` with its settings and check: fetch, reduce to the part's shape, strip the bottom line to plain text and check it as notes are checked. Tests per case: rated, one band unrated, wholly unrated, general information, spring statement, nothing valid, a 7:30 AM update, markup and entities in the text, an unreadable band range.
- [ ] The part in the contract (`dataContract.ts`, exported schema), with every null named. `msh-check` holds a part that does not fit.
- [ ] `avalanche.yml`, the Worker's third cron and its settings, shown to Peter before they are built (CLAUDE.md, Scope). The page's "held back" rule and the refresh watch leave this part out of their comparison of part times, since it runs on its own clock.
- [ ] In April, when the season ends: check what the API returns and that the page shows the statement state. The same in November for general information.

**E. The section (must)**

- [ ] `src/lib/avalanche.ts`, pure, the clock passed in: which state the part is in now, the day a forecast is for (the Pacific date of its expiry), and every line of words. Tests for each state and for the minute before and after expiry.
- [ ] The picked layout, drawn on the weather section's outline with the bands at NWAC's ranges. Vocabulary added to `docs/hub/README.md` (danger rating; band, which is never a level). Decision 10's slots removed.
- [ ] Browser tests at three widths: each state, expiry while the page is open, the part missing or unreadable.

**F. The 3D layer (must)**

- [ ] The ground shader takes the bands' heights and colors; which band a height falls in is a pure function with tests. The layer in the list, the key and credit under the mountain while it is on, unavailable with its reason when no rated forecast is in force.
- [ ] Browser tests: on and off, a point high on the cone changes color and one below 3,500 ft does not, the saved choice survives a reload, the share image is never tinted.

**Should, not must**

- [ ] An avalanche warning, watch or special bulletin named above the bands (the API's zone layer carries it).
- [ ] The header readout plan 05 left blocked (danger considerable or higher).
- [ ] The refresh watch emails Peter when, in season, the part has expired and no newer one arrived.
- [ ] Mt. Hood's block, with plan 08.

## Done when

- [ ] NWAC's written answer is in Q-0024, and `docs/Data-sources.md` says what it allows.
- [ ] With a rated forecast in force the page shows the three bands, the bottom line, the day, the times and the link; a minute after expiry it shows none of them.
- [ ] Out of season the section says so in a few lines and the layer is unavailable.
- [ ] The 3D layers come back as they were left after a reload.
- [ ] `npm run verify`, `npx playwright test` and the pipeline checks pass.

## Left out on purpose

- Avalanche problems, the hazard discussion, photos, observations and the weather forecast. NWAC's page is the place for them.
- An AI summary of anything NWAC wrote, and the Q-0002 ask about the mountain weather forecast, kept out of the email so the ask stays small.
- A rating of our own, or one adjusted for Mount St. Helens. The page shows NWAC's zone rating or nothing.
- Slope angle or aspect shading on the 3D view.
- Remembering other choices (the season switch, the picked level, the depth chart's station). Stage B's module could carry them later.
- Shasta and other centers; each has its own terms to read (plan 08).

## Log

- 2026-12-20: Written from Peter's ask (session 2026-12-20-01). Checked first: NWAC's terms and the avalanche.org API (permission needed, Q-0024), the zone and its band ranges, three seasons of what NWAC published and when, and the official scale colors. Peter asked whether an iframe of NWAC's page would avoid the ask: the terms do not name framing, their ban on publicly displaying "portions of our Services" plausibly covers it, and a frame could not give the ratings to the outline or the 3D view anyway.
