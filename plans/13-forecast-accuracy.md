# 13. A more accurate forecast: score each source against the stations, then fix what the scores show

**Status:** In progress
**Blocked by:** Stage D waits on the scores: about 30 days of refreshes for the temperature correction, about 6 weeks for the rest (`ready` in the sources' scorecard says when). Its bias correction (D2) also waits on Q-0025.
**Lands in:** `pipeline/` (a source log, new scorecard questions, later the forecast math), `.github/workflows/refresh.yml`, `docs/Data-sources.md`, `docs/hub/`. Nothing under `src/` until a number's meaning changes on the page.
**Last touched:** 2026-12-20, stage A widened on Peter's word and stages A and B built (session 2026-12-20-02, ADR-0029, ADR-0030).

## Problem and approach

The middle forecast is the median of five sources (GFS, ECMWF IFS, ECMWF AIFS, HRRR for the first 48 hours, and the NWS gridpoint forecast), each read off its own grid at the mountain's points. Peter asked: does research say which forecasts are more accurate in the western Cascades, how could we do better, are there other sources, and could measurements come into it?

### What the research says

Read on 2026-12-20 by three research passes; the sources are at the end. What a pass read in the paper itself and what it saw only in an abstract is marked there.

- **No study ranks these models on the south Washington Cascades.** The nearest evidence is western US mountain stations (SNOTEL) in the cool season. There, ECMWF was the most skillful global model for precipitation while running 9 to 12% dry, the 3 km models (HRRR) scored highest and were close to unbiased (0.95 to 1.03 of measured), and GFS had about the right season total but too few big days. Those ECMWF numbers are for its 9 km grid, not the 0.25 degree grid we read.
- **The proven gain is correcting each source against local measurements before combining them.** In a National Weather Service test at 335 stations, correcting each of five models for its recent bias cut the 1 to 2 day temperature miss from about 2.0 to 2.4 C to about 1.4 to 1.6 C. Weighting the sources by recent skill adds about 5% on top, and with little history weights that are fitted often lose to equal ones. So a plain median is a sound way to combine; the gain is in what goes into it.
- **Rain or snow is the hard call.** In California, measured against radars, the forecast snow level missed by about 1,100 ft on day 1 and 2,300 to 2,600 ft past day 6, about the same for every model, and the warmest storms came in higher than forecast. On a slope facing the storm the snow line sits a few hundred meters below the level in the free air upwind. The National Blend of Models calls snow by wet-bulb temperature (0.5 C), not air temperature.
- **The snow ratio we use runs high in the Cascades.** At 14 western mountain sites (Snoqualmie and Stevens Pass among them) the Kuchera method had a typical miss of 4.8 against 4.0 for a fixed 12 to 1 and 3.3 for a small regression on temperature and wind at two levels, and the Cascade sites have the lowest ratios of all. One caution from Utah: a better ratio alone did not improve snowfall there, because the old ratio's high bias had been hiding a dry bias in the precipitation.
- **The AI model is smooth.** ECMWF says AIFS "cannot and should not represent peak values" of rain forced by terrain. It is strongest on timing and pattern at days 4 to 6.
- **Our five sources are not five opinions.** The NWS gridpoint forecast starts from the National Blend of Models, which already contains GFS, HRRR, ECMWF and AIFS.

### What the page does today that this bears on

Read from `pipeline/src/pipeline/forecast.py`.

1. **Rain or snow is called by air temperature alone:** all snow at 0.5 C or colder, all rain at 2.5 C or warmer, from each source's temperature at the place's elevation on a 0.25 degree grid (about 28 km), with no humidity and no allowance for the slope. On 2026-12-16 Peter measured 6 in at Marble Mountain Sno-Park and saw snow falling above about 2,200 ft while the page showed rain. The stations agreed with him: at noon Pepper Creek (2,140 ft) read 32.5 F and June Lake (3,440 ft) 33.1 F, with depth rising at Swift Creek and Sheep Canyon (AWDB hourly readings, fetched 2026-12-20). What each source forecast for that hour is not known: the log does not keep it.
2. **Snow amounts use the Kuchera ratio,** held between 4 and 25.
3. **The global models are read at 0.25 degree,** a grid on which the mountain is a low rise. ECMWF has offered the same open data at 0.1 degree (about 9 km) since 2026-10-20.
4. **Nothing is checked against what happened.** The forecast log keeps each source's precipitation and snow for three days at the two sno-parks and the summit, where nothing measures them. Each refresh already works out seven days of highs, lows, precipitation, snow, snow share and freezing level per source at all six SNOTEL stations (`stations` in `forecast.json`), where instruments do measure, and the next refresh overwrites it.

### The approach

**Measure first, then change one thing at a time, in the order the scores and the research support, each change adopted only if it beats today's rule on days it was not fitted to** (plan 10's test). The research says what tends to be true across the West; six stations within 35 km of the summit can say what is true here, within a few weeks, at no cost.

