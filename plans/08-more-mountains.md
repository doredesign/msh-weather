# 08. More mountains: Rainier, Hood, Adams, Shasta and others, set up mostly by scripts

**Status:** In progress
**Blocked by:** Nothing for stages B and C. Stage D waits on the new domain.
**Lands in:** `mountains/` (new: one config per mountain), `pipeline/` (settings, `forecast.py` and `update.py` lifted to read the config, a regional fetch), `scripts/` (the setup scripts, generalized from `msh-terrain.py`, `msh-routes.py`, `msh-skyline.py`), `src/pages/`, `src/lib/settings.ts`, `src/lib/dataRoute.ts`, `.github/workflows/refresh.yml`, `docs/Data-sources.md`, `mockups/mountains/`, `e2e/`
**Last touched:** 2026-12-04, session 2026-12-04-08: golden tests, St. Helens as a config read by the forecast, estimate and check steps, picker mockups; Q-0013 (ADR-0018) and Q-0014 (Hood first) answered.

## Problem and approach

The site is about one mountain, and Mount St. Helens is written into it everywhere: the summit and sno-park coordinates and NWS grid cells in `forecast.py` and `update.py`, the six SNOTEL stations, the fitted estimate formulas, the NOMADS boxes, the Portland forecast discussion, the Climbers Bivouac page, the terrain grid and its center, the skyline viewpoint, the routes, the written sources Claude summarizes, and the page copy. Peter wants Rainier, Hood, Adams, Shasta and others done the same way, with scripts doing as much of the work as they can and AI used only where judgment or reading is needed.

The approach in three moves:

1. **Mount St. Helens becomes data.** Everything mountain-specific moves into one file, `mountains/mt-st-helens.json`, read by the pipeline and the site. Golden-output tests pin today's numbers first, so the move is proven to change nothing.
2. **A setup script drafts a new mountain from its summit.** `scripts/mountain-setup.py mt-rainier --summit 46.8529,-121.7604` fetches and works out everything a formula or a public API can answer, writes a draft config and the terrain files, and writes a report of what it found and what it could not decide.
3. **A short checklist finishes it,** where a person or a Claude Code session reads, picks and words things. Each mountain is then one config, one set of terrain files, and its rows in `docs/Data-sources.md`. No mountain gets code of its own.

### Who does what for a new mountain

