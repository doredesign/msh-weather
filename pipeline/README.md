# pipeline

The Python job behind the page. Twice a day `.github/workflows/refresh.yml` runs it on GitHub Actions, started by the Worker's Cron Trigger. It downloads the weather models once for every live mountain (`mountains/live.json`), then runs `refresh-mountain.yml` for each mountain side by side (plan 08, stage D): each downloads its state from the R2 bucket, summarizes its written sources, builds its forecast from its share of the models, fetches SNOTEL, estimates the depth at each sno-park, checks the result, and uploads `data.json` and `forecast.json` under its id to the R2 bucket the Worker serves at `/data/<id>/` (plan 01, ADR-0007), then its state back under `state/<id>/` (ADR-0016).

Everything runs through the uv already on this Mac. The project, its lockfile (`uv.lock`, a sha256 for every file) and its Python version (`.python-version`, 3.12) live here, apart from the Node site. Nothing is installed globally.

## The steps

| Command                    | Module                 | Reads                                                           | Writes                                                                                                                |
| -------------------------- | ---------------------- | --------------------------------------------------------------- | --------------------------------------------------------------------------------------------------------------------- |
| `msh-notes`                | `notes.py`             | the mountain's written sources, `state/`                        | `state/notes.json`, `state/forecasters.json`, `state/source_hashes.json`                                              |
| `msh-forecast`             | `forecast.py` (pinned) | NOMADS (GFS, HRRR), ECMWF open data, api.weather.gov, SNOTEL    | `forecast.json`, appends to `state/forecast_log.json`                                                                 |
| `msh-update`               | `update.py` (pinned)   | SNOTEL (NRCS AWDB, NOHRSC fallback), api.weather.gov            | `data.json`                                                                                                           |
| `msh-check`                | `check.py`             | `data.json`, `forecast.json`, the forecast log before and after | nothing; exits 1 naming each failed check                                                                             |
| `msh-satellite`            | `satellite.py`         | Earth Search, the Sentinel-2 bucket                             | `satellite.webp`, the two top-down photos, `satellite.json`; exits 1 and writes nothing on failure                    |
| `python -m pipeline.climo` | `climo.py`             | SNOTEL (NRCS AWDB)                                              | the stations' past seasons in `climo.json`, keeping the rest of the file; run by hand once a year, not by the refresh |

`state/` (the forecast log, both notes files and the source hashes) is the refresh's working memory. It lives in the R2 bucket under `state/`, never in git (ADR-0016): the workflow's `state` job downloads it, refuses to go on if a file is missing, and `publish` uploads it back once the run's data is live. `msh-check` refuses a forecast log with fewer issued forecasts than the one downloaded, because `forecast.py` starts an empty log when it cannot read one.

Run the steps locally from the repo root, in a scratch folder. The first line downloads the state from the real bucket; it only reads, but it is a `wrangler r2` command against the account, so Peter runs it (CLAUDE.md). A session can start from `pipeline/tests/fixtures/state/` and an empty log instead.

```sh
mkdir -p /tmp/msh-run && for name in forecast_log.json notes.json forecasters.json source_hashes.json; do npx wrangler r2 object get "msh-weather-data/state/mt-st-helens/$name" --file "/tmp/msh-run/$name" --remote; done
cp /tmp/msh-run/forecast_log.json /tmp/msh-run/previous_log.json
uv run --project pipeline msh-notes --state /tmp/msh-run --dry-run
uv run --project pipeline msh-forecast --out /tmp/msh-run/forecast.json --log /tmp/msh-run/forecast_log.json --notes /tmp/msh-run/forecasters.json --cache /tmp/msh-run/raw.pkl
uv run --project pipeline msh-update --out /tmp/msh-run/data.json --notes /tmp/msh-run/notes.json --forecast /tmp/msh-run/forecast.json
uv run --project pipeline msh-check /tmp/msh-run --log /tmp/msh-run/forecast_log.json --previous-log /tmp/msh-run/previous_log.json
uv run --project pipeline msh-satellite --out /tmp/msh-run --elevation r2/ground/mt-st-helens
```

