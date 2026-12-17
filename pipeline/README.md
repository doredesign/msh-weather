# pipeline

The Python job behind the page. Twice a day `.github/workflows/refresh.yml` runs it on GitHub Actions, started by the Worker's Cron Trigger: it downloads its state from the R2 bucket, summarizes the written sources, fetches five weather models and SNOTEL, estimates the depth at each sno-park, checks the result, and uploads `data.json`, `forecast.json` and the parts under `parts/` to the R2 bucket the Worker serves at `/data/` (plan 01, ADR-0007), then the state back under `state/` (ADR-0016).

Everything runs through the uv already on this Mac. The project, its lockfile (`uv.lock`, a sha256 for every file) and its Python version (`.python-version`, 3.12) live here, apart from the Node site. Nothing is installed globally.

## The steps

| Command         | Module                          | Reads                                                                                                                             | Writes                                                                                                                                                                            |
| --------------- | ------------------------------- | --------------------------------------------------------------------------------------------------------------------------------- | --------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| `msh-notes`     | `notes.py`                      | the four written sources, `state/`                                                                                                | `state/notes.json`, `state/forecasters.json`, `state/source_hashes.json`                                                                                                          |
| `msh-forecast`  | `forecast.py` (moved, pinned)   | NOMADS (GFS, HRRR), ECMWF open data, api.weather.gov, SNOTEL                                                                      | `forecast.json`, appends to `state/forecast_log.json`                                                                                                                             |
| `msh-reports`   | `reports.py`                    | the Forest Service's two sno-park pages, the Institute's report                                                                   | adds new reported depths to `state/reported_depths.json`; a page it can't read is logged, skipped                                                                                 |
| `msh-update`    | `update.py` (moved, pinned)     | SNOTEL (NRCS AWDB, NOHRSC fallback), api.weather.gov, `state/reported_depths.json`                                                | `data.json`                                                                                                                                                                       |
| `msh-log`       | `estimate_log.py`               | `data.json`                                                                                                                       | appends this refresh to `state/estimate_log.json` (a rerun replaces its entry)                                                                                                    |
| `msh-score`     | `score.py`                      | `data.json`, the estimate log, the reported depths, the forecast log, `mountains/<id>/observations.json`                          | `state/scorecard.json`, rebuilt whole; writes nothing and exits 1 on a bad input (plan 10)                                                                                        |
| `msh-parts`     | `parts.py`                      | `data.json`, `forecast.json`, `state/notes.json`, `state/forecasters.json`                                                        | `parts/estimate.json`, `parts/forecast.json`, `parts/notes.json`, `parts/bivouac.json`, each with its `refreshed_utc`; a part this run could not produce is not written (plan 11) |
| `msh-check`     | `check.py`, `contract_check.py` | `data.json`, `forecast.json`, the forecast and estimate logs before and after, each part in `parts/` and its schema in `schemas/` | removes each part that does not fit the data contract; exits 1 naming each failed check, or when every part is held                                                               |
| `msh-satellite` | `satellite.py`                  | Earth Search, the Sentinel-2 bucket                                                                                               | `satellite.webp`, the two top-down photos, `satellite.json`; exits 1 and writes nothing on failure                                                                                |

`state/` (the forecast log, both notes files, the source hashes, the estimate log and the reported depths) is the refresh's working memory. It lives in the R2 bucket under `state/`, never in git (ADR-0016): the workflow's `state` job downloads it, refuses to go on if a file is missing, and `publish` uploads it back once the run's data is live. `msh-check` refuses a forecast log with fewer issued forecasts than the one downloaded, because `forecast.py` starts an empty log when it cannot read one, and an estimate log with fewer entries than the one downloaded.

Run the steps locally from the repo root, in a scratch folder. The first line downloads the state from the real bucket; it only reads, but it is a `wrangler r2` command against the account, so Peter runs it (CLAUDE.md). A session can start from `pipeline/tests/fixtures/state/` and an empty log instead.