| Step                                                                                             | Done by                        | How                                                                                                                                                                                              |
| ------------------------------------------------------------------------------------------------ | ------------------------------ | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------ |
| Terrain grid, heightmap, mountain center                                                         | Script                         | `msh-terrain.py`'s logic over USGS 3DEP, with the grid size from the config (Rainier needs a bigger square than St. Helens)                                                                      |
| Skyline and header viewpoint                                                                     | Script, checked by eye         | `msh-skyline.py`'s logic; the script proposes a viewpoint on the side the base is on, and writes a preview image                                                                                 |
| NWS grid cells for summit, mid and base; forecast office for the discussion                      | Script                         | `api.weather.gov/points/{lat},{lon}` answers both                                                                                                                                                |
| SNOTEL stations near the mountain, and whether one sits at the base                              | Script                         | NRCS AWDB station metadata, filtered by distance and elevation band, ranked; written as candidates with their season record length, and the nearest one's distance and height from each base     |
| Past seasons (`climo.json`)                                                                      | Script                         | `climo_stations.py`'s logic over the picked stations                                                                                                                                             |
| NOMADS boxes and the satellite grid's UTM zone                                                   | Script                         | Worked out from the summit and grid size; every mountain named so far is in UTM zone 10, which the script checks rather than assumes                                                             |
| Trails and roads in the circle                                                                   | Script                         | Forest Service EDW query by bounding box, as `msh-routes.py` does; writes every named trail as a candidate                                                                                       |
| Summit, mid and base points; which trails are the climbing routes; the base place in each season | Person, with a Claude session  | Read off the setup report and the map preview. Plain picks, a few minutes each                                                                                                                   |
| Written sources to summarize (conditions pages, grooming logs) and their terms                   | Claude session, Peter approves | Find the sources, read each one's terms and robots.txt, draft the `docs/Data-sources.md` row and the one-paragraph brief. Peter approves each row before any code fetches it (CLAUDE.md, Always) |
| Avalanche center                                                                                 | Claude session, checked        | Which center covers the mountain and its terms; NWAC stays link only (ADR-0002). Shasta's center is a different organization whose terms are not yet read                                        |
| Page copy (names, the base's description, level place names)                                     | Claude session, Peter reads    | Short, in a climber's words, drafted into the config                                                                                                                                             |
| Twice-daily refresh                                                                              | Script, with Claude summaries  | Unchanged in kind: every number from a formula over fetched data; Claude only summarizes the written sources, and only when their text has changed                                               |
| Checks                                                                                           | Script                         | `mountain-setup.py --check` validates a config against its shape, that every file it names exists, and that every source it fetches has a `docs/Data-sources.md` row                             |

### The snow at each base: measured, fitted, or neither

Marble Mountain needs an estimate because no station sits at the sno-park: its formula is fitted to 33 sno-park depths The Columbian printed from 2013 to 2017 (`update.py`, `est_marble`), and its typical error comes from that fit. Each new base falls into one of three cases, and the setup script sorts it:

1. **A station at the base:** the page shows its measured depth and no estimate, which is better than Marble Mountain gets. Paradise on Rainier has its own SNOTEL station (#679, 5,150 ft, checked 2026-12-04). Hood's Mt Hood Test Site station (#651, about 5,370 ft) is near Timberline; how near, the script measures.
2. **No station, but past depth readings we may use:** a Claude session searches for them; `scripts/fit-estimate.py` fits the formula the way Marble Mountain's was fitted (least squares against same-day SNOTEL depths, leave-one-out error) and writes it and its typical error into the config.
3. **Neither:** Q-0013. Proposed: the nearest stations' measured depths, named, with their elevations and 7-day projections, which `update.py` already works out per station. A search found no station at Cold Springs on Adams; Shasta's stations near Bunny Flat are the Mount Shasta Avalanche Center's, whose terms are not yet read.

### What makes it cheap to run

- **NOMADS requests do not grow with mountains.** `forecast.py` already asks the grib filter for a small box per forecast hour (lines 213 and 323). One box from Shasta to Rainier at 0.25 degrees is still small, so the 66 spaced requests stay 66, and every mountain's points are read from the same files. ECMWF's open data is downloaded by field for the whole globe already, so it does not grow either.
- **The slow, independent steps run side by side.** The workflow fetches the models once, then a matrix job per mountain does the notes, the satellite view and the checks. One mountain failing keeps that mountain's live data and does not block the others.
- **Claude calls grow only with written sources that changed,** as now (the hash check in `notes.py`).
- Storage per mountain is a few satellite images and JSON files in the R2 bucket.

## Decisions

Proposed; Peter accepts or changes them.

1. **One codebase, one Worker, one refresh workflow, one bucket, and one site with a page per mountain at `/peak/<mountain>`** (Peter, ADR-0017). The mountain id is the URL slug (`mt-st-helens`) and names the mountain everywhere: config file, bucket keys, data paths. Lone Butte's page moves under St. Helens' (`/peak/mt-st-helens/lone-butte`). Peter is considering `terraforecast.com` as the name; until it is settled the code takes the site's address from one setting.
2. **One config file per mountain** in `mountains/`, JSON, checked against one shape on both sides (`src/lib/dataShapes.ts`, `pipeline/src/pipeline/json_shape.py`). It is the one home of that mountain's settings; the code keeps the settings that are the same for all (thresholds, models, User-Agent).
3. **Bucket keys and data paths gain the mountain id:** `data/<id>/data.json`, `state/<id>/forecast_log.json`. If the site is live by then, Mount St. Helens' current keys are copied once (a command Peter runs) and the old `/data/data.json` path is answered for a while.
4. **The old address forwards.** Once the new site is live, `msh-weather.nodecreek.com` answers with a permanent redirect to `/peak/mt-st-helens` on it, and its `/lone-butte` to Lone Butte's new address, so shared links keep working.
5. **The estimate math moves only under golden-output tests.** Stage B records a full run's raw inputs as fixtures and pins `forecast.json` and `data.json` byte for byte before `forecast.py` and `update.py` read anything from the config. This is the "later step" `pipeline/README.md` already names.
6. **Mount St. Helens' special parts become optional config blocks,** not special cases in code: the second sno-park page (plan 04), the Climbers Bivouac status, the winter and climbing season bases. A mountain without them simply has no such block.
7. **Routes come from the land manager's own data.** Forest Service EDW covers Hood, Adams, St. Helens and Shasta (national forests, to be confirmed by the setup script's query). Rainier, and Lassen if it is added, are national parks, so their routes need the National Park Service's trail data: a new source, with its row in `docs/Data-sources.md` before any fetch.

## Read first

- `docs/Architecture.md`, `pipeline/README.md`, `src/lib/README.md`
- `pipeline/src/pipeline/forecast.py` lines 40 to 80 and `update.py` lines 30 to 90 (the hard-coded points, stations and formulas)
- `scripts/msh-terrain.py`, `scripts/msh-skyline.py`, `scripts/msh-routes.py`
- Plans 03, 04 and 07, whose pieces each become per mountain

## Tasks

### A. The shape of the site

**Must**

- [x] Q-0012 answered and recorded: one site, a page per mountain at `/peak/<mountain>` (ADR-0017).
- [ ] The site's name and domain (Peter is considering `terraforecast.com`), bought and pointed at the Worker by Peter.
- [x] Mockups of how a reader picks a mountain and moves between them, 3 to 5 layouts in `mockups/mountains/`, linked from one `index.html` table. Peter picks. Peter leans to layout 4, names in the sky, for now (ADR-0020).

### B. Mount St. Helens as data (no visible change)

**Must**

- [x] Golden-output tests: a recorded run's raw inputs in `pipeline/tests/fixtures/`, and `forecast.json` and `data.json` pinned exactly. Proved by pipeline/tests/test_golden.py (fixtures in tests/fixtures/golden/; a coefficient or level changed in the config makes it fail).
- [x] `mountains/mt-st-helens.json` and its shape, checked in Python and TypeScript. Proved by pipeline/tests/test_mountain.py and src/lib/mountainConfig.test.ts.
- [ ] `forecast.py`, `update.py`, `notes.py`, the satellite step and `climo_stations.py` take the mountain's config; the golden tests still pass unchanged. The two files then come under the strict checks like the rest.
  - [x] `forecast.py`, `update.py` and `check.py` read the config; the estimate formulas live in it, applied by `park_estimate.py`. Proved by pipeline/tests/test_golden.py, test_park_estimate.py, test_check.py.
  - [ ] `notes.py`: the written sources and their briefs into the config.
  - [ ] The satellite step: `MOUNTAIN_CENTER` and `MSH_SCENE` into the config, together with stage C's terrain work (the msh-*.py scripts read them too).
  - [ ] `climo_stations.py` (still only in `reference/`) moved into the pipeline, reading the config.
  - [ ] `forecast.py` and `update.py` under the strict checks: split into typed modules under 300 lines, and a gate patch to `pyproject.toml` and `scripts/check_structure.py` for Peter removing their exclusions.
- [ ] The site builds its pages from the config at `/peak/<mountain>` (`src/pages/peak/[mountain]/`), with St. Helens' pages unchanged in the browser tests apart from their address.
- [ ] The site's address in one setting, used by the page, the share image tags and the pipeline's User-Agent; `docs/Data-sources.md` updated when the name changes.
- [ ] The old address's redirects (decision 4), with tests.
- [ ] Data paths and bucket keys with the mountain id; `dataRoute.ts` and its tests; `scripts/fill-local-bucket.mjs`.

### C. The setup script

**Must**

- [ ] `scripts/mountain-setup.py <id> --summit lat,lon`: terrain, heightmap, center, skyline and viewpoint, NWS points and office, SNOTEL candidates, NOMADS box, trail and road candidates; writes the draft config, the terrain files and `mountains/<id>/setup-report.md`. Generalized from the three `msh-*.py` scripts, which then go.
  - [x] The data part: NWS points and office, SNOTEL candidates and each base's sort, NOMADS boxes, the UTM zone 10 and NWS coverage checks, the draft config and `setup-report.md`. Proved by scripts/test_mountain_setup.py; run on Mount Hood (`mountains/mt-hood.json`, a draft the reader refuses until its checklist is done).
  - [ ] Where each mountain's ground data lives: R2 rather than git, Peter's lean (Q-0018). Settle before Hood's terrain is made.
  - [ ] The terrain, heightmap, center, skyline, viewpoint and routes, generalized from the msh-*.py scripts, which then go. Needs per-mountain choices first (contour heights for the center fit, the grid size rule, the 3D view's radius).
  - [ ] The config shape gains a way to say a base's snow is measured or from the nearest station (today `parks` requires a fitted estimate, so Hood's draft has none).
- [x] `--check`: the config's shape, every file it names, and a `docs/Data-sources.md` row for every source it fetches. Proved by scripts/test_mountain_setup.py (`python3 -I scripts/test_mountain_setup.py`).
- [x] For each base, the nearest station's distance and height difference, sorting it into measured, fitted or neither. Proved by scripts/test_mountain_setup.py (ADR-0018's rule; what counts as at the base is Q-0015).
- [ ] Run on St. Helens, it reproduces today's terrain files and config (the test that the generalizing lost nothing). The config part is done (summit, office, grid cells, stations, GFS box; the HRRR box comes out tighter but still holds every point); the terrain part waits on the terrain task.

