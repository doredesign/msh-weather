# 15. Sunny or cloudy

**Status:** In progress
**Blocked by:** Nothing. Stages B and C (the sky log and the satellite truth) go first, since the scores need weeks.
**Lands in:** `pipeline/` (a new step, `msh-sky`, a new published part, `sky`, and the satellite truth), `.github/workflows/refresh.yml`, `schemas/`, `src/lib/` (the contract, the sky rules, the icons), `src/client/sevenDayView.ts`, `e2e/`, `docs/Data-sources.md`, `docs/hub/`
**Last touched:** 2026-12-21, stage A closed: the look (ADR-0034) and the split rule picked by Peter (session 2026-12-21-01).

## Problem and approach

The page says how much falls and whether it is rain or snow, but never whether the sun is out. Worse, it draws a sun when it does not know: a 7-day card for any day with under 0.02 in of precipitation shows a sun icon and "Mostly dry" (`fallsAs` in `src/lib/sevenDay.ts`, `FALLS_ICON` in `src/lib/icons.ts`). A dry overcast day and a clear one look the same. This week's own forecast has the case: Monday Dec 28 at Marble Mountain is 0.01 in and 78% cloud in the NWS forecast, and the card would show a sun.

Rain, snow and mixed icons are already on the cards. What is missing is the sky on the days nothing falls.

**Five sources, as for snow.** The page's other forecast numbers are the median of five sources (plan 13), and the sky is done the same way (ADR-0032, Peter 2026-12-21):

- **The NWS gridpoint forecast**: a `skyCover` layer (percent of the sky covered by opaque cloud) in the same response the refresh already fetches, 7 days out, hourly for two days and 6-hourly after (read 2026-12-21).
- **GFS, HRRR, ECMWF IFS and ECMWF AIFS**: each publishes total cloud cover as a field of its own (GFS and HRRR `TCDC` for the entire atmosphere, IFS and AIFS `tcc`; all four in the runs of 2026-12-21), and low, middle and high cloud separately. One forecast step of total cloud is about 0.8 MB from GFS, 0.7 MB from HRRR, 0.46 MB from IFS and 0.35 MB from AIFS, so about 85 MB a refresh over the steps the forecast already uses.

Their disagreement is information. A morning fog deck or an inversion is often forecast by some sources and not others, and a reader deciding whether to drive up should see that the forecasts split rather than a middle none of them said.

**The words are the NWS's own.** Its forecast terms page (weather.gov/bgm/forecast_terms, read 2026-12-21) gives five, by eighths of the sky covered: sunny (1/8 or less), mostly sunny (to 3/8), partly sunny (to 5/8), mostly cloudy (to 7/8), cloudy. It also says the sky is left out when rain or snow is likely, since the precipitation says it. The page does the same: a wet day keeps its rain or snow icon, a dry day gets its sky.

**Scored against satellites, since nothing on the ground measures cloud.** The SNOTEL stations record no sunshine (plan 14 checked). Two satellites see the mountain:

- **GOES-18** (NOAA's western weather satellite) publishes a clear sky mask for the whole US every 5 minutes, free on AWS (`noaa-goes18`, product `ABI-L2-ACMC`, about 3.7 MB a file; NOAA's terms: "open to the public and can be used as desired", attribution requested; read 2026-12-21). One file an hour through a day's daylight is about 33 MB, and gives every day a measured share of cloud over each place. Its pixels are about 2 km across, it views the mountain at a slant from far to the south and west, so a high cloud shows some miles from where it is (a worked estimate, not measured), and like every cloud mask it can mistake bright snow for cloud.
- **Sentinel-2**, which the satellite view already uses, passed over the mountain on 42 of the last 92 days (Sep 21 to Dec 21, from Earth Search; three satellites, 2A, 2B and 2C), always at about 11:15 Pacific. Its pixels are 20 m, and its scene classification tells snow from cloud by the shortwave infrared, which is exactly where GOES is weakest. But it is one moment every two days or so, and it reads only the satellite view's ground (9.6 km each way from the mountain's center: the summit and Marble Mountain, not Lone Butte). So it is the referee, not the daily truth: on the days it passes it checks GOES's cloud share at that hour, and it scores the forecasts at that hour too. The satellite step reads each pass's scene classification and cloud probability already; today it uses only the clear pixels and keeps nothing of a cloudy pass. Here it logs each pass's cloud share once, by its id, before anything is thrown away.

