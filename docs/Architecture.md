# Architecture

What the accepted decisions in `docs/hub/decisions/` add up to. Where this file and a decision disagree, the decision wins.

## The shape

Two halves that meet at a handful of JSON files. A Python pipeline, run twice a day by a GitHub Actions workflow that the Worker's Cron Trigger starts, fetches public weather and snow data, computes the sno-park estimates and the multi-model forecast, asks Claude to summarize four written sources, and writes `data.json`, `forecast.json`, `forecasters.json` and `notes.json`. A static Astro site, styled with Tailwind, reads those files in the browser and draws the charts. One Cloudflare Worker serves the site at `msh-weather.nodecreek.com`.

```
 GitHub Actions (workflow_dispatch, 2x a day)         Cloudflare
 ┌──────────────────────────────────────┐      ┌─────────────────────────────┐
 │ state job   download state/ from R2  │      │ R2 bucket msh-weather-data  │
 │ notes job   fetch 4 written sources  │      │  data.json, forecast.json,  │
 │             Claude API (key here     │      │  satellite.*, state/ (never │
 │             only), validate          │      │  served)                    │
 │ data job    forecast.py, update.py,  │ R2   └──────────────┬──────────────┘
 │             check.py                 │ up/down             │ DATA binding
 │ satellite   Sentinel-2 passes over   │ ───────────► ┌──────┴──────────────────────┐
 │             kept 3DEP terrain, image │              │ Worker msh-weather           │
 │ publish     upload data, then state/ │              │  /data/*: from the bucket    │
 └──────────────────────────────────────┘              │  everything else: the site   │
   fetches: NOMADS, ECMWF open data, api.weather.gov,  │  cron 12:52, 22:52 UTC:      │
   NRCS AWDB, NOHRSC, Forest Service, Earth Search,    │  start the workflow ─────────┼──► GitHub API
   the Sentinel-2 buckets                              └──────────────┬───────────────┘
                                                                     browsers
```

Since plan 08's stage D, `refresh.yml` downloads the weather models once for every live mountain (`mountains/live.json`) and then runs the jobs below once per mountain, side by side, from `refresh-mountain.yml`, each with its own state, data and images under the mountain's id in the bucket; one mountain failing keeps its live data and never blocks another. Its own `satellite` job renders the mountain from recent Sentinel-2 passes as `satellite.webp` with `satellite.json` (plan 02, ADR-0010). A `share` job then builds the site and screenshots its hidden `/share/` page with this run's data in headless Chromium, as `share.jpg`, the picture every page's Open Graph tags name (plan 07). Each run uploads its JSON to the R2 bucket `msh-weather-data` with a token that can write only there; the Worker answers `/data/*` from the bucket and everything else from its static assets (ADR-0007). The pipeline's state (the forecast log, both notes files and the source hashes) lives in the same bucket under `state/`, which the Worker never serves; a run downloads it first and uploads it last, and refuses to start from a missing file or to shrink the forecast log. The Worker's Cron Trigger starts each run through GitHub's workflow dispatch endpoint, with a token that can only start this repository's workflows (ADR-0016). Code reaches the site only through `npx wrangler deploy`.

## Layers

| Directory                                       | Holds                                                                                                                                                                   | May import                                                            |
| ----------------------------------------------- | ----------------------------------------------------------------------------------------------------------------------------------------------------------------------- | --------------------------------------------------------------------- |
| `pipeline/`                                     | The Python fetch and compute scripts and their tests                                                                                                                    | Python standard library, the pinned requirements; nothing from `src/` |
| `src/pages/`, `src/layouts/`, `src/components/` | The Astro page, its shell and its sections                                                                                                                              | `src/lib`, `src/client`                                               |
| `src/client/`                                   | Browser scripts: fetch this run's JSON, mount the charts, the season control                                                                                            | `src/lib`; the DOM                                                    |
| `src/lib/`                                      | Pure code: JSON shapes, chart geometry to SVG, and `settings.ts`, the one home of settings (site URL, data paths, verdict thresholds as the page shows them)            | Nothing outside `src/lib`; no DOM (`tsconfig.json` has no DOM types)  |
| `src/worker.ts`                                 | The Worker's entry; its logic is `src/lib/dataRoute.ts` (`/data/*` and `/terrain/*` from R2, the rest to the static assets) and `src/lib/refreshDispatch.ts` (the cron) | `src/lib`                                                             |
| `src/scripts/hub/`                              | The project record's lint and query command                                                                                                                             | `yaml`                                                                |
| `e2e/`                                          | Real browser tests                                                                                                                                                      | `@playwright/test`, `e2e/e2eSettings.ts`                              |
| `mountains/`                                    | One config per mountain (plan 08): its points, levels, stations, sno-parks and fitted estimates, read by the pipeline and the site                                      | Read by both halves; imports nothing                                  |
| `reference/`                                    | The old page and its scripts, frozen as of 2026-12-02                                                                                                                   | Never imported; read only                                             |
| `mockups/`                                      | Plain HTML design rounds                                                                                                                                                | Never imported                                                        |

These directories are planned by plan 01; each gets its README when it lands.

## Data

There is no database. The data model is the JSON the pipeline writes, in exactly the shapes the old page used (see `reference/artifact-2026-12-02/*.json`). Ground data, made once per mountain and remade only by hand, lives in the same R2 bucket, never in git (plan 08, stage B2): `climo.json` (past seasons, refreshed once a year by `climo_stations.py`), the 3D view's terrain and routes under `terrain/<id>/` (served at `/terrain/<id>/`), and the satellite step's elevation under `ground/<id>/` (never served; the refresh's state job downloads it). The scripts that make them write into the gitignored `r2/`, which mirrors the bucket's keys, and `src/scripts/ground/uploadGround.ts` checks and uploads them.