```sh
mkdir -p /tmp/msh-run && for name in forecast_log.json notes.json forecasters.json source_hashes.json estimate_log.json reported_depths.json; do npx wrangler r2 object get "msh-weather-data/state/$name" --file "/tmp/msh-run/$name" --remote; done
cp /tmp/msh-run/forecast_log.json /tmp/msh-run/previous_log.json
cp /tmp/msh-run/estimate_log.json /tmp/msh-run/previous_estimate_log.json
uv run --project pipeline msh-notes --state /tmp/msh-run --dry-run
uv run --project pipeline msh-forecast --out /tmp/msh-run/forecast.json --log /tmp/msh-run/forecast_log.json --notes /tmp/msh-run/forecasters.json --cache /tmp/msh-run/raw.pkl
uv run --project pipeline msh-reports --log /tmp/msh-run/reported_depths.json
uv run --project pipeline msh-update --out /tmp/msh-run/data.json --notes /tmp/msh-run/notes.json --forecast /tmp/msh-run/forecast.json --reports /tmp/msh-run/reported_depths.json
uv run --project pipeline msh-log /tmp/msh-run/data.json --log /tmp/msh-run/estimate_log.json
uv run --project pipeline msh-score --data /tmp/msh-run/data.json --estimate-log /tmp/msh-run/estimate_log.json --reports /tmp/msh-run/reported_depths.json --forecast-log /tmp/msh-run/forecast_log.json --out /tmp/msh-run/scorecard.json
uv run --project pipeline msh-parts /tmp/msh-run --state /tmp/msh-run
uv run --project pipeline msh-check /tmp/msh-run --log /tmp/msh-run/forecast_log.json --previous-log /tmp/msh-run/previous_log.json --estimate-log /tmp/msh-run/estimate_log.json --previous-estimate-log /tmp/msh-run/previous_estimate_log.json
uv run --project pipeline msh-satellite --out /tmp/msh-run --elevation r2/ground/mt-st-helens
```

