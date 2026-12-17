# 09. Reported depths, and how each estimate was worked out

**Status:** Done
**Blocked by:** Nothing.
**Lands in:** `pipeline/` (the estimate log, a new step that reads reported depths, the carry forward rule, `update.py`), `.github/workflows/refresh.yml`, `src/lib/`, `src/client/`, `src/components/`, `mockups/estimate-info/`, `e2e/`, `docs/Data-sources.md`, `docs/hub/`
**Last touched:** 2026-12-16, done (session 2026-12-16-02).

## Problem and approach

The estimate comes only from nearby SNOTEL stations by a formula fitted to 33 Forest Service readings from 2013 to 2017, give or take 7 to 8 in. Two people on the ground now write a depth at the sno-park into their pages, and the page ignores both numbers:

- **The Forest Service's Marble Mountain Sno-Park page** has a dated line: "12/14/2026: Marble Mountain Sno-Park is open for the season. There is currently about 8" of snow at Marble Mountain." Its Lone Butte page has no such line today, but has the same layout.
- **The Mount St. Helens Institute's conditions report** (already fetched for a note): "Last update: December 10, 2026 ... There is about a foot of snow at Marble Mtn Sno-Park."

On 2026-12-16 the estimate for Marble Mountain was 11.0 in. The formula said 12.6 in on Dec 14, the day the Forest Service said about 8. Carried forward by the formula's own change since then (12.6 down to 11.0, so 1.6 in less), the Forest Service's reading gives about 6 in today.

Peter asked for three things:

1. Read those reported depths.
2. When a report is recent and the snow has not changed much since, **use it** instead of the formula.
3. Each refresh, write down how the number was worked out (the sources and what they say, in brief), and show that behind an info mark next to the estimate wherever the page shows it.
4. Keep every refresh's inputs and outputs, so we can later measure how far off we were and improve the math on evidence (plan 10). This comes first, because a refresh not logged is lost for good.

### The rule

**The estimate is the newest usable reported depth, carried forward by how much the formula estimate changed since the report's date. When there is no usable report, it is the formula estimate as now.**

A report is usable when all of these hold:

- it is no older than `REPORT_MAX_AGE_DAYS` (start at 7);
- the formula estimate moved less than `REPORT_MAX_CHANGE_IN` (start at 6 in) either way between the report's date and now;
- the formula estimate can be worked out on both days.

This is how "nothing would have drastically changed it" becomes a formula. The stations are what see rain settle the snow and a storm pile it up. Small changes are added to the report, so a day of light melt doesn't throw the report away. A big storm or a rain-on-snow event fails the second test, and the formula takes over until someone reports again. In the example above, the Institute's Dec 10 report fails that test (the formula rose about 9 in after it), and the Forest Service's Dec 14 report passes (1.6 in down).

This stays inside "formulas, not guesses". The depth is read out of the text by a fixed pattern (numbers in inches or feet, plus a short fixed table of words: "a foot", "two feet", "a few inches" is refused). It is never read by Claude. A report the pattern can't read is skipped, and the run's log says so with the text it saw.

A senior engineer would keep the parts apart, and so does this plan:

- reading reports (fetch, pattern, a log of every report seen);
- the carry forward rule (one pure function, fully tested, no I/O);
- the blurb (structured data in `data.json`, worded by the page in `src/lib/`, as the satellite line already is).

The page never parses prose from the pipeline, and no number in the blurb comes from Claude.

### What the blurb says

The pipeline writes a `basis` object for each sno-park: which way the number was worked out, the reports it looked at (source, date, the depth read, the short phrase it was read from, a link, and why one was not used), the formula's value on the report's date and now, and the stations and depths the formula used. The page words it. For example, today at Marble Mountain:

> **About 6 in.** How this was worked out:
> Forest Service, Dec 14: "about 8" of snow" at the sno-park.
> Since then the SNOTEL stations nearby (June Lake, Pepper Creek) point to 1.6 in less.
> Not used: Mount St. Helens Institute, Dec 10, "about a foot". The snow changed too much since (the stations point to 9 in more).
> Give or take 8 in. Not a measurement.

With no usable report it names the stations, their latest depths and their times, and says the formula was fitted to Forest Service readings from 2013 to 2017.

## Decisions (proposed; approved when Peter says go)