- Every step reads one mountain's config, `mountains/<id>.json`, and takes `--mountain <id>` (default `mt-st-helens`, `DEFAULT_MOUNTAIN` in `settings.py`).
- `msh-satellite --elevation` reads the kept elevation from `r2/ground/mt-st-helens/`, there when `scripts/mountain-setup.py` made it on this machine. Otherwise download it from the bucket (Peter runs it, as for the state): `mkdir -p r2/ground/mt-st-helens && for name in elevation-10m.u16.gz elevation-10m.json; do npx wrangler r2 object get "msh-weather-data/ground/mt-st-helens/$name" --file "r2/ground/mt-st-helens/$name" --remote; done`
- `msh-notes --dry-run` fetches and hashes the mountain's sources and says which changed; it calls no API and writes nothing. Without `--dry-run` it needs `ANTHROPIC_API_KEY` in the environment (the workflow's `notes` environment secret; never a file), and takes the model from `CLAUDE_MODEL`, default `claude-haiku-5-5`.
- `msh-forecast` takes about 15 minutes, almost all of it waiting: NOMADS asks for 10 seconds between grib filter requests, and the GFS and HRRR runs need 66 of them (`request_spacing.py`). `--cache` keeps finished models, so a rerun after a failure skips them. The refresh runs it in two halves: `msh-forecast --fetch-for <id> [<id> ...] --models models.pkl` downloads once, read at every mountain's points inside one box holding them all (`shared_models.py`; the NOMADS requests stay 66 however many mountains), and `msh-forecast --mountain <id> --models models.pkl --out ...` builds one mountain's forecast from its share, which holds exactly what downloading for it alone would (`tests/test_shared_models.py`).

## What the notes step does

For each source in the mountain's config, `notes` (for Mount St. Helens: the Cliff Mass blog feed, the Mount St. Helens Institute conditions report, and the WA State Parks pages for both sno-parks; NWAC is linked only, ADR-0002):

1. Fetch it with the site's User-Agent, take the main text (`scrape.py`, the only module that imports bs4), and cut it to 6,000 characters. The Institute's report is cut to the part between "Last update" and its climbing route section, which quotes NWAC, so NWAC's text is never sent.
2. Hash the text. If the hash matches `source_hashes.json` in the state, keep the note and make no call.
3. Otherwise make one Messages API request (`llm.py`, the only module that imports anthropic, and it takes the client as an argument): no tools, effort `low`, a fixed JSON reply of `text` and `date`.
4. Check the reply (`note_check.py`): the shape, a length limit, no markup, entities, links or control characters, a real date that is not in the future. Em dashes and double dashes become commas.
5. Replace the stored note only if the reply passed and its date is not older than the stored one. A failure keeps the old note, does not record the hash (so the next run tries again), and makes the exit status 1; the workflow carries on.

`notes.json` and `forecasters.json` in the state keep the old page's shapes, so `update.py`, `forecast.py` and the page read them unchanged. The page shows "Summary written by AI; check the source." under every note (`src/lib/settings.ts`).

## What the satellite step does

Plan 02: the mountain as it looks lately, from free Sentinel-2 images, seen from the header skyline's viewpoint (`scripts/mountain-setup.py`). Settings live in `satellite_settings.py`.