## Decisions

Accepted by Peter on 2026-12-21: 1, 3 and 6 (ADR-0032), and 4 with one forecast on each side. 5 and 8 are replaced by ADR-0034 (see The look). The rest are proposed, approved when Peter says go.

1. **The sources are the NWS forecast and GFS, HRRR (its first 48 hours), ECMWF IFS and ECMWF AIFS**, each read at the place's own cell, as the snow is.
2. **Each source's day is its mean sky cover over that day's daylight** at the sno-park, sunrise to sunset by the pipeline's existing `sun_times`. Today's uses the daylight hours left, and is empty after sunset. Night is left out: "sunny" is a daytime word. In December the models' 3-hourly steps put two or three values in a day's daylight (AIFS, 6-hourly, one or two); the NWS gives hourly ones for two days.
3. **The day's sky is the median of the sources that reach it, with equal weights, not the mean.** Cloud is often all or nothing between forecasts: two at 5% and two at 95% average to 50%, "partly sunny", which none of them forecast. The median is what the page already uses for snow. With an even count it is the mean of the middle two, so no tie needs breaking. Weighting or dropping a source waits for the scores and goes through a plan (ADR-0029, item 4).
4. **A split is two camps, not the two extremes: at least one forecast on each side** (Peter, 2026-12-21). The card shows a split when at least one source says sunny or mostly sunny and at least one says mostly cloudy or cloudy; a source at partly sunny is on neither side. The mockups' real Tuesday (Dec 22) is the case: HRRR alone says clear (3% at Lone Butte), the NWS partly sunny (50%), and GFS, IFS and AIFS cloudy (90 to 100%, low cloud in all three), so the card shows a sun and a cloud. Two on each side would have hidden HRRR and said "Cloudy". The count has one home in `src/lib/settings.ts`; if the scores show one odd forecast setting off splits that do not happen, raising it to two is that one setting.
5. **On the card:** one icon and one word when the sources agree (the usual case); two icons with a slash and no words when they split (Peter, 2026-12-21); a tap or hover on either lists what each source said, in the tooltip convention the page already has (`chartTip.ts`).
6. **Scored against GOES-18 every day and against Sentinel-2 on the days it passes.** The NWS forecast is the benchmark the median has to beat (ADR-0029, item 3). Both satellites get their rows in `docs/Data-sources.md` before any code fetches them.
7. **One new step and one new part.** `msh-sky` fetches the five sources' cloud at every point of the mountain's config (the sno-parks, the Bivouac, the summit) through plan 13's byte range reader (`candidate_grib.py`, which already reads GFS and HRRR from AWS and IFS and AIFS from ECMWF by each file's index), and the NWS layer from the gridpoint response. It writes the day's per-source values to the state's sky log and a `sky` part (plan 11's contract) for the page. `forecast.py` and `update.py` are not touched, so their goldens stand.
8. **A wet day shows what falls, a dry day shows the sky.** The wet rule stays as it is (0.02 in). "Mostly dry" and its always-on sun go.
9. **Both sno-park pages get it** (the cards are one component).

## The look (settled by Peter, 2026-12-21)

Recorded in ADR-0034, with the drawings and the chart's measurements in the appendix at the end of this plan: the sky under the weekday on every 7-day card; in "Weather on the mountain" an icon for each day and each night over the chart, one icon on each level's card for its next 24 hours, and a Sky row in the each-forecast table. A wet part shows only what falls (the page's snowflake, raindrop, or both); a dry one its sky, with a sun by day and a moon at night. A split shows two icons with a slash and no words. Where this differs from decisions 5 and 8 above, ADR-0034 wins.

## Read first

- `src/lib/sevenDay.ts` (`fallsAs`, `dayCards`), `src/lib/icons.ts` (`FALLS_ICON`, `FALLS_CHIP`), `src/client/sevenDayView.ts`, `src/lib/chartTip.ts`.
- `plans/13-forecast-accuracy.md` and ADR-0029: the source log, the candidate reader (`candidates.py`, `candidate_grib.py`, `candidate_settings.py`), the scorecard and its `ready` rule.
- `pipeline/src/pipeline/satellite.py` and `satellite_composite.py` (`open_and_clear`): where each pass's cloud layers are read.
- `plans/11-one-data-contract.md` (how a part is added) and plan 14's `msh-stations` (the last part added, and its gate patch).

## Tasks

### A. Mockups (Peter picks)

- [x] Four variants of the day cards in `mockups/sky/`, on this week's real numbers from all five sources, each with a split day, at phone, iPad and desktop widths, light and dark: Proved by the six variants Peter chose from, recorded in the Log and ADR-0034.
  1. The sky takes the dry chip's place: a sun, a sun behind a cloud or a cloud, with the word. Wet days unchanged.
  2. One weather icon at the top of every card, as most weather sites do: sun, sun and cloud, cloud, rain, snow, mixed.
  3. A small sky icon beside the weekday on every card, wet or dry, with the chip as it is.
  4. A thin strip across each card showing the sky through that day's daylight, so a clear morning that clouds up shows as one.
- [x] The split drawn both ways: two icons with a slash and "Sunny / cloudy", and two icons alone. Proved by Peter's pick of icons alone (ADR-0034, item 7); the mockups are removed, their drawings kept in the appendix.
- [x] Peter picks one, or parts of several, and how many forecasts on each side make a split (decision 4). Proved by ADR-0034 (variant 6) and decision 4 (one on each side).

### B. The log (must, first: a refresh not logged is lost, and the scores need weeks)

- [ ] `docs/Data-sources.md`: the GFS, HRRR, ECMWF and api.weather.gov rows say the cloud fields are read.
- [ ] `msh-sky`: the five sources' total cloud at every point, each day's daylight mean per source, with tests on saved answers (a source missing, HRRR ending at 48 hours, a day with one daylight step).
- [ ] The sky log in the state, beside the source log, and never one file without end (ADR-0029, item 6).
- [ ] The step in `.github/workflows/refresh.yml`, and its command in `pipeline/pyproject.toml` (a gate file: Peter applies the patch).

### C. The truth (must)

- [ ] `docs/Data-sources.md`: a GOES-18 row, checked against NOAA's terms and the product's own documentation, with what it needs for credit.
- [ ] Once a day, yesterday's daylight from GOES-18: one clear sky mask an hour, the share of cloudy pixels in a box around each point, with the box's size in one setting. Tests on a saved file.
- [ ] The satellite step logs each Sentinel-2 pass's cloud share at the summit and Marble Mountain, once per pass id, before a pass is dropped as cloudy and whether or not the view is written. Tests on a saved pass.
- [ ] The two compared on the days both see: how often GOES calls cloud where Sentinel-2 sees snow. If it is often, the score leans on Sentinel-2 alone over snow, and the plan's Log says so.

### D. The cards (must)

- [ ] The `sky` part: its id, file, contract and schema; held back on its own if it fails, like the others. The page's contract takes a missing part until the first refresh writes it, and the cards then fall back to today's dry chip without the sun.
- [ ] The sky rules in `src/lib/` with tests: the five words at each threshold, the median of two to five sources, a split by the camp rule and a lone odd source that is not one, a wet day, a day with no sky.
- [ ] The icons in `icons.ts`, in the chosen layout, reusing the page's sun and its `sun` tokens.
- [ ] The tooltip listing each source's word for the day.
- [ ] A Vocabulary line for the sky words and "split" in `docs/hub/README.md`.
- [ ] The ECMWF credit sits near the cards as its terms ask, now that ECMWF numbers drive them.
- [ ] Screenshots at phone, iPad and desktop, light and dark, shown to Peter before the browser tests are written.
- [ ] Browser tests: a clear dry day, a cloudy dry day, a split day and a wet day each show the right icons and words; the tooltip lists the sources; a missing part shows no sun.

### E. The scores (must, once a month of log is in)

- [ ] A sky question in the sources' scorecard: for each source and for the median, how often its word was right against GOES-18, and how far off its percent was, by days ahead; the same against Sentinel-2 at its hour; the NWS as the benchmark.
- [ ] `ready` for the sky set by the same rule as plan 13's questions.
- [ ] Peter reads the first scores. Dropping a source, weighting, or moving the split rule is a plan's change, not this one's.

Variant 6 (Peter, 2026-12-21) moves the sky in "Weather on the mountain" from Should to Must, by part of the day; its stage D tasks follow from the mockup Peter settles on.

### F. Should

- [ ] Low, middle and high cloud from each model, logged as candidates beside the total (about three times the bytes), to test whether low and middle cloud alone match the satellites better: thin high cloud counts in a model's total but not in the NWS's opaque cloud, and still lets the sun through.
- [ ] The sky in "Weather on the mountain" (mockup variant 5): an icon and word beside each level's next 24 hours, an icon beside each day's label on the chart (above it where the day's column is too narrow, as on a phone), and a Sky row in the each-forecast table, which is where that section already shows each source. Read at the summit, the Bivouac and Marble Mountain. Mid-mountain and the summit read the same cell, so they always show the same sky; GFS, IFS and AIFS give the summit, the Bivouac and Marble Mountain the same numbers (one 0.25 degree cell), so only HRRR and the NWS tell the levels apart. Worded as the sky over the mountain, never as the summit being clear (see Left out).
- [ ] Plan 05's sun readout in the header: "sky mostly clear tomorrow", by a threshold in `READOUT_RULE`, shown only when the sources do not split.
- [ ] Fog and blowing snow, from the NWS `weather` layer in the same response (today's held rain, snow, snow showers and blowing snow; no fog this week). Not checked: how often the NWS sets fog for these mountain cells, so look at a few weeks of the log before drawing an icon.

## Left out on purpose

- **Whether the summit is in the cloud or above it.** Sky cover is how much of the sky is covered seen from the ground in a cell. It cannot say that a cloud deck sits at 4,000 ft with the summit in the sun, or that a cap cloud sits on the summit over a sunny sno-park, and those are the cases a climber cares about most. HRRR publishes cloud base and top heights, but only 48 hours out, and turning them into "in the cloud" is new forecast math. A plan of its own, if wanted, and the satellites here could score it.
- **Weights, or a most reliable source to break ties** (decision 3): equal weights until the scores say otherwise, and then through a plan.
- **The night sky.** A clear night matters for a spring refreeze; that belongs with the climbing season readouts, not the day cards.
- **Sunshine hours, UV, and the sky on the share image.**
- **RRFS**, which plan 13 logs as a candidate: it joins the sky only if it joins the forecast.

## Appendix: the drawings and measurements

The mockups were removed once the look was settled (Peter, 2026-12-21). What stage D needs from them:

**Colors**, proposed for the `@theme` block beside `sun` and `sun-ray`: `cloud` light-dark(#e3eaf0, #43566a), `cloud-back` light-dark(#bccad6, #2f4255), `cloud-edge` light-dark(#6c7f91, #a3b4c4), `moon` light-dark(#7c6fb0, #d9d3f2).

**Icons**, each in an 18 by 18 box (`viewBox="0 0 18 18"`), drawn at 16 to 20 px:

```text
sun(cx, cy, s)    <g transform="translate(cx-9s cy-9s) scale(s)">: rays (optional)
                  M9 1.5v2M9 14.5v2M1.5 9h2M14.5 9h2M3.7 3.7l1.4 1.4M12.9 12.9l1.4 1.4M3.7 14.3l1.4-1.4M12.9 5.1l1.4-1.4
                  stroke sun-ray, width 1.6, round caps; then a circle at 9,9, r 4, fill sun
moon(cx, cy, s)   same transform; M12.6 3.6A5.6 5.6 0 1 0 14.9 12.2 4.6 4.6 0 0 1 12.6 3.6Z, fill moon
cloud(x, y, s)    M5.2 14.5h8.3a3.1 3.1 0 0 0 .5-6.15 4.3 4.3 0 0 0-8.2.9A2.7 2.7 0 0 0 5.2 14.5Z
                  transform="translate(x y) scale(s)", fill cloud (or cloud-back), stroke cloud-edge,
                  width 1.3/s, round joins

Day                                     Night (the NWS's night words)
Sunny          sun(9,9,1)               Clear          moon(9,9,1.15)
Mostly sunny   sun(8,8,.9)              Mostly clear   moon(8,8,1)
               + cloud(7.1,8.2,.62)                    + cloud(7.1,8.2,.62)
Partly sunny   sun(7,7,.8)              Partly cloudy  moon(7,7,.9)
               + cloud(2.2,3.95,.9)                    + cloud(2.2,3.95,.9)
Mostly cloudy  sun(13.2,5,.78, no rays) Mostly cloudy  moon(13.6,5,.72)
               + cloud(-2.05,.5,1.14)                  + cloud(-2.05,.5,1.14)
Cloudy         cloud(3.2,-3.05,.85, cloud-back) + cloud(-1.95,1.05,1.1), day and night

Snow   six arms M9 9V1.6M6.9 3.1 9 5.2 11.1 3.1, each turned 0, 60 ... 300 degrees about 9,9;
       stroke cyan-dim, width 1.5, round caps and joins
Mixed  the snowflake in <g transform="translate(0.38 0.38) scale(0.68)"> at width 2, and the drop
       M13.6 8.6c1.9 2.6 2.8 4.1 2.8 5.4a2.8 2.8 0 0 1-5.6 0c0-1.3.9-2.8 2.8-5.4Z, fill rain
Rain   the page's drop, M9 2c3 4.2 4.5 6.6 4.5 8.6a4.5 4.5 0 0 1-9 0C4.5 8.6 6 6.2 9 2Z, fill rain
```

**Words and thresholds:** the share of the sky covered, as the NWS words it: up to 12.5% sunny (clear at night), to 37.5% mostly sunny (mostly clear), to 62.5% partly sunny (partly cloudy), to 87.5% mostly cloudy, above that cloudy. A part is wet at 0.02 in or more of the forecasts' middle precipitation, the rule the cards already use for a day.

**The chart's row of icons** (`src/lib/meteogramLayout.ts`): icons 19 units on a wide chart, 13 on a narrow one (under 520 wide); the chart below the panel titles moves down by the icon size less 12 units, and the row's top sits at y 15. Each day's icon is centered on its daylight and each night's on its night, by `xAt`; a split is two icons with a slash 0.5 of an icon wide between them. Laid out left to right, a group that would come within 0.35 of an icon of the one before slides right just enough, and the row slides back if it runs past the plot's right edge.

## Done when

- [ ] No card shows a sun unless the sources' median says sunny, mostly sunny or partly sunny, or a camp of them does on a split day.
- [ ] A dry day's card says which of the five it is, or that the forecasts split and between what, on both sno-park pages, at phone, iPad and desktop widths.
- [ ] Every refresh logs each source's sky, and every day is scored against GOES-18.
- [ ] `npm run verify` and `npx playwright test` pass.

## Log

- 2026-12-21: Written (session 2026-12-21-01) with the NWS forecast as the only source. Checked that day: the NWS gridpoint response holds `skyCover` and `weather`; GFS, HRRR, IFS and AIFS all publish cloud cover; the NWS's five sky words and their eighths.
- 2026-12-21: Peter: take the models' view too, and asked whether averaging with the most reliable source as a tie breaker is right. Rewritten: five sources, the median with a split shown by camps, scored against GOES-18 (found on AWS that day), the satellite step's cloudy Sentinel-2 passes logged as a referee (Peter's idea; 42 passes in 92 days, all near 11:15 Pacific). Peter asked for a short split, icons with a slash, not a sentence.
- 2026-12-21: Stage A's four variants made in `mockups/sky/` (open `index.html`) on the live page's refresh of that morning and the sky from the same model runs (`build.py` fetches it as stage B will, by byte range). Each page switches the sno-park, the split rule (one or two forecasts each side) and the split shown with or without words; a hover or tap lists every forecast. Checked at phone, iPad and desktop widths, light and dark. Found: Tuesday's split is low cloud, not thin high cloud (GFS, IFS and AIFS put 83 to 100% low cloud over both sno-parks, HRRR 0 to 1%), so the case for stage F's layers is weaker than the plan guessed; and Marble Mountain has no day under 0.02 in this week, so variant 1 shows it no sky at all. The cloud icons use three proposed tokens (`cloud`, `cloud-back`, `cloud-edge`).
- 2026-12-21: Peter: 1 and 3 are both interesting; a split needs no words, only the two icons; and asked why "Weather on the mountain" has no icons. The split's words are gone from the mockups and decision 5. Variant 5 added: the sky on a copy of the live section (`capture.mjs` copies it at three widths), beside each level, on the chart's days and in the each-forecast table. Found: the three global models put the summit, the Bivouac and Marble Mountain in one cell, so the levels' skies differ only where HRRR and the NWS differ.
- 2026-12-21: Peter: use variant 3 for the cards; at least two icons a day in "Weather on the mountain" (day and night, or morning, afternoon and night); both sections on one page; and asked why a wet day showed only cloud. It was a slip: variants 3 and 5 had dropped decision 8 (a wet day shows what falls). Variant 6 is the combined page: a cloud with snow, rain or both for a wet part, the sky with a sun or a moon for a dry one, in the NWS's night words at night (clear, mostly clear, partly cloudy); the chart's icons in a row over the days, the chart moved down a few units to fit them; a level's card shows today's parts. Wet or dry on the chart follows its snow bars (the five forecasts' middle precipitation for the day or night); the mockup splits a day into morning and afternoon by the NWS's hourly precipitation. Three icons a day do not fit a phone's chart, so a narrow chart keeps day and night. Found: Monday night Dec 21 is a second split (HRRR 19%, the NWS 41%, GFS 94%).
- 2026-12-21: Peter on variant 6: one icon, not two, on each level's card (it sums up the next 24 hours: what falls if any of it is wet, otherwise the day's sky); the snowflakes were too small to see; the chart's key line for the sky goes. The wet icons are now a smaller cloud over two large flakes, two drops, or a flake and a drop, legible at 16 px. Otherwise looking ok.
- 2026-12-21: Peter: two icons a day (day and night) is fine for now; and just the snowflake when it is snowing, since everyone knows it is cloudy then. A wet part now shows the 7-day chip's own icon, the snowflake, the raindrop or both, with no cloud; the mixed icon is drawn bigger so both halves read at 16 px (proposed for the chip too). A wet card's chip drops its icon, since the line under the weekday carries it. The three-icons switch is gone from variant 6.
- 2026-12-21: Peter: the snowflake looked like an asterisk, fine small but not alone. Four snowflakes drawn and compared at 16 to 64 px; the one with a V near the tip of each arm reads as a snowflake at every size, and is now the snow icon, and the flake in the mixed icon (set on a diagonal with the drop so both are larger). Both proposed for the 7-day chip too.
- 2026-12-21: Peter: "ok that works". The look is settled on variant 6 (ADR-0034). Stage A's last box waits on the split rule.
- 2026-12-21: Peter: remove the mockups from the commit and the disk. `mockups/sky/` deleted (never committed); the icon drawings, colors, thresholds and the chart's measurements are kept in this plan's appendix, which is what stage D needs from them. The data script's byte range reads are stage B's to build properly.
- 2026-12-21: Peter: one forecast on each side makes a split (decision 4). Stage A ticked, with `npm run verify` passing; the plan is In progress. Next is stage B, the sky log.