- `msh-satellite --elevation` reads the kept elevation from `r2/ground/mt-st-helens/`, there when `scripts/msh-terrain.py` made it on this machine. Otherwise download it from the bucket (Peter runs it, as for the state): `mkdir -p r2/ground/mt-st-helens && for name in elevation-10m.u16.gz elevation-10m.json; do npx wrangler r2 object get "msh-weather-data/ground/mt-st-helens/$name" --file "r2/ground/mt-st-helens/$name" --remote; done`
- `msh-notes --dry-run` fetches and hashes the four sources and says which changed; it calls no API and writes nothing. Without `--dry-run` it needs `ANTHROPIC_API_KEY` in the environment (the workflow's `notes` environment secret; never a file), and takes the model from `CLAUDE_MODEL`, default `claude-haiku-5-5`.
- `msh-forecast` takes about 15 minutes, almost all of it waiting: NOMADS asks for 10 seconds between grib filter requests, and the GFS and HRRR runs need 66 of them (`request_spacing.py`). `--cache` keeps finished models, so a rerun after a failure skips them.

## What the notes step does

For each source in `settings.NOTE_SOURCES` (the Cliff Mass blog feed, the Mount St. Helens Institute conditions report, and the WA State Parks pages for both sno-parks; NWAC is linked only, ADR-0002):

1. Fetch it with the site's User-Agent, take the main text (`scrape.py`, the only module that imports bs4), and cut it to 6,000 characters. The Institute's report is cut to the part between "Last update" and its climbing route section, which quotes NWAC, so NWAC's text is never sent.
2. Hash the text. If the hash matches `source_hashes.json` in the state, keep the note and make no call.
3. Otherwise make one Messages API request (`llm.py`, the only module that imports anthropic, and it takes the client as an argument): no tools, effort `low`, a fixed JSON reply of `text` and `date`.
4. Check the reply (`note_check.py`): the shape, a length limit, no markup, entities, links or control characters, a real date that is not in the future. Em dashes and double dashes become commas.
5. Replace the stored note only if the reply passed and its date is not older than the stored one. A failure keeps the old note, does not record the hash (so the next run tries again), and makes the exit status 1; the workflow carries on.

`notes.json` and `forecasters.json` in the state keep the old page's shapes, so `update.py`, `forecast.py` and the page read them unchanged. The page shows "Summary written by AI; check the source." under every note (`src/lib/settings.ts`).

## Reported depths and the estimate log (plan 09, ADR-0023)

`msh-reports` fetches the Forest Service's Marble Mountain and Lone Butte sno-park pages and the Institute's conditions report, and reads a dated snow depth from each by a fixed pattern (`reported_depth.py`; settings in `report_settings.py`): numbers in inches or feet and a short word table ("a foot"), never Claude. Ranges, bounds ("over a foot"), new snow and amounts in vague words ("a few inches") are refused. The Forest Service's date is its `MM/DD/YYYY:` line, the Institute's its "Last update"; the Institute's text is cut to the notes step's window, so NWAC's text is never searched. The short phrase the depth was read from is checked against a fixed shape (`report_check.py`) before it is stored. One entry per source, sno-park and date; a page edited without a new date replaces its entry.

`update.py` hands each sno-park's reports to `park_depth.carry_forward`: the newest usable report (no older than 7 days, the formula moved less than 6 in since its date), moved by the formula's change since, is the number shown; otherwise the formula as before. Each sno-park in `data.json` gains `basis` (which way, the formula's number now, the stations it used, and each source's newest report with its status) and `reported_depths` (this season's, for the chart). The page words `basis` (`src/lib/estimateBasis.ts`).

`msh-log` appends one entry per refresh to `state/estimate_log.json`, kept for good: for each sno-park the number shown, typical error, method, verdict, the stations its formula used, its `basis`, and the projection day by day with the NWS gridpoint day behind it (the projection runs on those); for each station its latest depth and its projection. Plan 10 reads it.

## The scorecard (plan 10, ADR-0026)

`msh-score` (`score.py`; settings in `score_settings.py`) runs in each refresh after `msh-log` and writes `state/scorecard.json`: how far the page's rules were off. It changes no number the page shows, and nothing adjusts itself from it; a retune is its own plan, once the minimums in plan 10 are met. It fetches nothing. Its actuals are this refresh's own `data.json`: the stations' season series (the daily readings fetched from NRCS AWDB on this very refresh, with NRCS's corrections in) and the sno-parks' formula series over them. Only dates before the refresh's Pacific date are used, since the last point of each series is today's latest hourly reading, so the scorecard covers the current season only. On a bad input it logs the file and the reason, writes nothing and exits 1; the step runs with `continue-on-error`, so the old scorecard stays. `scorecard.json` is not required in the bucket (`DERIVED_STATE_FILES` in the workflow): the first run makes it.

It scores three questions, each against its own actual:

- `formula`: the sno-park's formula on each reported depth's date (and on each of Peter's measurements in `mountains/<id>/observations.json`) against that depth.
- `carry_forward`: each report carried forward by the formula's change to the next report's date, against that report, marked inside or outside the rule's limits.
- The projection: `projection_stations`, each logged projection row against the station's reading the next day; `projection_sno_parks`, each logged row against a report there the next day; `projection_models`, each weather model's snow for one day put through the projection's own rule (`update.project`) with the NWS temperature the refresh used, against the formula's change that day.

A projection row dated d is the depth at the end of day d, so it is compared with the reading dated d (`ACTUAL_DAY_OFFSET` is 0): AWDB dates a daily reading by the day it ends, so a station's daily depth dated d equals its hourly reading at 00:00 on the day after (checked against six days of June Lake's readings, Q-0021). A model's snow on day d is compared with the formula's change from the reading dated d less 1 to the one dated d. Its lead day counts the refresh's own date as 1, so leads run 1 to 7.

Each question has an `all` block and `by` blocks (sno-park or station, method, way, source, limits, lead day, model, month, depth band, wherever each applies). Every block gives `pairs` (usable), `left_out` by reason (`glitch`, `timing_unsure`), `bias_in` (mean of ours minus actual: positive means we ran high), `typical_miss_in` (mean absolute miss, the same measure as the formulas' typical errors), `worst_miss` with its date (and refresh, for projections), and for report actuals `hit_share`, the share of misses within the report's rounding. Each question also counts `gaps` (no reading, no formula, no temperature; never filled) and `not_this_season`. `formula` and `carry_forward` list every pair under `listed`. At the top: `echo` (how often each source's depths sat within rounding of June Lake's reading; a warning, the pairs are kept), `missing_refreshes`, and `retune` (each retune's minimums beside the usable counts so far).

The messy data rules: a reported depth carries a rounding range by how it was written (`REPORT_ROUNDING`); a pair is timing unsure when the formula over the readings dated r - 1, r and r + 1 spans more than the report's full range; a station reading more than `STATION_SPIKE_IN` beyond both neighbors, the same way, is a glitch. Pairs left out for either reason still show, but stay out of the numbers a retune would fit.

To read it, download it beside the state (Peter runs it): `npx wrangler r2 object get "msh-weather-data/state/scorecard.json" --file /tmp/msh-run/scorecard.json --remote`. Start with `retune` (is any retune allowed yet), then `echo`, then each question's `all` and `worst_miss`.

## The parts (plan 11, ADR-0027)

`msh-parts` (`parts.py`; settings in `parts_settings.py`) splits a refresh's output into one file per source, under `parts/`. Each part says when this refresh produced it (`refreshed_utc`, the stamp of the step that made it), and the log names each part written and each part held, with why. A `forecast.json` more than `PART_STALE_AFTER` (2 hours) older than `data.json` came from the live site, so no forecast or Bivouac part is written. A `forecast.json` with no Bivouac status writes no Bivouac part. If neither notes file was checked within 2 hours, the notes job failed or read nothing, and no notes part is written. A held part's file is removed from the output folder, so its live copy stays. The estimate records the forecast its projection ranges used as `forecast_refreshed_utc` (ADR-0027, decision 7). Which field goes in which part, and what is dropped and why, lives in `parts_settings.py`; a field in neither fails the split. The workflow runs it after `msh-score` (a failure stops the run, since the page reads only the parts), and the `publish` job uploads each part in `out/parts/` to `parts/<part>.json` in the bucket, with a `::warning::` naming each part held (the plan is `plans/drafts/11-parts-in-the-workflow.md`). The Worker serves them at `/data/parts/<part>.json` (`src/lib/dataRoute.ts`).

### The data contract and a held part

Each part has a schema in `schemas/<part>.schema.json` at the repo root: the data contract, written in TypeScript in `src/lib/dataContract.ts` and exported by `npm run schemas` (a test fails when the committed files differ). The page parses every fetched file with the same contract. `msh-check` (`contract_check.py`, the only module that imports `jsonschema`) checks each part `msh-parts` wrote against its schema. A part that does not fit is held: its file is removed from `out/parts/`, so `publish` does not upload it and the part's last good copy stays live in the bucket, and the run goes on with the other parts. A held part shows in the data job's "Sanity checks" step as one annotation, listing up to eight mismatches, each with its field's path, what is wrong, and the value found there:

```text
::warning::Held the bivouac part: it does not fit the data contract (schemas/bivouac.schema.json), so its last good copy stays live. access.bivouac.open: 'maybe' is not valid under any of the given schemas (found "maybe")
```

A field the contract requires and the part lacks reads `parks.lonebutte.series: a field the contract requires (found missing)`. NaN or Infinity, which Python writes but the page cannot read, holds the part too. `publish` then logs its own `::warning::` for the part it did not upload. When every part this run produced is held, `msh-check` fails the run and nothing is published. When `msh-parts` wrote no parts at all (it runs with `continue-on-error` until the page reads them), `msh-check` logs a warning and checks the rest.

## What the satellite step does

Plan 02: the mountain as it looks lately, from free Sentinel-2 images, seen from the header skyline's viewpoint (`scripts/msh-skyline.py`). Settings live in `satellite_settings.py`.

1. One search of the Earth Search catalog for every Sentinel-2 L2A pass over the mountain in the last 30 days (`satellite_search.py`), newest first.
2. For each pass, read the scene classification and cloud probability onto a 10 m grid 19.2 km square around the mountain's center (`MOUNTAIN_CENTER`, found by `scripts/msh-terrain.py` from the cone's shape; plan 03). Only if some pixel no newer pass filled is clear there, read the red, green, blue and shortwave infrared bands too, and fill those pixels, dropping "snow" whose snow index says it is cloud (`satellite_composite.py`). Each pixel ends up as its most recent clear view, marked with the pass it came from.
3. Read the grid's USGS 3DEP elevation from the folder given as `--elevation` (fetched once by `scripts/msh-terrain.py` and kept in the R2 bucket under `ground/<id>/`, never in git; the refresh's state job downloads it, and no refresh fetches it from USGS: the ground does not change) and render the composite over it from the viewpoint (`satellite_render.py`): one ray per image column, aimed so the summit sits in the middle, keeping only ground within 9 km of the mountain's center; the nearest ground covering each row shows, nothing below the nearest ground in view. Ground no pass saw clear is gray.
4. Write the image as a transparent WebP, with only a few rows of sky above the summit (the page sets its own gap above it), and `satellite.json`: when it was made, the image size, and each day's share of the ground in view (`passes`), plus the share no pass saw clear (`never_clear_share`). The page (`src/lib/satelliteView.ts`) words the line under the image from those.
5. Write the composite itself as the 3D view's top-down photo (`satellite_map.py`, plan 03): cut to the same 9 km circle, transparent outside it, as `satellite-map-1920.webp` (the grid's own 10 m pixels) and `satellite-map-960.webp` (half that, for phones), listed with their sizes under `maps` in `satellite.json`. It lies exactly over `public/terrain/heightmap.u16`, which covers the same grid.
6. If less than half the ground in view had a clear pass, write nothing and exit 1; the live images stay.