**Should**

- [ ] `scripts/fit-estimate.py`: fits a base's estimate from past depth readings and same-day SNOTEL depths, and prints the formula and its leave-one-out error. Run on The Columbian's 33 readings, it reproduces Marble Mountain's formulas.

### B2. Ground data in R2, not git (Q-0018)

Peter, 2026-12-04: data belongs in R2; test fixtures stay in git. The ground files are made once per mountain by the setup scripts and change only when they are made again, so they go to the bucket under the mountain's id and leave the repo.

| File                                                    | Today               | In R2 at                                                                   | Read by                                                                                           |
| ------------------------------------------------------- | ------------------- | -------------------------------------------------------------------------- | ------------------------------------------------------------------------------------------------- |
| `elevation-10m.u16.gz`, `elevation-10m.json` (5.7 MB)   | `pipeline/terrain/` | `ground/mt-st-helens/` (never served)                                      | the satellite job, through the state job (the only job with an R2 key), as an artifact            |
| `terrain.json`, `heightmap.u16`, `routes.json` (0.9 MB) | `public/terrain/`   | `terrain/mt-st-helens/`, served at `/terrain/mt-st-helens/*` by the Worker | the page's 3D view; the share job fetches them from the live site, as it does the satellite files |
| `climo.json` (0.2 MB)                                   | `public/data/`      | `climo.json`, served at `/data/climo.json` like the other data             | the page; the share job from the live site                                                        |