1. **Carry forward, not blend.** The report is used as it is, moved only by the formula's change since. A weighted average of report and formula was the other way. Peter asked for the report to be used, and averaging would drag a fresh reading toward a formula that is off by 7 in on a typical day.
2. **The newest usable report wins.** If two land on the same day, take their mean, and the blurb lists both.
3. **The give or take stays the formula's typical error** until a season of reports can measure a better one. A new, smaller number now would be a guess. Each new report checks the last one carried forward (the log keeps both), so a later change can fit a real figure.
4. **Everything downstream follows the shown number:** the verdict, the header, the share image and the projection's starting point. The season chart's line stays the formula's history, with reported depths drawn as dots on it, so a jump between the line and today's number has a visible reason.
5. **A log of every reported depth, kept in the state** (`state/reported_depths.json`). The Forest Service page holds only its latest line, so without the log the history is lost. The log feeds the chart's dots and the later error check.
6. **An estimate log, added to by every refresh and kept for good** (`state/estimate_log.json`). The forecast log already keeps each day's model snow next to SNOTEL; nothing keeps the estimate, its inputs or the 7-day projection, which each refresh overwrites. A new step, `msh-log`, reads the run's `data.json` and appends one entry: for each sno-park, the station depths used and their times, the formula's method, number and typical error, the reports looked at and whether each was used (once stage D lands), the number shown and its verdict, and the projection day by day with the middle forecast's snow, rain and mean temperature behind each day and the projection range; for each station, its latest depth and time and its projection. No season history (that is in the stations' own records). About 5 KB a refresh, a few MB a year. It reads `data.json`, so `update.py` and the goldens are untouched by this stage. `msh-check` refuses a log shorter than the one downloaded, as it does for the forecast log.
7. **Its own pipeline step, `msh-reports`, in the data job.** It runs before `msh-update`, needs only beautifulsoup4 (already in the default group), and makes no Claude call. The notes step keeps doing only notes.
8. **The info mark is new to the page,** so it starts as mockups. The only hover box now is the chart readout (`src/client/tooltip.ts`). The mark's panel reuses that box's look, so the page keeps one style for "more about this number". On a phone it opens on tap and closes on a second tap, Escape or a tap outside.

## Read first

- `pipeline/src/pipeline/park_estimate.py`, `update.py` (where `now`, `series`, `verdict` and the projection are set), `notes.py` and `scrape.py` (fetching and the Institute's text window)
- `pipeline/README.md`, The golden tests
- `src/lib/seasonView.ts` (`parkReadout`), `src/client/headerView.ts`, `src/components/SnowDepthSection.astro`, `ParksSection.astro`, `MoreSection.astro` ("How the estimate works"), `src/lib/pageText.ts`
- ADR-0007, ADR-0016 (state in R2), ADR-0018

## Tasks

**A. The estimate log (must, first)**

- [x] `estimate_log.py` and the `msh-log` step: one entry per refresh, keyed by the refresh time, from `data.json` as described in decision 6. A rerun of the same refresh replaces its entry rather than adding a second. Tests on the saved golden `data.json`. Proved by pipeline/tests/test_estimate_log.py.
- [x] `msh-check` refuses an estimate log with fewer entries than the one downloaded. Proved by pipeline/tests/test_check.py.
- [x] `refresh.yml`: `msh-log` after `msh-update` in the data job, and `estimate_log.json` in `STATE_FILES`. Proved by src/lib/workflowFiles.test.ts (parses); runs once Peter applies the `pyproject.toml` patch.
- [x] Seed command for the empty log in `docs/One-time-setup.md`, for Peter to run before the first refresh with this workflow. Section 7 of `docs/One-time-setup.md`, with the reported depths log.

**B. Reading reported depths (must)**

- [x] Rows in `docs/Data-sources.md` updated before any fetch: the Forest Service row adds reading the dated depth line on both sno-park pages; the Institute row adds reading the depth by a fixed pattern. Done before `reports.py` was written.
- [x] Settings: both Forest Service sno-park URLs, `REPORT_MAX_AGE_DAYS`, `REPORT_MAX_CHANGE_IN`, the word table, the phrase length limit. In `pipeline/src/pipeline/report_settings.py`.
- [x] `reported_depth.py`: pure functions from page text to `(source, park, date, depth_in, phrase)` or a reason it could not read one. Tests on saved copies of today's two pages, plus wordings: `8"`, `8 inches`, `about a foot`, `1 to 2 feet` (refused: a range), no depth, no date, a date in the future. Proved by pipeline/tests/test_reported_depth.py.
- [x] The phrase kept is checked against a fixed shape (length, plain characters, no markup) before it is stored, as `note_check.py` does for notes. Proved by pipeline/tests/test_report_check.py.
- [x] `msh-reports` step: fetch the three pages with the site's User-Agent, add new reports to `state/reported_depths.json` (one entry per source and date), and keep the log in date order. Proved by pipeline/tests/test_reports.py.

**C. The info mark, shown first (must)**

- [x] 3 variants in `mockups/estimate-info/` (with an `index.html` table) of the mark and its panel in the header readout, the snow depth section and the sno-parks line, on today's real example, at phone, iPad and desktop widths. Peter picks one. Peter picked variant 3, the give or take chip (ADR-0025).

**D. The rule and the page (must)**

- [x] `park_depth.py`: `carry_forward(formula_series, formula_now, reports, today) -> (depth, basis)`, pure, with a table of tests: no reports; a fresh report with a small change; too old; too big a rise; too big a drop; formula missing on the report's day; two reports, newest wins; two on one day. Proved by pipeline/tests/test_park_depth.py.
- [x] `update.py` reads `--reports`, uses `carry_forward` for `now`, verdict and projection start, and writes `basis` and `reports` for each sno-park; its header lists the edit. `msh-log` adds the reports and the decision to its entry. The goldens gain the new fields and every other byte stays the same, proved by a test that drops them and compares (`tests/test_golden.py`). Proved by pipeline/tests/test_golden.py (the new fields dropped, every byte of the golden; a usable report takes over the number, verdict and projection) and test_estimate_log.py (`basis` copied).
- [x] `refresh.yml`: `msh-reports` in the data job, and the new state file in the state and publish jobs. Proved by src/lib/workflowFiles.test.ts; the state and publish jobs take it through `STATE_FILES`.
- [x] `src/lib/`: the `basis` shape in `dataShapes.ts`, and the blurb's wording as a pure function with tests for each way the number was worked out. Proved by src/lib/estimateBasis.test.ts.
- [x] The picked info mark at each place the estimate shows, on both sno-park pages, keyboard and screen reader usable. The give or take chip (ADR-0025). Proved by e2e/estimateMark.spec.ts at all three widths, and src/lib/estimateBasis.test.ts, panelPlacement.test.ts.
- [x] Reported depths as dots on the season chart, with a key entry, and in its readout box. Built as rings (ADR-0024). Proved by src/lib/charts.test.ts and seasonTip.test.ts; the look waits on Peter's OK of the screenshots before its browser test.
- [x] "How the estimate works" gains a short paragraph on reported depths. In `src/components/MoreSection.astro`.
- [x] Browser tests: a fixture with a usable report shows its number and blurb; one with an old report shows the formula and says why; the mark opens and closes by tap, click and keyboard. Proved by e2e/estimateMark.spec.ts (21 tests across phone, iPad and desktop).
- [x] Vocabulary in `docs/hub/README.md`: **Estimate** covers both ways; a new **reported depth** entry. A proposed ADR for the rule and decisions 1 to 7. ADR-0023 (accepted: Peter approved the plan) and ADR-0024 (proposed: the details).

**E. Should, not must**

- [x] `msh-check` warns when a report was read and refused for size (a gap between report and formula of more than twice the typical error), so a misread pattern shows up in the run log. Proved by pipeline/tests/test_report_gap.py and test_check.py.

## Left out on purpose

- **Scoring the misses and retuning the math.** Plan 10 reads the logs this plan starts; each retune is a plan of its own after that.
- **Plow and grooming reports.** The plow contractor publishes nothing. The groomers (Mt. St. Helens Trac Riders) report to State Parks, whose page the notes step already summarizes.
- **WTA trip reports.** Many mention depth at Marble Mountain, but their terms are unread. They need a row in `docs/Data-sources.md` first.
- **Reading depth from the State Parks pages.** They carry grooming, not depth.

## One-time setup (Peter runs)

- [x] Seed the two empty logs (`estimate_log.json` with stage A, `reported_depths.json` with stage D) in the bucket before the first refresh with each new workflow, since the state job refuses a missing file. The exact commands go in `docs/One-time-setup.md`. Peter seeded both and pushed the workflow, 2026-12-16.

## Log

- 2026-12-16: Written after checking what the Forest Service, the Institute, State Parks, the groomers and the plow contract publish (session 2026-12-16-01).
- 2026-12-16: Added the estimate log as stage A, ahead of everything else, so plan 10 can measure the misses (Peter). Stages re-lettered.
- 2026-12-16: Built everything that does not wait on Peter (session 2026-12-16-02): stages A, B and E, the rule, `update.py`, the workflow, the page's wording of `basis`, reported depths as rings on the season chart, and three info mark mockups (`mockups/estimate-info/`). Waiting on Peter: the `pyproject.toml` patch for the two new commands, seeding the two state files before the workflow is pushed, the info mark pick, and an OK of the rings. Then: the info mark in the three places on both pages, and the browser tests.
- 2026-12-16: Peter picked variant 3, the give or take chip, and asked for one way of writing inches across the page (ADR-0025, the Vocabulary). The panel no longer quotes a source's words; it gives the number read and links the source, and a change reads "up 9 in" or "down 1.6 in". Building the chip into the page.
- 2026-12-16: The chip is in the page: beside the verdict in the header, as the "give or take" in the snow depth intro, and on the sno-parks line, on both pages; a popover on iPad and desktop, the More menu's sheet on phones; nothing shows until the data carries `basis`. Numbers and "in" no longer split across lines in the panel. Not ticked until Peter OKs the screenshots and its browser tests are written. Found, not fixed: the header's focus ring is a low-contrast teal on the dark sky (the season pills too), and in dark mode the sheets dim the page lighter instead of darker (the More sheet too).
- 2026-12-16: Peter OKed the chip and the rings. Browser tests for both written (`e2e/estimateMark.spec.ts`); every box ticked, plan done. Left for later, found in passing: the header's focus ring contrast and the dark mode sheet backdrop (session 2026-12-16-02).
- 2026-12-16: Fixed both bugs found in passing, with regression tests: the header's focus ring (one `--color-focus` token the headers set white) and the dark mode sheet backdrop (`--color-scrim`).
- 2026-12-16: Deployed. The info mark mockups are removed (Peter); they stay in git's history, last at commit 8c93fe5 (`git show 8c93fe5:mockups/estimate-info/index.html`).