rasterio (GDAL) is the only raster library and only `satellite_files.py` imports it. It ships no type information, so `typings/rasterio/` declares the few calls the pipeline makes; extend it when the code calls something new. A run takes a few minutes, almost all of it reading the passes over the network.

## The checks

```sh
sh pipeline/scripts/check.sh
```

It stops at the first stage that fails and prints each stage's name: `uv lock --check`, `uv sync`, `ruff format --check`, `ruff check` (every rule, with the complexity ceilings), `basedpyright` (`typeCheckingMode = "all"`), `scripts/check_structure.py` (no module over 300 lines of code, no test that checks nothing or asserts inside an if, loop, try or match), and pytest under coverage (branch coverage, 90% floor). The tests never touch the network or Claude: the network is faked with fixtures in `tests/fixtures/` and the SDK's client gets a mock transport.

## What the checks skip, and why

`forecast.py` and `update.py` moved from `reference/artifact-2026-12-02/tools/`. They hold the forecast and sno-park estimate math, which changes only through a plan (`CLAUDE.md`). Their edits since are listed in each file's header: the site's User-Agent, the 10 second spacing of grib filter requests, the GRIB download folder, the usage lines, closing every file they open, a wind direction tie that no longer depends on chance (ADR-0019), the Bivouac's status read by `bivouac.py` and written as `access: {}` when its page cannot be fetched (plan 11), and (plan 08) reading the mountain's points, stations, levels, sno-parks, boxes and office from its config in `mountains/` with the clock passed in. The estimate formulas now live in the config and are applied by `park_estimate.py`, which is checked in full. `pyproject.toml` still excludes exactly these two files from Ruff, basedpyright, coverage and `check_structure.py`; bringing them under the strict checks is plan 08's next step, now safe because the golden tests below pin their output. Everything else passes the checks in full.

