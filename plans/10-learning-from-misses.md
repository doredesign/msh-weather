# 10. Learning from our misses

**Status:** In progress
**Blocked by:** Plan 09 stage A (the estimate log) running. The scorecard can be built on a week of log; a retune waits for the amounts of data under "When a retune is allowed".
**Lands in:** `pipeline/` (the scorecard), `.github/workflows/refresh.yml`, `docs/hub/`
**Last touched:** 2026-12-17, the station reading's time measured and Peter's measurements scored at their hour (session 2026-12-17-03).

## Problem and approach

Every number the page shows comes from fixed rules: the fitted formula, the carry forward (plan 09), and the projection's three constants (new snow settles to 60%, 0.25 in of melt per degree above freezing, an inch of snow lost per inch of rain). Nothing measures how far off they are, so nothing tells us when or how to change them. Peter: we predicted x on day y, the real amount was z, so the math should move in way v. Track the misses and the inputs for a while before changing anything.

The approach: **log everything (plan 09 stage A), score the misses each refresh, and change the math only by hand, through a plan, once there is enough data, and only if the new math beats the old on days it was not fitted to.** Nothing adjusts itself. A rule that tuned itself would drift unseen, and one misread report would pull it off. The goldens also pin every number, so a change has to be deliberate.

### Three questions, each against its own "actual"

| Question                               | Our number                                                     | The actual                                                                               | What a pattern would change                                                                                                                              |
| -------------------------------------- | -------------------------------------------------------------- | ---------------------------------------------------------------------------------------- | -------------------------------------------------------------------------------------------------------------------------------------------------------- |
| 1. Was the formula right that day?     | The formula estimate on a report's date                        | The reported depth (plan 09)                                                             | The formula's coefficients, refit with new readings joining the 33 from 2013 to 2017, and its typical error                                              |
| 2. Did carrying a report forward work? | The previous report, carried forward to the next report's date | The next report                                                                          | A scale on the change added (Marble Mountain is at 2,700 ft, June Lake at 3,440 ft, so the sno-park may lose snow faster), and the 7 day and 6 in limits |
| 3. Was the 7-day projection right?     | A projection made on day y for day y + 1 to y + 7              | At each SNOTEL station, its measured depth on that day; at a sno-park, a report that day | The projection's three constants, and which weather model's snow to trust (with the forecast log, which already keeps model snow next to SNOTEL)         |

Question 3 is where most of the learning is. Six stations measure depth every day, so a month of winter gives hundreds of projection-and-reading pairs at each lead day. Questions 1 and 2 depend on people writing reports, maybe one or two a week.

### The real world: the data is messy

These rules are the plan's core. Without them a retune would learn the noise.

- **Reports are rounded.** "About 8 inches" means roughly 6 to 10; "a foot" means roughly 9 to 15. Each report carries a rounding range by how it was written (`REPORT_ROUNDING` in settings). The scorecard counts a miss inside it as a hit, and no retune chases differences smaller than it.
- **Report dates are rough.** The Institute's report of Dec 10 says "about a foot" while the formula said 2.3 in that day and 12.8 the next. Its date may be when the page was edited, not when anyone looked. A pair is marked **timing unsure** when the formula changed more than the report's rounding range across the report's date and the day before. Those pairs show in the scorecard but are left out of fitting.
- **One report, many refreshes.** The same line is seen on every refresh until it changes. It makes one pair, by source and date, not one per refresh.
- **A report may echo a station.** The Forest Service page points readers to the June Lake station, so its number may partly come from that station (unverified, Q-0020). If so, comparing it with a formula built on June Lake is circular. Until Q-0020 is answered, Peter's call is to assume it is measured (2026-12-16), so its pairs count. The scorecard still flags a source whose reports sit within rounding of June Lake's reading more than `ECHO_SHARE` of the time, as a warning to bring to Peter before any retune leans on that source, not a reason to drop the pairs.
- **Stations glitch, and their records get corrected.** Depth sensors spike, drop to zero for an hour, or read high under a drift, and NRCS revises readings after quality checks. The "actual" for question 3 is the daily midnight reading fetched fresh at scoring time (so it is the corrected one), and a reading that jumps more than `STATION_SPIKE_IN` and back within a day is dropped as a glitch.
- **Gaps.** A failed refresh, a station that didn't report, a formula that used fallback stations. Each pair records which formula was used, and the scorecard groups by it; missing pairs are counted, not filled.
- **Seasons differ.** Early snow on bare ground, midwinter, spring melt. The scorecard splits misses by month and by depth band, so a retune can see a rule that works in January and fails in April.

### The scorecard

`msh-score` runs in each refresh after `msh-log` and writes `state/scorecard.json` (kept in the state, not on the page). For each question, and for each sno-park, station, formula, month, depth band and lead day where it applies:

- how many pairs, and how many were left out (timing unsure, glitch) and why, and any source flagged as echoing a station;
- the bias (do we run high or low, on average);
- the typical miss and the worst miss, with its date, so a session can look at that day;
- for question 3, the same for each weather model's snow, from the forecast log.

It changes no number the page shows. A session reads it once Peter downloads the state (`pipeline/README.md` gives the command).

### When a retune is allowed

A retune is its own plan. It changes a number the page shows, so it remakes the goldens from a fresh recorded run. It may start only when:

- **Projection constants:** at least 30 days of winter refreshes, with at least 100 usable pairs at each lead day from 1 to 3.
- **The formula:** at least 15 usable report pairs (not timing unsure), across at least two depth bands. The formula was fitted on 33.
- **Carry forward:** at least 8 usable report-to-report pairs.

It may adopt new math only if, fitted on the older two thirds of the log and tested on the newest third (or one report left out at a time, for the formula), its typical miss beats the old math's by more than the reports' rounding, and its bias is no worse. The plan states the old and new numbers side by side.

## Decisions (proposed; approved when Peter says go)

1. **No self-adjusting math.** Changes go through a plan and a backtest, as above. The other way, a rule that tunes itself each refresh, was turned down for drift and for a bad report pulling it.
2. **The scorecard runs in every refresh,** so it is always current and a run that breaks it shows up the same day. The other way was a script run by hand now and then.
3. **The scorecard stays off the page for now.** A "how close we've been" line is honest and worth having, but only once the numbers mean something (task C, on Peter's word).
4. **The thresholds above are starting values** in `settings.py`, to be revisited at the first retune.

## Read first

- Plan 09, decision 6 (what the estimate log keeps) and decision 5 (the report log)
- `pipeline/src/pipeline/forecast.py`, `update_log` (the forecast log's shape)
- `pipeline/src/pipeline/update.py`, `project` (the three constants) and `park_estimate.py` (the formulas)
- `src/components/MoreSection.astro`, "Reported against estimated" (the 2013 to 2017 calibration chart)

## Tasks

**A. The scorecard (must)**

- [x] Settings: `REPORT_ROUNDING` by wording, `ECHO_SHARE`, `STATION_SPIKE_IN`, the depth bands, and the retune minimums. Proved by `pipeline/src/pipeline/score_settings.py` (in a module of its own: `settings.py` is at its length limit) and `tests/test_score_pairs.py`.
- [x] `score_pairs.py`: pure functions that make the pairs for each question from the logs and fresh station readings, applying every rule under "The data is messy", with a test for each rule (a rounded report counted as a hit, a timing unsure pair, one report seen across ten refreshes making one pair, an echoing source flagged, a spike dropped, a gap counted). Proved by `tests/test_score_pairs.py`, `test_score_inputs.py`, `test_score_projection.py` (split across `score_inputs.py`, `score_reports.py`, `score_pairs.py`, `score_projection.py` for the 300 line limit).
- [x] `scorecard.py`: bias, typical and worst miss by each grouping; tests on a small made-up log with known answers. Proved by `tests/test_scorecard.py`, and `tests/test_score.py` on the golden refresh.
- [x] `msh-score` step in `refresh.yml` after `msh-log`, writing `state/scorecard.json`, and the file in `STATE_FILES`. It never fails the refresh: on an error it keeps the old scorecard and the log says why.
      Built: the step (`continue-on-error`) and `DERIVED_STATE_FILES`, which downloads the scorecard when there and never requires it, so no seeding. The `msh-score` command lands with Peter's patch `/Users/peter/personal/msh-weather-gate-patches/10-11-score-and-parts-commands.patch`, which the commit applies.

**B. The record (must)**

- [x] A proposed ADR for decisions 1 to 4. ADR-0026, accepted (Peter said to do the plan); the build's own choices are ADR-0028, proposed.
- [x] `pipeline/README.md` gains a section on the scorecard, and how to read it after downloading the state. Proved by `pipeline/README.md`, "The scorecard".

**C. Optional, each on Peter's word**

- [ ] A "how close we've been" line in "How the estimate works", from the scorecard, once a retune minimum is met.

## Left out on purpose

- **The retunes themselves.** Each is a plan, once the minimums are met.
- **Machine learning or any model beyond refitting the same formulas and constants.** Too little data: a few reports a week and six stations.
- **Scoring the weather models' temperatures and wind.** The page's numbers that depend on them are the projection's, which question 3 covers; the rest is the models' business.

## Log

- 2026-12-16: Written after Peter asked how to learn from our misses, and noted the data is messy and the real world has to be taken into account (session 2026-12-16-01).
- 2026-12-16: Peter: assume the Forest Service's depth is measured until we know otherwise (Q-0020). An echo flag warns; it no longer drops pairs.
- 2026-12-16: Peter's first observation on site, kept in `mountains/mt-st-helens/observations.json` for the scorecard: 6 in measured at Marble Mountain Sno-Park at noon, and snow falling above about 2,200 ft while the page showed rain there. The page showed 11.0 in from the formula that day; a run at 5:42 PM gave 13.1 in by the formula and 8.5 in carried forward from the Forest Service's Dec 14 report. A measurement by us is the best check the scorecard will have, and the rain or snow call is a miss the plan does not yet score.
- 2026-12-17: Stages A and B built on Peter's word (session 2026-12-17-02): `msh-score` and its tests, the workflow step, ADR-0026 and ADR-0028, the README section. `npm run verify` passed. Waits on the command patch. Opened Q-0021 (is a daily station reading taken at midnight; assumed yes) and Q-0022 (whether Peter's own measurements can be timing unsure).
- 2026-12-17: Q-0021 answered by measurement: a daily station reading dated d is the depth at midnight ending d, so the scorecard's offset is 0 (it had assumed the other midnight). Q-0022 settled: Peter's measurements carry their hour, meet the formula at it, and are never timing unsure (session 2026-12-17-03).