| Stage                             | What it does                                                                         | Moves a number on the page? |
| --------------------------------- | ------------------------------------------------------------------------------------ | --------------------------- |
| A. Log (must, first)              | Keeps what every source said at each station and level, every refresh                | No                          |
| B. Score (must)                   | Each source, and the middle forecast, against the stations' measurements by lead day | No                          |
| D. Changes (each on B's evidence) | Rain or snow, bias correction, finer grids, the snow ratio                           | Yes, each remakes goldens   |

### What measurements exist, and what they can and cannot do

- **SNOTEL, hourly (already a source):** air temperature, precipitation total, water in the snow and depth at ten stations within 35 km, from 2,140 to 4,450 ft. The six in the config cover 2,140 to 4,440 ft, which brackets both sno-parks. About an hour behind. Limits: NRCS states its temperature sensors carry a known bias; the precipitation total steps in tenths of an inch, so it scores days, not hours; hourly depth has gaps.
- **The Salem weather balloon, twice a day (api.weather.gov, already a source):** a measured freezing level and the wind and temperature near 10,000 ft. It is 156 km away in the Willamette Valley, so it checks the free air, not the mountain.
- **Nothing measures the upper mountain.** No station on Mount St. Helens reports numbers above 4,450 ft. The summit forecast cannot be scored or corrected against the mountain itself. Its gains come from finer grids (D3) and the balloon check. Camp Muir on Rainier (10,110 ft) and Hood's ski area stations (to 7,300 ft) do reach api.weather.gov, but they are NWAC's stations (Q-0026).

How the measurements come in: as the truth for the scores (B), as the basis of each correction (D), and, for the first hours of the forecast, as the starting point for rain or snow (D1). What the stations read now, shown to the reader, is plan 14's stations section (`mockups/snotel-stations/`); this plan does not design it.

## Decisions (proposed; approved when Peter says go)

1. **Measure before changing anything.** The other way was to apply the research's fixes now (wet-bulb, a new ratio, 0.1 degree). Turned down: none of it was measured here, and two of the fixes pull against each other (the ratio and the precipitation bias).
2. **The truth is station measurements only.** NOAA's gridded analyses (RTMA, URMA, MRMS, SNODAS) are left out: their ground is 2,100 ft too low at the summit, and they are built from the same models and stations, so they would flatter HRRR and repeat SNOTEL.
3. **The NWS gridpoint forecast is the benchmark.** It is the professionals' blend, already corrected against measurements. If our middle forecast does not beat it at the stations, that is the first thing to know.
4. **Equal weights stay.** A source is dropped or added by a plan; no weights are fitted. Revisit only if a full winter of scores shows one source's typical miss, after correction, well behind the rest.
5. **New rules go in new modules under the full checks,** called from `forecast.py` at one place each. The forecast math in `forecast.py` changes only in stage D, each change with the goldens remade from a fresh recorded run. Stage D goes before or after plan 08's refactor of that file, not alongside it. Stage A gave `forecast.py` one new output and no new math: `--rows` writes each source's own steps, and without the flag every byte is as before.
6. **The log is one file per refresh, written once and never rewritten** (`state/source_log/<YYYY-MM>/<refresh time>.json`), so no file grows without end and no run can lose an earlier one. The first draft had one file a month that every run downloaded, added to and uploaded; a failed download would then have started the month over and overwritten it. About 250 KB a refresh, measured on 2026-12-20.
7. **No back-test on past winters** (Peter, 2026-12-20: not convinced it helps). The first draft had one as stage C. Against it: ECMWF's two models changed version on 2026-05-12, so their past winters would score models that no longer run; RRFS has no past winter; a correction is fitted on the last few weeks in any case; and HRRR's archive is whole-country fields, many gigabytes a winter. Open-Meteo's archive would make it light, but its free tier is for non-commercial use and the site credits a business. The one thing a back-test could add is more rain or snow days for D1; revisit only if the winter ends with too few of those in the log.

## Read first

- `pipeline/src/pipeline/forecast.py`: `model_point_series`, `snow_fraction`, `kuchera_ratio`, `summarize`, `combine`, `update_log`, and `finish` (the `stations` block)
- Plan 10 and ADR-0026 (the scorecard this extends, and its rule for adopting new math)
- `pipeline/README.md`, "The scorecard" and "The golden tests"
- `mountains/mt-st-helens/observations.json` (Peter's Dec 16 measurement)
- `docs/Data-sources.md` (a new source gets its row before any code fetches it)

## Tasks

**A. The source log (must, first: a refresh not logged is lost)**

Widened on 2026-12-20, before any of it was built (Peter): the log also keeps each source's own 3-hourly steps and the inputs the candidate rules of stage D need, so every candidate matures over the same weeks.

- [x] `msh-forecast --rows`: each source's own steps at every station and sno-park (temperature at the place's elevation, precipitation and snow since the step before, freezing level, snow ratio), as the day's numbers were summed from them. No formula changed. Proved by `pipeline/tests/test_forecast_rows.py`: the golden forecast and log are the same bytes with the flag, the rows are pinned as a golden of their own, and a day's precipitation is the sum of its rows.
- [x] `msh-source-log`: one file per refresh with, for each station and each sno-park, every source's seven days and the middle forecast's, and the rows; for each level, every source's periods and 3-hourly series; the candidate inputs; the balloon's flights. It changes no file the page reads. Proved by `pipeline/tests/test_source_log_entry.py` and `test_source_log.py`.
- [x] `msh-candidates`: the inputs no rule uses yet. Each current source's own 2 m temperature and dew point on its own ground (for the wet-bulb candidate), ECMWF IFS at 0.1 degree and RRFS at 3 km (for D3), read by byte range from NOAA's AWS copies and ECMWF's open data. Proved by `pipeline/tests/test_candidate_*.py` and a real run on 2026-12-20: all seven sets, 5 min 28 s, about 560 MB.
- [x] The Salem balloon's freezing level, each flight of the last 48 hours, from api.weather.gov's `FZL` products for `SLE`. The `RADAT` code was read in its definition (Aviation Weather Services, AC 00-45E, section 3) and its heights checked against 14 soundings. Proved by `pipeline/tests/test_balloon.py`.
      Not built: the balloon's readings near 700 hPa (the `MAN` product). Stage B scores the freezing level only, and nothing yet would read them.
- [x] The workflow: a `sources` job after `data`, beside the satellite and share jobs (candidate inputs, the log, the scores), the recent months downloaded for the scores, and this run's one new file uploaded last. Every step of it may fail alone; nothing the page reads waits on it. Proved by `.github/workflows/refresh.yml` parsing with the jobs and steps in place; its first real run is Peter's to watch.
- ~~The workflow: download and upload the month's file with the state, started empty on the first run of a month.~~
  Replaced by the write-once file per refresh (decision 6): nothing is downloaded to log, so nothing can be started over.
- ~~`check.py`: refuse a month's file with fewer refreshes than the one downloaded, as for the other logs.~~
  Not needed: no run rewrites a file of the log.

**B. The scores (must)**

Built as a step and a scorecard of their own (`msh-source-score`, `state/source_scorecard.json`), not as new questions in `msh-score`: that step fetches nothing, and this one has to.

- [x] The hourly readings (temperature, precipitation total, water in the snow) for the six stations from AWDB at scoring time, so they are NRCS's corrected ones, over the days the log covers, a month a request. One fetch function, in one home: `pipeline/src/pipeline/station_readings.py`, made by plan 14 and called here. Depth is not scored hourly: on 2026-12-20 June Lake had sent 204 of 360 hours and Surprise Lakes' depth read 32, 84, 7 across two days while its water kept rising (the stations session's check). Proved by `pipeline/tests/test_source_score.py`.
- [x] The questions, each by source, station, lead day 1 to 7 and month, with the middle forecast scored as a source (the NWS forecast is one of the five). Proved by `pipeline/tests/test_source_pairs.py` and `test_source_scorecard.py`:
  - highs and lows against the highest and lowest hourly reading of the day (from the refresh's hour, on the day it ran);
  - a day's precipitation against the rise in the station's total;
  - rain or snow, on station days with at least 0.3 in measured: the source's snow share against the measured one (the rise in water in the snow over the rise in precipitation), for the five sources. Peter's own observations are listed beside what each source said that day (`test_source_observations.py`).
- [x] Each source's freezing level at the summit against the balloon's, for the flights where the balloon found one crossing. Proved by `pipeline/tests/test_source_freezing.py`.
- [x] Rules for messy readings, tested one by one: a temperature spike, hours missing, a precipitation total that steps down, a day with too few hours, a reading missing at either end of the day, water in the snow that jumps. The real readings changed one rule: the hourly precipitation total dips by 0.1 in about once a day at every station, so a dip of up to 0.3 in counts as none and only a larger fall leaves the day out. Proved by `pipeline/tests/test_source_truth.py`.
- [x] The minimums before stage D may start, as the scorecard's `ready` block: 30 days of refreshes with 100 usable pairs at each lead day from 1 to 3 for temperature and precipitation (counted on the middle forecast, since HRRR never reaches day 3); 15 wet station days with both mostly rain and mostly snow days among them. Proved by `pipeline/tests/test_source_scorecard.py`.
- [x] `pipeline/README.md`: "The source log and the sources' scorecard".

**C. Past winters (dropped, decision 7)**

- ~~A script run by hand on this Mac: GFS, HRRR and ECMWF from their public AWS copies for one or two past winters, scored by B's own functions against AWDB's history.~~
  Dropped before any work (Peter, 2026-12-20); decision 7 says why and what would bring it back.

**D. Changes, each its own golden remake, in this order unless B's scores say otherwise**

- [ ] D1. Rain or snow. Candidates, run on the log beside today's rule before any is adopted: wet-bulb in place of air temperature (needs humidity added to each source's request; that ECMWF's open data has it on these levels is unverified); a fixed drop for the slope; and, for the first 12 hours, the stations' own temperatures above and below the sno-park. The snow level then shows a range sized by our own measured miss, not the spread of the sources alone.
- [ ] D2. Bias correction at the base level and the sno-parks, temperature first, then precipitation as a capped ratio over about 40 days (subtracting a bias fails for precipitation). Whether the correction updates itself each refresh is Q-0025. The summit and mid-mountain are not corrected: nothing measures them.
- [ ] D3. Finer and faster inputs: ECMWF IFS at 0.1 degree in place of 0.25 (same license and portal; ready about 2 hours later, still 3 hours before each refresh starts); GFS and HRRR from NOAA's AWS copies by byte range (the same files; ends the 15 minute wait on NOMADS); RRFS at 3 km for hours 48 to 84, where no 3 km source reaches today, and because HRRR is frozen. Each new route gets its row in `docs/Data-sources.md` first.
- [ ] D4. The snow ratio: the published two-level regression in place of Kuchera, adopted only together with D2's precipitation correction and only if snowfall at the stations scores better with both.
- [ ] D5. Should: the National Blend's own percentiles for the range of snowfall and snow level, if B shows the NWS forecast leading.

## Left out on purpose

- **Fitted weights, and machine learning of our own.** Too little history, and about 5% at best.
- **Sources already inside the National Blend, or heavy to fetch:** the Canadian models, DWD's ICON, NOAA's AI model, raw ensemble members.
- **Sources whose terms rule them out:** Synoptic (internal use only on its free tier), nwac.us, the University of Wyoming's soundings (robots.txt), aircraft soundings, CW3E (research only), the University of Washington's WRF (pictures only, no terms; asking is possible).
- **Open-Meteo as a live source:** the originals are open, and it adds the non-commercial question.
- **RAWS wind:** the nearest are at 2,100 to 2,700 ft and say little about the summit.
- **A stations section on the page:** plan 14.

## Sources

Read 2026-12-20. "Abstract" means only the abstract was read.

- Western SNOTEL precipitation by model: Caron and Steenburgh 2020, https://www.inscc.utah.edu/~steenburgh/cstar/papers/WAF-S-19-00225.pdf ; Gowan, Steenburgh and Schwartz 2018, https://repository.library.noaa.gov/view/noaa/48401/noaa_48401_DS1.pdf
- Bias correction and weights: Veenhuis 2015, https://www.weather.gov/media/mdl/Veenhuis_Presentation2015.pdf ; the National Blend's weighting and precipitation notes, https://vlab.noaa.gov/documents/6609493/50344717/Weighting_v5_0.pdf and https://vlab.noaa.gov/documents/6609493/50324694/Blend_Precip_QMD_v5_0_Configuration_and_Technical_Details.pdf ; Cheng and Steenburgh 2006 (abstract), https://ams.confex.com/ams/SantaFe2006/webprogram/Paper114293.html ; McCollor and Stull 2008 (abstract), doi:10.1175/2007WAF2006107.1 ; Woodcock and Engel 2005 (as described by others), doi:10.1175/waf-831.1
- Snow level: Henn et al. 2020, https://cw3e.ucsd.edu/cw3e-publication-notice-skill-of-rain-snow-level-forecasts-for-landfalling-atmospheric-rivers-a-multi-model-model-assessment-using-californias-network-of-vertically-profiling-radars/ ; Minder, Durran and Roe 2011, https://earthweb.ess.washington.edu/roe/GerardWeb/Publications_files/Minder_etal_MountainSnowJAS11.pdf ; the National Blend's winter notes, https://vlab.noaa.gov/documents/6609493/53955459/Blend_Winter_v5_1_Configuration_and_Technical_Details.pdf
- Snow ratio: Veals et al. 2025, https://repository.library.noaa.gov/view/noaa/71982 ; Pletcher et al. 2024 (abstract), https://repository.library.noaa.gov/view/noaa/67862
- AIFS's known limits: https://confluence.ecmwf.int/x/pLadHQ
- ECMWF 0.1 degree open data: https://confluence.ecmwf.int/spaces/DAC/pages/738041087/ECMWF+open+data+what+s+new+at+0.1%C2%B0
- RRFS in, NAM and HREF out (2026-11-03): https://www.weather.gov/media/notification/pdf_2026/scn26-048_Updated_RRFS_and_REFS_Implementation.aaf.pdf
- NOAA's AWS copies: https://registry.opendata.aws/noaa-gfs-bdp-pds/ , https://registry.opendata.aws/noaa-hrrr-pds/ , https://registry.opendata.aws/noaa-rrfs/ , https://registry.opendata.aws/noaa-nbm/ , https://registry.opendata.aws/ecmwf-forecasts/
- Open-Meteo's terms: https://open-meteo.com/en/terms , https://open-meteo.com/en/pricing
- SNOTEL hourly readings and NRCS's note on the temperature sensors: https://wcc.sc.egov.usda.gov/awdbRestApi/v3/api-docs , https://nrcs-prod.azureedge.us/resources/guides-and-instructions/air-temperature-bias-correction
- NOAA's rule for stations it passes on from others: https://madis.ncep.noaa.gov/madis_restrictions.shtml

## Log

- 2026-12-20: Written after Peter asked how the forecast could be improved: which sources are more accurate in the western Cascades, what other sources exist, and whether measurements could come in (session 2026-12-20-02). Opened Q-0025 and Q-0026, and R-0008.
- 2026-12-20: Stage C (a back-test on past winters) dropped on Peter's word that he was not convinced it helps; decision 7 now records it. Stages A, B and D keep their letters, since Q-0025, R-0008 and `plans/README.md` name them.
- 2026-12-20: Peter asked how long stages A and B must run before stage D (about 30 days for the temperature correction, about 6 weeks for the rest), had stage A widened to log the 3-hourly rows and the candidate inputs, and said to build A and B (ADR-0029). Built the same day (session 2026-12-20-02; the build's own choices are ADR-0030, proposed). The pipeline's checks pass with Peter's gate patch `/Users/peter/personal/msh-weather-gate-patches/13-source-log-commands.patch` applied (three commands, and pygrib allowed in `candidate_grib.py`); without it `npm run verify` stops at that one lint finding. A real run end to end on the golden refresh with the day's candidate inputs, balloon flights and station readings wrote a 245 KB log file and a scorecard. Not yet run on GitHub.
- 2026-12-22: Plan 17 takes over the part of D3 that reads GFS and HRRR from NOAA's AWS copies. It changes no number, so it need not wait on the scores. The rest of D3 stays here.