1. One search of the Earth Search catalog for every Sentinel-2 L2A pass over the mountain in the last 30 days (`satellite_search.py`), newest first.
2. For each pass, read the scene classification and cloud probability onto a 10 m grid 19.2 km square around the mountain's center (`MOUNTAIN_CENTER`, found by `scripts/mountain-setup.py` from the cone's shape; plan 03). Only if some pixel no newer pass filled is clear there, read the red, green, blue and shortwave infrared bands too, and fill those pixels, dropping "snow" whose snow index says it is cloud (`satellite_composite.py`). Each pixel ends up as its most recent clear view, marked with the pass it came from.
3. Read the grid's USGS 3DEP elevation from the folder given as `--elevation` (fetched once by `scripts/mountain-setup.py` and kept in the R2 bucket under `ground/<id>/`, never in git; the refresh's state job downloads it, and no refresh fetches it from USGS: the ground does not change) and render the composite over it from the viewpoint (`satellite_render.py`): one ray per image column, aimed so the summit sits in the middle, keeping only ground within 9 km of the mountain's center; the nearest ground covering each row shows, nothing below the nearest ground in view. Ground no pass saw clear is gray.
4. Write the image as a transparent WebP, with only a few rows of sky above the summit (the page sets its own gap above it), and `satellite.json`: when it was made, the image size, and each day's share of the ground in view (`passes`), plus the share no pass saw clear (`never_clear_share`). The page (`src/lib/satelliteView.ts`) words the line under the image from those.
5. Write the composite itself as the 3D view's top-down photo (`satellite_map.py`, plan 03): cut to the same 9 km circle, transparent outside it, as `satellite-map-1920.webp` (the grid's own 10 m pixels) and `satellite-map-960.webp` (half that, for phones), listed with their sizes under `maps` in `satellite.json`. It lies exactly over `public/terrain/heightmap.u16`, which covers the same grid.
6. If less than half the ground in view had a clear pass, write nothing and exit 1; the live images stay.

rasterio (GDAL) is the only raster library and only `satellite_files.py` imports it. It ships no type information, so `typings/rasterio/` declares the few calls the pipeline makes; extend it when the code calls something new. A run takes a few minutes, almost all of it reading the passes over the network.

## The checks

```sh
sh pipeline/scripts/check.sh
```

It stops at the first stage that fails and prints each stage's name: `uv lock --check`, `uv sync`, `ruff format --check`, `ruff check` (every rule, with the complexity ceilings), `basedpyright` (`typeCheckingMode = "all"`), `scripts/check_structure.py` (no module over 300 lines of code, no test that checks nothing or asserts inside an if, loop, try or match), and pytest under coverage (branch coverage, 90% floor). The tests never touch the network or Claude: the network is faked with fixtures in `tests/fixtures/` and the SDK's client gets a mock transport.

## The forecast and estimate code, and its golden tests

`forecast.py` and `update.py` moved from `reference/artifact-2026-12-02/tools/` and hold the forecast and sno-park estimate math, which changes only through a plan (`CLAUDE.md`). Plan 08 split them into typed modules under the same strict checks as the rest (Ruff, basedpyright, coverage and `check_structure.py`), with every byte they write unchanged: `forecast.py` and `update.py` are now the entry points, and the work is in `forecast_*.py`, `grib_read.py` (the only module that imports pygrib), `point_weather.py`, `period_summary.py`, `model_steps.py`, `snow_history.py`, `snow_data.py`, `nws_daily.py` and `depth_projection.py`. Their edits since the move: the site's User-Agent, the 10 second spacing of grib filter requests, the GRIB download folder, closing every file they open, a wind direction tie that no longer depends on chance (ADR-0019), reading each mountain's settings from its config, one model download shared by every mountain (`shared_models.py`), every kind of base (`park_estimate.py`), and their console lines going through logging. Nothing is excluded from the checks.

### The golden tests

`tests/test_golden.py` pins `forecast.json`, the forecast log and `data.json` byte for byte. `tests/fixtures/golden/` holds one real refresh recorded on 2026-12-05 at about 00:20 UTC: every response the two scripts fetched (`*-responses.json.gz`, base64 bodies keyed by request), the models' point data after download (`forecast-raw.json.gz`, datetimes as `$dt` and tuples as `$t`), and the scripts' fetchers' output on a few forecast hours (`forecast-fetched.json.gz`; the ECMWF step is a stand-in made of GFS messages, since real ECMWF fields are global and about 0.4 MB each). The goldens are what the scripts as they stood before plan 08 wrote from those inputs with the clock frozen, with only ADR-0019's one line changed and ADR-0021's chosen NWS grid cells patched in. The goldens are gzipped, outputs included: the commit hook runs Prettier on every `.json` file and would change their bytes, as it did on the first commit. A fourth test replays the forecast under three hash seeds and requires the same bytes.