### The golden tests

`tests/test_golden.py` pins `forecast.json`, the forecast log and `data.json` byte for byte. `tests/fixtures/golden/` holds one real refresh recorded on 2026-12-05 at about 00:20 UTC: every response the two scripts fetched (`*-responses.json.gz`, base64 bodies keyed by request), the models' point data after download (`forecast-raw.json.gz`, datetimes as `$dt` and tuples as `$t`), and the scripts' fetchers' output on a few forecast hours (`forecast-fetched.json.gz`; the ECMWF step is a stand-in made of GFS messages, since real ECMWF fields are global and about 0.4 MB each). The goldens are what the scripts as they stood before plan 08 wrote from those inputs with the clock frozen, with only ADR-0019's one line changed and ADR-0021's chosen NWS grid cells patched in. The goldens are gzipped, outputs included: the commit hook runs Prettier on every `.json` file and would change their bytes, as it did on the first commit. A fourth test replays the forecast under three hash seeds and requires the same bytes.

A change that is meant to move a number goes through a plan and makes the goldens again from a fresh recorded run; a change that is not meant to move one must leave every byte the same.

## Layout

- `src/pipeline/settings.py`: every setting the new modules use (User-Agent, URLs, the sources and their prompts, the model, limits, file and field names).
- `src/pipeline/notes.py`, `sources.py`, `scrape.py`, `llm.py`, `note_check.py`, `note_store.py`: the notes step.
- `src/pipeline/check.py`: the sanity checks; `contract_check.py`: each part against its schema in `schemas/` (plan 11).
- `src/pipeline/web.py`, `json_shape.py`, `request_spacing.py`: fetching, narrowing JSON, and the NOMADS spacing.
- `src/pipeline/satellite.py`, `satellite_settings.py`, `satellite_search.py`, `satellite_composite.py`, `satellite_render.py`, `satellite_map.py`, `satellite_files.py`: the satellite step.
- `typings/rasterio/`: type stubs for the rasterio calls `satellite_files.py` makes.
- `src/pipeline/forecast.py`, `update.py`: moved from the artifact, pinned by the golden tests (above).
- `src/pipeline/mountain.py`, `mountain_read.py`: one mountain's config (`mountains/<id>.json`), its types and the check of its shape.
- `src/pipeline/park_estimate.py`: a sno-park's estimate from its config's fitted formulas.
- `src/pipeline/reports.py`, `reported_depth.py`, `report_check.py`, `report_settings.py`, `park_depth.py`: reported depths and the carry forward rule (plan 09).
- `src/pipeline/estimate_log.py`: the estimate log.
- `src/pipeline/score.py`, `score_settings.py`, `score_inputs.py`, `score_reports.py`, `score_pairs.py`, `score_projection.py`, `scorecard.py`: the scorecard (plan 10).
- `src/pipeline/parts.py`, `parts_settings.py`: the parts (plan 11).
- `src/pipeline/bivouac.py`: reads the Climbers Bivouac's status from the Forest Service's page into known values or named nulls (plan 11, stage D); `forecast.py` fetches the page and hands it over.
- `tests/`, `tests/fixtures/`: the tests and their sample pages, feed and starting state.
- `scripts/check.sh`, `scripts/check_structure.py`: the checks.

## The workflow's dependency groups

The notes job installs only `anthropic` and `beautifulsoup4` (`uv sync --no-default-groups`), so numpy, pygrib and the dev tools never run next to the API key. The data job adds `--group forecast`, the satellite job `--group satellite` (numpy, rasterio). Locally, `uv sync` installs everything.
