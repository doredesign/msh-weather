# 11. One data contract, published in parts

**Status:** In progress
**Blocked by:** Nothing. Stage G's last task waits on Peter's one-time email setup below and a deploy.
**Lands in:** `pipeline/` (a new `msh-parts` step, `check.py`, a new `contract_check.py`, `forecast.py`'s Bivouac reader), `.github/workflows/refresh.yml`, `src/lib/` (the contract, `dataShapes.ts`, `dataRoute.ts`, the refresh watch), `schemas/` (new: the exported JSON Schema), `src/client/`, `src/components/`, `src/worker.ts` and `wrangler.jsonc` (the watch's cron and the email binding), `mockups/freshness/`, `e2e/`, `docs/One-time-setup.md`, `docs/hub/`
**Last touched:** 2026-12-17, the workflow's parts step, stage B and C, and stage E and F on layout 4 (session 2026-12-17-03).

## Problem and approach

On 2026-12-17 the live page showed "Couldn't load this run's data" for everyone. The Forest Service's Bivouac page lost its conditions line, the refresh wrote `conditions: null`, and the page, whose types said that field was always text, crashed on it (R-0006). The fix taught the page about that one null. Peter: that is the page coping with bad data, and the next surprise will break it again; the producer should only ever produce known shapes, and the page should handle all of them. And when part of a refresh fails, the rest should still go out, with the page saying, out of the way, which parts are from when.

The root cause is that the shape of `data.json` and `forecast.json` is written down twice and checked nowhere. `update.py` and `forecast.py` build loose dictionaries; `src/lib/dataShapes.ts` holds the page's guess at them; the page's fetch check looks only at the top-level fields. Reading `forecast.py` while writing this plan found a second mismatch of the same kind waiting to happen: the Bivouac's `badge` is null when the Forest Service's page has no status, and the page's type says it is always text. And because almost everything ships in one file, a refresh is all or nothing. The satellite view is the one exception: it publishes on its own, keeps the live image when it fails, and the line under it says which passes it shows.

The approach: **the published data in parts, one written contract for each, enforced at both ends, and the page saying which parts are from when.**

1. **Parts.** The refresh publishes one file per source: the estimate, the forecast, the notes, the Bivouac status, and the satellite view as now. Each says when it was last refreshed successfully.
2. **The contract** is a schema for each part: every field, its type, and which may be null, with what a null means.
3. **The refresh publishes each part that passes its contract, and holds the last good copy of any part that does not.** The run's log names the field and the value.
4. **The page takes its types from the contract**, so TypeScript will not build a page that ignores a case the contract allows. The 2026-12-17 crash becomes a type error on this Mac.
5. **Every field read from a scraped page is settled at the source:** a known value, or an explicit "could not read" that the contract names. Raw page text never flows through unchecked. The refresh already does this for the Bivouac's `open`, and for notes and reported depths (`note_check.py`, `report_check.py`).
6. **The page says when.** With every part fresh, the one line it shows today ("Refreshed Dec 17, 5:09 AM"). With a part held back, that line names it, and the part's own section carries a small muted line saying when it is from. Nothing more, and only while it is true.
7. **Peter is emailed** when a refresh publishes nothing, or holds a part back.

What this makes reliable: the refresh and the page can no longer disagree about shape, and one bad part no longer takes the whole page down. What it does not: a source changing its page still loses that part until the scraper is fixed (the page then says that part is older), and a number of the right type can still be wrong (plan 10 measures that).

## Decisions (proposed; approved when Peter says go)