A change that is meant to move a number goes through a plan and makes the goldens again from a fresh recorded run; a change that is not meant to move one must leave every byte the same.

## Layout

- `src/pipeline/settings.py`: every setting the new modules use that is the same for every mountain (User-Agent, URLs, the summary rules, the model, limits, file and field names). Each mountain's own settings, its written sources and their briefs among them, are its config's.
- `src/pipeline/notes.py`, `sources.py`, `scrape.py`, `llm.py`, `note_check.py`, `note_store.py`: the notes step.
- `src/pipeline/check.py`: the sanity checks.
- `src/pipeline/web.py`, `json_shape.py`, `request_spacing.py`: fetching, narrowing JSON, and the NOMADS spacing.
- `src/pipeline/satellite.py`, `satellite_settings.py`, `satellite_search.py`, `satellite_composite.py`, `satellite_render.py`, `satellite_map.py`, `satellite_files.py`: the satellite step.
- `typings/rasterio/`, `typings/pygrib/`: type stubs for the rasterio calls `satellite_files.py` makes and the pygrib calls `grib_read.py` makes.
- `src/pipeline/forecast.py`: the `msh-forecast` command. Moved from the artifact and split into the modules below without changing a byte (the golden tests, above):
  - `forecast_settings.py`: the forecast's settings (models, hours, addresses, units, thresholds).
  - `forecast_fetch.py`: its fetches, with retries and the NOMADS spacing. `grib_read.py`: GRIB fields read at points, the only module that imports pygrib.
  - `forecast_gfs.py`, `forecast_ecmwf.py`, `forecast_hrrr.py`, `forecast_nws.py`: each source read at every point. `model_steps.py`: the shape of what they return. `forecast_download.py`: every model's latest run in one download.
  - `point_weather.py`: a model's steps as weather at one elevation. `period_summary.py`: one model's numbers for a period, the range across models and how much they agree. `forecast_periods.py`: the summit's day and night periods and the sno-parks' days. `forecast_series.py`: the 3-hourly chart series.
  - `forecast_document.py`: forecast.json's numbers from one download. `forecast_text.py`: the forecast discussion and whether a base is open. `forecast_log.py`: the forecast log and its SNOTEL observations.
- `src/pipeline/update.py`: the `msh-update` command, moved and split the same way:
  - `update_fetch.py`: its fetches. `snow_history.py`: SNOTEL depths for the season and each station's latest. `nws_daily.py`: the NWS gridpoint forecast by day. `depth_projection.py`: a depth projected through the forecast, its range and its verdict. `snow_data.py`: data.json's stations and sno-parks.
- `src/pipeline/mountain.py`, `mountain_fields.py`, `mountain_read.py`, `mountain_read_notes.py`: one mountain's config (`mountains/<id>.json`), its types, its field names and the check of its shape.
- `src/pipeline/climo.py`: the stations' past seasons for `climo.json`, moved from the old page's `tools/climo_stations.py`. Run once a year after the season ends: `uv run --project pipeline python -m pipeline.climo --out r2/data/mt-st-helens/climo.json`, then upload it with `npx tsx src/scripts/ground/uploadGround.ts` (Peter runs that).
- `src/pipeline/shared_models.py`: one model download for every live mountain, and each mountain's share of it.
- `src/pipeline/park_estimate.py`: a sno-park's estimate from its config's fitted formulas.
- `tests/`, `tests/fixtures/`: the tests and their sample pages, feed and starting state.
- `scripts/check.sh`, `scripts/check_structure.py`: the checks.

## The workflow's dependency groups

The notes job installs only `anthropic` and `beautifulsoup4` (`uv sync --no-default-groups`), so numpy, pygrib and the dev tools never run next to the API key. The data job adds `--group forecast`, the satellite job `--group satellite` (numpy, rasterio). Locally, `uv sync` installs everything.