**Must**

- [x] The Worker serves `/terrain/<id>/<file>` from the bucket (a fixed list of files, as `/data/` has), and `climo.json` from the bucket; `wrangler.jsonc` sends `/terrain/*` and all of `/data/*` to the Worker first. Tests in `dataRoute.test.ts`. Proved by src/lib/dataRoute.test.ts and `npm run deploy:check`.
- [x] The page reads `terrain/mt-st-helens/` (one setting); the per-mountain address comes with the `/peak/<id>` move. Proved by e2e/page.spec.ts (the 3D view tests, routed at `terrain/mt-st-helens/`).
- [ ] The refresh: the state job also downloads `ground/<id>/` and hands it to the satellite job as an artifact; `msh-satellite --elevation <folder>`; the share job fetches the three terrain files and `climo.json` from the live site before it builds. Shown to Peter before it is built (CLAUDE.md, Scope).
- [x] `scripts/msh-terrain.py` and `scripts/msh-routes.py` write to `ground/<id>/` (gitignored) and print the `wrangler r2 object put` commands for Peter; the checks the unit tests ran on the real files (crater rim height, routes on the ground, climbing routes end at their top) run there, before anything is uploaded. Built as: the scripts write into `r2/` (mirroring the bucket's keys) and `src/scripts/ground/uploadGround.ts` runs the checks and uploads. Proved by src/lib/terrainChecks.test.ts and a `--dry-run` on St. Helens' real files, which pass.
- [x] Tests without the real files: `mountain3d.test.ts` and the browser tests use a small made-up cone in `e2e/fixtures/terrain/` (a few KB), not St. Helens' 0.9 MB. Proved by src/lib/terrainChecks.test.ts and `npx playwright test` (97 passed); the cone is 52 KB.
- [x] Local viewing: `scripts/fetch-ground.mjs` copies the served files from the live site into `public/` (gitignored) for `npm run dev`, and `fill-local-bucket.mjs` loads them for `wrangler dev`. No key needed, since they are public. Built as `src/scripts/ground/fetchGround.ts` (from `r2/` when present, else the live site); run on this Mac.
- [ ] The files leave git: `git rm` in Peter's commit, after the upload. They stay in git's history (rewriting history is not worth it for 7 MB).

**Order, so the live 3D view never breaks:** (1) Peter uploads the files to R2 (printed commands, from the current files); (2) Peter deploys the Worker, which serves `/terrain/` and `climo.json` from the bucket; (3) Peter commits and pushes, which removes the files from git and changes the refresh. A deploy before the upload would serve no terrain.

### D. The first new mountain (waits on Q-0013 and Q-0014)

**Must**

- [ ] The pilot mountain from the setup script, the checklist above and Peter's approval of its source rows.
- [ ] The refresh: one model fetch for all mountains, a matrix job per mountain, each publishing on its own. Stop and show Peter the workflow change before building it (CLAUDE.md, Scope).
- [ ] Screenshots of the pilot's pages at phone, iPad and desktop widths, shown to Peter before its browser tests are final.

### E. The rest

**Must**

- [ ] Each remaining mountain on Q-0014's list, one at a time, through the same steps. Each adds a config, terrain files and source rows, and no code.

## Done when

- [ ] Mount St. Helens' numbers are unchanged, proven by the golden-output tests.
- [ ] Each mountain on the list has its pages, refreshed twice a day, with every number from a formula and every source credited.
- [ ] A new mountain needs no code: the setup script, the checklist and a config.
- [ ] `npm run verify`, `sh pipeline/scripts/check.sh` and `npx playwright test` pass.

## Left out on purpose

- **A fitted estimate where no station and no past readings exist.** Those bases show the nearest stations' measured depths instead (Q-0013).
- **Scraping access status pages for every mountain,** like the Climbers Bivouac status. Each is a one-off parser on a page that can change; added per mountain only if Peter asks.
- **An AI step in the refresh that writes numbers or picks sources.** AI works at setup time, in a session, where Peter reviews it; the refresh stays formulas plus summaries.
- **Mountains outside UTM zone 10 or outside NWS coverage.** Every one named so far is inside both; the setup script refuses the rest rather than half-supporting them.
- **A share image per mountain** (plan 07). Follows once plan 07 lands; one setting per mountain.

## Log

- 2026-12-04: Written from Peter's ask. Nothing built. Q-0012 (site shape), Q-0013 (snow at bases without past readings) and Q-0014 (which mountains, which first) opened.
- 2026-12-04: Q-0012 answered: one site, a page per mountain at `/peak/<mountain>`; Peter is considering `terraforecast.com` (ADR-0017). Corrected the snow section: it was first written as if no other base had a record, which had not been checked; a search found Paradise has its own SNOTEL station, so each base is now sorted into measured, fitted or neither. Q-0013 rewritten to match.
- 2026-12-04: Peter answered Q-0013 (the nearest SNOTEL station only within 10 miles, 1,000 ft, or 500 ft for Cascade bases below 4,000 ft, and on the same side; ADR-0018, after a research pass that found no published cutoff) and Q-0014 (Hood is the pilot). Built: a real refresh recorded and replayed through the pre-plan-08 scripts as golden fixtures; `mountains/mt-st-helens.json` with its shape checked in Python (`mountain.py`, `mountain_read.py`) and TypeScript (`mountainConfig.ts`); `forecast.py`, `update.py` and `check.py` reading it, with the estimate formulas as config applied by `park_estimate.py`, every byte of forecast.json, the log and data.json unchanged. Found and fixed: a period's wind direction was picked by chance on a tie between models (ADR-0019, proposed). Five picker layouts in `mockups/mountains/` for Peter. Held: the site's move to `/peak/<id>` and the new data paths wait on Peter's layout pick and the domain, since moving them alone would change the live site's addresses before there is a front door; the satellite step waits on stage C's terrain work. Stage C's setup script handed to a parallel session.
- 2026-12-04: Stage C's data part built by a subagent: `scripts/mountain-setup.py` (standard library only), `--check`, 28 tests on recorded responses, and a real run on Mount Hood. Timberline sorts as nearest station (Mt Hood Test Site, 0.7 mi, 559 ft lower). Unfinished fields in a draft are `{"draft": ...}` objects so the reader refuses them. Found: Lone Butte's grid cell differs from what api.weather.gov now answers (Q-0016); NOHRSC now carries Sheep Canyon (SHPW1) though the config says it has no NOHRSC id; what counts as a station at the base is open (Q-0015). Terrain generalization not started.
- 2026-12-04: Peter leaned to layout 4, names in the sky, for now (ADR-0020); answered Q-0015 (a station is at the base within 1 mile and 500 ft, as the script has it) and Q-0016 (Lone Butte keeps PQR/143,122, the cell nearer its height). Added to the setup script: each base's NWS grid cell height against the base, flagged past 300 ft with the neighbor closest in height (4 tests, recorded answers trimmed to the height). It found Climbers Bivouac read from Marble Mountain's cell, 990 ft below it (Q-0017), and flagged Timberline's cell (400 ft above; PQR/143,89 is 147 ft above). The site's move to `/peak/<id>` can now start from layout 4.
- 2026-12-04: The first commit's hook ran Prettier on the three golden outputs (forecast.json, the log, data.json) and broke the byte-for-byte tests on main. They are now gzipped like the other fixtures, the same bytes as before; the tests read them through `golden_bytes`.
- 2026-12-04: Peter answered Q-0017 (the Bivouac uses PQR/134,130) and asked that no point's NWS cell be looked up at run time again (ADR-0021). Every point and station now has its cell in the config, chosen once by height (own cell unless more than 300 ft off, then the neighbor closest in height): Bivouac PQR/134,130, June Lake PQR/136,128, Swift Creek PQR/136,131; the reader refuses a missing one; forecast.py and update.py no longer call `/points`. The setup script writes the chosen cells into a draft for every base and candidate station. The goldens were made again from a fresh recorded run, through the pre-plan-08 scripts with the chosen cells patched in. The forecast log's SNOTEL request now uses the UTC date (what GitHub's runners always used), so the tests no longer depend on the machine's time zone.
- 2026-12-04: Peter: data belongs in R2, test fixtures stay in git (Q-0018, ADR-0022). Built stage B2: the Worker serves `/terrain/<id>/*` and `climo.json` from the bucket; the refresh's state job downloads the elevation for the satellite job (`msh-satellite --elevation`), the share job takes the terrain and past seasons from the live site; the terrain scripts write into the gitignored `r2/`; `uploadGround.ts` checks and uploads; the tests draw a 52 KB made-up mountain. St. Helens' files moved from `pipeline/terrain/`, `public/terrain/` and `public/data/climo.json` into `r2/` on this Mac, for Peter to upload. Left: the upload, the deploy and the commit, in that order, then the first refresh run with the new workflow.
