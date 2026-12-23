# 17: NOAA's model files from AWS, not NOMADS

**Status:** In progress
**Blocked by:** Three refreshes on AWS, before stage C. Goes before or after any other change to `forecast.py`'s fetchers (13's stage D, 08's refactor), not alongside one.
**Lands in:** `pipeline/` (`forecast.py`'s GFS and HRRR fetchers, a new module, their settings and tests), `docs/Data-sources.md`

## Problem and approach

A refresh takes 16 to 20 minutes, and about 11 of them are waiting. `forecast.py` asks NOAA's NOMADS server to cut our area out of 66 files (49 GFS hours, 17 HRRR hours), and NOMADS wants 10 seconds between requests and may block a caller that goes faster (R-0001).

NOAA keeps the same files on AWS, open to the public, with no account and no stated spacing (`docs/Data-sources.md`). There a file cannot be cut to an area, but each field in it can be fetched alone by its byte range. Plan 13's candidate step already does this every refresh, so most of the code exists.

The numbers on the page must not change. This plan changes where the bytes come from and nothing after that.

It takes over the GFS and HRRR part of plan 13's task D3. That task waits on weeks of scores because it changes numbers; this does not, so it need not wait.

## What it costs (measured 2026-12-22, the 06Z run)

|                    | NOMADS today         | AWS by byte range                                                               |
| ------------------ | -------------------- | ------------------------------------------------------------------------------- |
| Money              | none                 | none: no account, and GitHub is free for a public repo                          |
| Downloaded         | small cutouts        | about 2.5 GB: GFS 2,250 MB, HRRR about 280 MB                                   |
| Requests           | 66, 10 seconds apart | about 2,500 fields, or about half that with neighboring fields fetched together |
| Time for this part | about 11 minutes     | 3 to 6 minutes, estimated and not yet timed on a runner                         |

The whole files would be 29 GB, so they are never fetched whole.

**The data is the same.** One GFS hour and one HRRR hour, fetched both ways: the same 46 and 15 fields, none missing and none extra. At our places the largest differences were 0.0003 m in a GFS height, 0.005 m in HRRR's ground height, and 0.0001 degrees in a temperature. That is NOMADS repacking its cutouts. A value sitting exactly on a rounding edge could still show one step differently on the page.

**Two traps found while measuring:**

- `forecast.py`'s own reader gives wildly wrong GFS numbers from a whole file, with no error. GFS longitudes run from 0 to 360, and the reader's lookup breaks when they are folded to -180 to 180. Plan 13's reader (`candidate_grid.py`) gets it right.
- `forecast.py` works out every HRRR grid point's position again for each field and place. That is nothing on a cutout and slow on the whole country. `candidate_grid.py` works it out once.

## Decisions (proposed; approved when Peter says go)

1. **Read each field through plan 13's modules** (`candidate_index.py`, `candidate_web.py`, `candidate_grib.py`, `candidate_grid.py`), which are tested and checked in full, in place of `forecast.py`'s `prefetch`, `bilinear_many` and `idw4` for these two models. They get names without "candidate", since the page would now depend on them.
2. **No number moves beyond that repacking.** The formulas in `fetch_gfs` and `fetch_hrrr` stay as they are and are handed the same values.
3. **NOMADS goes, with no fallback.** Two routes to the same files means two to keep working. If AWS fails, the refresh does what it does today when a model fails: it goes on with the other sources, or keeps the live forecast.
4. **The candidate step stays separate.** It runs in a job of its own so it can fail without touching the page.

## Read first

- `pipeline/src/pipeline/forecast.py`: `fetch_gfs`, `fetch_hrrr`, `latest_gfs`, `latest_hrrr`, `prefetch`.
- `pipeline/src/pipeline/candidate_models.py` and the four modules above.
- `pipeline/tests/test_golden.py`: `test_the_fetchers_read_the_same_numbers` replays recorded NOMADS answers and needs new recordings. The rest replay the values after download and must not change by a byte.

## Tasks

### A. Prove it on a runner (must)

- [x] A script in `pipeline/scripts/` that fetches one run of both models both ways, keeping NOMADS's spacing, and prints the time, the megabytes, the largest difference in each field, and every number in `forecast.json` that differs. It reports progress as it goes, since the NOMADS half takes 11 minutes. Proved by a trial of `compare_noaa_routes.py` over the first 12 hours on 2026-12-22: none of 1,588 values in `forecast.json` differed.
- [x] Peter runs it once on GitHub, by hand, in a workflow of its own that publishes nothing (`compare-noaa-routes`, deleted with the script in stage B, since neither can run after the switch). If the AWS half is not at least 4 minutes faster there, or any number differs by more than its last shown digit, stop and tell him.

### B. The switch (must)

- [x] The new route's row in `docs/Data-sources.md`: the AWS row now also covers what the page shows, and its credit is checked against that.
- [ ] (Moved to stage C: it needs a gate patch.) The four modules renamed, with no change to `candidates.json`. Proved by their own tests.
- [x] GFS and HRRR read from AWS: every field in the list wanted must be in the index, and a missing one fails that model, naming the file. Tests on small saved GRIB messages, among them one from a 0 to 360 grid, which holds the first trap.
- [x] The latest complete run is found on AWS, not NOMADS. A run can reach the two at different times, so check when each run's last hour lands on AWS against the 12:52 and 22:52 UTC starts. Checked over Dec 20 to 22: GFS 06Z was complete at 10:10 and 18Z at 22:11, so the evening refresh has 40 minutes to spare; HRRR lands within 2 hours of its run.
- [x] The golden fetch test reads from AWS files made of the recorded cutouts (a new recording would be 250 MB), and gets the numbers the NOMADS route got. Every other golden unchanged by a byte.

### C. After it runs (must)

- [ ] `request_spacing.py`, the NOMADS settings, its row and the boxes in the mountains' configs removed, with the scripts that write them.
- [ ] The first three refreshes read: the time, the megabytes, and that no model is missing. `WATCH_AFTER_MINUTES` (ADR-0036) stays: 30 minutes still holds.
- [ ] R-0001 updated: NOMADS can no longer block the refresh, and AWS can be down.

## Left out on purpose

- **A cutout service or a copy of our own.** It would save the download, and add something to run.
- **ECMWF's files.** Already read by byte range, in about a minute.
- **New fields or finer models.** Those change numbers and stay in plan 13. Cloud cover is plan 15's.

## Done when

- [ ] A refresh reads GFS and HRRR from AWS, nothing asks NOMADS, and the forecast step takes under 8 minutes on three refreshes in a row.
- [ ] The page's numbers for one model run, worked out both ways, agree to the last digit shown, but for any rounding edge listed in the Log.

## Log

- 2026-12-22: Written at Peter's word, after he asked why a refresh takes so long and what the AWS files would cost. The costs, the match and the two traps above were measured that day (session 2026-12-22-01).
- 2026-12-22: Peter said to start with the timing test. The script and its workflow are written, and a trial over the first 12 hours matched. That trial ran on Peter's network, where the download is slow, so its times say nothing about GitHub's machines.
- 2026-12-22: The timing test ran on GitHub (run 51138049690, the 12Z run): AWS 3.1 minutes, 2.4 of them downloading, 1,327 requests and 2,156 MB; NOMADS 12.4 minutes. Two of 4,004 values in `forecast.json` differed, June Lake's HRRR precipitation for one day (0.64 against 0.65 in) and the high end of its range, which is the same number. That is the rounding edge "Done when" allows.
- 2026-12-22: Stage B built (ADR-0037). The new fetchers and the old ones, run side by side on three GFS hours and two HRRR hours of the 18Z run, agreed to 0.0006 and 0.005 (a height in m). The module renames moved to stage C.