1. **The contract is written in TypeScript with zod, and exported to JSON Schema for the pipeline.** The page parses each fetched part with it and takes its types from it (`z.infer`), with no generated type files; `npm run schemas` writes one `schemas/<part>.schema.json` per part, committed, and a test fails when they are out of date. `msh-check` validates against those files with Python's `jsonschema`. The other ways: a hand-written JSON Schema with TypeScript generated from it (`json-schema-to-typescript`) and a second library (`ajv`) for the page's runtime check, which is two page dependencies and a generated file to keep in step; or Pydantic models in the pipeline as the source, which suits a typed producer but `update.py` and `forecast.py` still build plain dictionaries until plan 08 refactors them.
2. **Parts are split after the scripts run, by a new step, `msh-parts`.** It reads this run's `data.json` and `forecast.json` and writes the part files, so `update.py`, `forecast.py` and their golden tests stay as they are. The other way, each script writing its parts itself, would remake the goldens and wait on plan 08's refactor. Splitting into files, not merging good pieces into last run's file, is what makes holding a part back safe: a held part is simply not uploaded, as the satellite view already works.
3. **Each part carries `refreshed_utc`**, the time this refresh produced it, apart from the dates of its content. A Cliff Mass post from Dec 12, checked again this morning, is fresh; a part this refresh could not produce is the stale one. A part counts as held back when its `refreshed_utc` is older than the newest part's by more than `PART_STALE_AFTER` (a setting; start at 2 hours, more than one refresh's run time).
4. **Two new dependencies, both gate changes for Peter:** `zod` 4.6.7 (MIT; the page, at run time) and `jsonschema` 4.26.0 (MIT; the pipeline's `forecast` group, which the data job installs, so it never runs next to the API key). Checked 2026-12-17: zod 4.6.7 ships its JSON Schema export (`z.toJSONSchema`), and jsonschema pulls in `rpds-py` (MIT, a Rust wheel; prebuilt for the runner). Only `contract_check.py` imports `jsonschema`, held by a Ruff import ban as bs4 is. If zod's size in the page bundle matters, `zod/mini` has the same schemas in a smaller build; measure before choosing.
5. **Nulls carry meaning, written in the contract.** Each nullable field says what its null means ("the Forest Service's page had no conditions line", "no forecast for that day"), so the page's wording for it is decided once, not guessed at each use.
6. **Contract changes are additive between deploys.** The page and the data ship separately (the refresh runs from `main`; the page is deployed by hand), so a new field is added as optional, the page is deployed to read it, then it may become required. Narrowing a field ships the page first. When the page meets a part it cannot parse, that part's section says the data is newer than the page and to reload; the rest of the page draws.
7. **A number built from two parts takes the older part's time**, and says so in its own note when the two differ (the projection, for example, uses the estimate and the forecast's ranges).
8. **The alert is a watch in the Worker, not a step in the workflow.** A second Cron Trigger, an hour after each refresh's start (13:52 and 23:52 UTC), reads each published part's `refreshed_utc` from the bucket. If any part is older than that refresh's start, it reads the latest refresh run from GitHub's API with the dispatch token it already holds (its Actions permission covers reading runs and their jobs) and emails Peter: which parts were held back and since when (or that nothing published), the step that stopped each, and a link to the run, whose log names the field and the value. One watch covers a refusal, any other failure, and a refresh that never started at all, which a workflow step cannot report (R-0002: the dispatch token expiring). The email goes out through Cloudflare Email Sending's `send_email` binding (beta, on the Free plan, which sends only to verified destination addresses; checked 2026-12-17). The other ways: GitHub's own notifications for failed runs, off by default ("Don't notify") and blind to a refresh that never starts; or a workflow job posting to a Worker endpoint, which needs a new shared secret and is just as blind. Peter's address never enters the public repo: it is a Worker secret.

## Read first

- R-0006, session 2026-12-17-01
- `src/lib/dataShapes.ts` (the page's current guess, and `toPageData`), `src/lib/satelliteView.ts` (the one part already published and checked on its own, and the line that says its dates)
- `pipeline/src/pipeline/update.py` (every `data.json` field) and `forecast.py` (`forecast.json`; `bivouac_status` for the scraped fields)
- `.github/workflows/refresh.yml` (the forecast's fallback to the live file, the share job, the publish job), `src/lib/dataRoute.ts` (the published names)
- `pipeline/src/pipeline/check.py`, `json_shape.py`
- The golden outputs in `pipeline/tests/fixtures/golden/`, the old page's saved files in `reference/artifact-2026-12-02/`, and the live files

## Tasks

**A. The parts (must)**

- [x] The split, decided by reading what each section of the page reads: which fields of `data.json` and `forecast.json` go in which part, named in one settings home on each side. Starting point: the estimate (stations, sno-parks, reported depths), the forecast (models, NWS periods, forecast discussion), the notes (reports and forecasters), the Bivouac status, the satellite view as now. Proved by `pipeline/src/pipeline/parts_settings.py` and `src/lib/dataParts.ts`; the table is in `plans/drafts/11-parts-in-the-workflow.md`. The NWS gridpoint days stay in the estimate part (ADR-0028, item 7, for Peter to confirm).
- [x] `msh-parts`: writes each part with its `refreshed_utc`, and writes no part this run could not produce. Works out how today's fallbacks carry over (the forecast's retry then live file; `update.py`'s use of the forecast's ranges; the notes job failing and the downloaded notes being used). Tests on the goldens. Proved by `pipeline/tests/test_parts.py` (also on the old page's saved files). The command waits on the patch `/Users/peter/personal/msh-weather-gate-patches/10-11-score-and-parts-commands.patch`.
- [x] `refresh.yml`: `msh-parts` after the estimate; `publish` uploads each part the checks passed and logs each one held; the share job builds from the parts. `dataRoute.ts` serves the part names (its tests). Shown to Peter before it is built (CLAUDE.md, Scope: the workflow).
      Peter approved `plans/drafts/11-parts-in-the-workflow.md` as drafted on 2026-12-17; built in session 2026-12-17-03. Proved by `src/lib/dataRoute.test.ts` (each part served from its key; other names under `parts/` and a climb into `state/` are 404s that never ask the bucket). The share job's step for held parts lands with stage E, when the share page reads the parts.

**B. The contract (must)**

- [x] Peter applies the dependency patches (zod in `package.json`, jsonschema in `pipeline/pyproject.toml` with its import ban) and relocks. Done 2026-12-17.
- [x] `src/lib/dataContract.ts`: a zod schema per part, built field by field from the code that writes each field (`update.py`, `forecast.py`), not from sample output alone. Every nullable field names what its null means; every field the producer can leave out, or write as null on some path, is found by reading that path. Proved by `src/lib/dataContract.test.ts` (every null and every field that may be left out carries a description; the refusals name the field). Written with `zod/mini`: the page's client JS grew 12.0 KB gzipped (172.4 to 184.4 KB), where full zod measured about 90 KB gzipped on its own. Pieces in `contractEstimate.ts`, `contractForecast.ts`, `contractShared.ts`, `contractValues.ts`.
- [x] The contract accepts every real output on hand: the goldens, the old page's saved files, and the live files of the day it lands, each split into parts. A test runs each through it. Proved by `src/lib/dataContract.test.ts` (the goldens with the state fixtures' notes, the old page's files, the live files of 2026-12-17 in `src/lib/testing/live-2026-12-17/`, and both saved satellite views) and `pipeline/tests/test_contract_check.py` (the goldens and the old page's files split by `msh-parts` itself, against the exported schemas).
- [x] `npm run schemas` writes `schemas/<part>.schema.json`; a test fails when they differ from the contract. Proved by `src/lib/contractSchemas.test.ts`.
- [x] `dataShapes.ts` takes its types from the contract and the page parses each part with it; the hand-written interfaces go, and `satelliteView.ts`'s field checks move into the contract, so there is one way of checking fetched data. Until stage E the page parses `data.json` and `forecast.json` with schemas composed from the parts' (`dataFile`, `forecastFile`); `climo.json` keeps its top-level check (left out on purpose). Proved by `src/lib/pageText.test.ts`, `src/lib/satelliteView.test.ts` and `src/lib/dataContract.test.ts`.

**C. The refresh holds back any part the contract does not allow (must)**

- [x] `contract_check.py`: validates a part against its schema and returns every mismatch with its path and value. Tests: the goldens pass; a null where none is allowed, a missing field, a wrong type and an unknown verdict each fail naming the field. Proved by `pipeline/tests/test_contract_check.py` (also NaN, which the page's `JSON.parse` refuses, and a field the contract does not name).
- [x] `msh-check` checks each part and reports which pass; `publish` uploads only those. A run where every part is held fails, so nothing is uploaded. A held part's file is removed from `out/parts/` before the `data` artifact is made, so the workflow's loop uploads only the parts that passed; no workflow change was needed. Proved by `pipeline/tests/test_check.py` (`test_main_holds_a_part_that_does_not_fit_and_passes`, `test_main_fails_when_every_part_is_held`) and `test_contract_check.py`.
- [x] `pipeline/README.md` says what a held part looks like in the run log, and that its last good copy stays live. In its section "The data contract and a held part".

**D. Scraped fields settled at the source (must)**

- [x] List every field taken from a scraped page and what the producer writes for each state of that page. Today: the Bivouac's `open`, `badge`, `conditions`, `closes` (`forecast.py`); notes and reported depths are already checked before they are stored. Done: the Bivouac's four fields are the only ones read from HTML; the table and each null's meaning are in `pipeline/src/pipeline/bivouac.py`.
- [x] Each is a known value or the contract's named null, with a test per state of the source page (status and line; status only, as on 2026-12-17; neither; unreadable). `forecast.py` is pinned by the goldens: a change that leaves their bytes alone needs no new golden; one that changes them goes through this plan with the goldens made again. Proved by `pipeline/tests/test_bivouac.py` (with today's live page and the golden run's page saved) and `test_golden.py`; the goldens' bytes are unchanged.

**E. The page handles every case the contract allows (must)**

- [x] With the contract's types in place, fix every type error the page now shows; each is a state the producer can really write. Each fix gets a unit test, and a browser test where a reader would see it. The Bivouac's null `badge` is the first known one.
      The null `badge` is fixed ahead of the contract, failing tests first (`src/lib/bivouac.test.ts`, `e2e/page.spec.ts`). Three more the contract will catch are listed in R-0006.
      With stage B's types in place, every case the contract surfaced on `data.json` and `forecast.json` is fixed, each from a failing unit test first (`src/lib/pageText.test.ts`, `src/lib/estimateBasis.test.ts`), with a browser test (`e2e/leftOut.spec.ts`): no forecast discussion (`afd` null), no forecasters' notes, no notes in `data.json`, notes never checked, and no station reading (`err` null, which showed "give or take null in" and "± null in"). With the page reading the parts (task below), every case each part's contract allows is drawn: the forecast part's null `afd`, the Bivouac part's nulls (`src/lib/bivouac.test.ts`, `e2e/page.spec.ts`), a notes part never checked (`reportsChecked`, `src/lib/pageText.test.ts`), the estimate's null `err` (`e2e/leftOut.spec.ts`), and a part that is missing altogether, which is the task below.
- [x] Each section draws from its own parts, so one part the page cannot parse (decision 6) or cannot fetch shows a short line in its section and the rest of the page draws. Browser test: one part unparseable, one missing.
      Proved by `src/lib/pageParts.test.ts` (each part read on its own: missing, unreadable naming the field, the forecast hidden past two days) and `e2e/parts.spec.ts` (the forecast unparseable and the notes missing on the main page; the forecast missing on Lone Butte's; the estimate unparseable). The page fetches `data/parts/<part>.json` and no longer reads `data.json` or `forecast.json`; the share page reads the estimate part alone (`e2e/sharePage.spec.ts`). The local bucket (`scripts/fill-local-bucket.mjs`) and the browser tests' fixed data (`e2e/referenceData.ts`) get their parts from the pipeline's own `msh-parts`, through `src/scripts/refreshParts.ts`.

**F. Saying when (must)**

- [x] 3 to 5 layouts in `mockups/freshness/` (with an `index.html` table), on today's real page, at phone, iPad and desktop widths: everything fresh (one line, as today), the forecast held back, and two parts held back. The satellite view's line is the convention to match. Peter picks one, and decides whether a part held back more than a few days is still shown with its stamp or hidden.
      Four layouts built in `mockups/freshness/` with screenshots at three widths. Peter picked layout 4, "with the satellite line", on 2026-12-17. A part held back keeps its stamp, except the forecast, hidden once more than 2 days older than the newest part (ADR-0028, item 12, decided by the session on Peter's silence; reversible).
- [x] The picked layout on both sno-park pages, with the wording as pure functions in `src/lib/` (tests for one, two and every part held), and decision 7's note on numbers built from two parts.
      Proved by `src/lib/freshness.test.ts` (every part fresh, one held, two held, every part but the newest held, the Bivouac held with the forecast counted as the forecast, decision 7's "(from Dec 16, 3:08 PM)" on the projection, the lines a section shows in place of a part) and `src/lib/pageParts.test.ts` (the forecast hidden once more than `FORECAST_HIDE_AFTER_MS`, 2 days, older than the newest part). The tag sits in `src/components/SectionTitle.astro`; the words under the mountain in `SiteHeader.astro`'s caption, and atop Lone Butte's page.
- [x] Browser tests: all fresh shows one line and no stamps; a held part shows its stamp in its section and in the header line; it goes when the part is fresh again.
      Proved by `e2e/freshness.spec.ts` at all three widths (also two parts held, Lone Butte's page, the projection's time, and the forecast hidden past two days).

**G. An email when a refresh holds anything back (must)**

- [x] `src/lib/refreshWatch.ts`, pure: from each part's `refreshed_utc`, the refresh's start, and GitHub's answer for the latest run and its jobs, decide whether to email and write the subject and body (parts held and why, nothing published, still running, never started). Tests for each, and for no email when every part is fresh. Proved by `src/lib/refreshWatch.test.ts` and `src/lib/refreshRuns.test.ts` (GitHub's answers narrowed, API version 2026-03-10).
- [x] The Worker's scheduled handler runs the watch on its new cron times, reads the parts from the bucket, calls GitHub with the dispatch token, and sends through the `send_email` binding to the address in its secret. `wrangler.jsonc` gains the two cron times and the binding; settings in `refreshSettings.ts`. Shown to Peter before it is built (CLAUDE.md, Scope: the Worker entry and `wrangler.jsonc`).
      Peter approved `plans/drafts/11-refresh-watch.md` as drafted on 2026-12-17; built in session 2026-12-17-03. Proved by `src/lib/refreshWatchRun.test.ts` (fresh parts send nothing and never ask GitHub; a held part names its step and the run; never started; a refused token; the satellite view's grace; a missing secret; a part with no time; each cron to its job) and `src/lib/refreshSettings.test.ts` (wrangler.jsonc's crons and sender match the settings, and it names no destination).
- [x] `npm run deploy:check` passes, and `wrangler dev`'s scheduled test route (`/cdn-cgi/local/scheduled`; the older `/cdn-cgi/handler/scheduled` is gone from the installed wrangler) shows the watch deciding correctly against a local bucket with a stale part, without sending.
      Done 2026-12-17: with the forecast part a refresh old, the watch asked GitHub, was refused the made-up token, and logged the "could not be checked" email naming the forecast, delivering nothing; with every part fresh it sent nothing and asked GitHub nothing.
- [ ] Peter's one-time setup in `docs/One-time-setup.md` (below), and a test email he receives.

**H. Should, not must**

- [ ] When plan 08 refactors `update.py` and `forecast.py` into typed modules, they write their parts themselves from types matching the contract, and `msh-parts` goes.

## One-time setup (Peter runs)

- [ ] Onboard a sender domain to Cloudflare Email Service and verify his own address as a destination, by the steps the build writes into `docs/One-time-setup.md` after reading Cloudflare's current pages (Email Sending is in beta; its setup is checked then, not guessed now).
- [ ] `wrangler secret put` for the destination address, so it never sits in the public repo.

## Left out on purpose

- **Checking that numbers are right.** A depth of the right type can still be wrong; plan 10 scores that.
- **Freshness within a part.** A note whose source could not be fetched keeps its old text and its own date, as today; the notes part still counts as refreshed.
- **`climo.json` and the 3D view's ground files.** Made once per mountain by scripts that check them before upload (`src/lib/terrainChecks.ts`), not by each refresh.
- **Alerts for the share image.** When it fails the live one stays and the page is fine; that stays in the run log.
- **The state files** (`state/*.json`). Only the pipeline reads them, and each is already narrowed by `json_shape` where it is read.

## Log

- 2026-12-17: Written after the Bivouac outage, when Peter asked for the producer to produce only known shapes instead of the page coping with bad data (session 2026-12-17-01).
- 2026-12-17: Peter asked to be alerted when the refresh refuses to publish: a watch in the Worker that emails him (decision 8). Checked first: GitHub's notifications for workflow runs are off by default, and Cloudflare Email Sending (beta) can send from a Worker to a verified address on the Free plan.
- 2026-12-17: Peter asked that a refresh publish what it can and say, out of the way, which parts are from when: one line when everything is fresh, more than one when not. Folded in before the contract is written, since the split shapes it: the data in parts (decisions 2, 3, 7), held back part by part, and stage F's stamps, starting as mockups.
- 2026-12-17: Built on Peter's word as far as it goes without him (session 2026-12-17-02): the split and `msh-parts`, the Bivouac's fields settled at the source with the null `badge` fixed on the page, four freshness layouts, and the refresh watch's logic with the one-time email setup written into `docs/One-time-setup.md` (section 8). Drafted, not built, for Peter: the workflow change and the Worker change. The dependency patch is `/Users/peter/personal/msh-weather-gate-patches/11-contract-dependencies.patch`. ADR-0027 records the plan's decisions, ADR-0028 the build's. Found: Workers Free allows 5 Cron Triggers per account, and the watch adds this Worker's second.
- 2026-12-17: Peter applied the dependency patch, approved the workflow draft as written, and picked freshness layout 4. Built: the parts in the workflow and the Worker's route (session 2026-12-17-03).
- 2026-12-17: Built stage E's reading of the parts and stage F's layout 4 (session 2026-12-17-03): the page and the share page read `data/parts/`, each section from its own parts, with the stamps, the header line, the words under the mountain and the forecast hidden past two days. The page now needs the parts in the bucket before it is deployed.
- 2026-12-17: Peter approved the refresh watch draft; built and run locally without sending (session 2026-12-17-03).
