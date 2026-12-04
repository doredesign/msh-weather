# Architecture

What the accepted decisions in `docs/hub/decisions/` add up to. Where this file and a decision disagree, the decision wins.

## The shape

Two halves that meet at a handful of JSON files. A Python pipeline, run twice a day by a scheduled GitHub Actions workflow, fetches public weather and snow data, computes the sno-park estimates and the multi-model forecast, asks Claude to summarize four written sources, and writes `data.json`, `forecast.json`, `forecasters.json` and `notes.json`. A static Astro site, styled with Tailwind, reads those files in the browser and draws the charts. One Cloudflare Worker serves the site at `msh-weather.nodecreek.com`.

```
 GitHub Actions (schedule, 2x a day)                  Cloudflare
 ┌──────────────────────────────────────┐      ┌─────────────────────────────┐
 │ notes job   fetch 4 written sources  │      │ R2 bucket msh-weather-data  │
 │             Claude API (key here     │      │  data.json, forecast.json   │
 │             only), validate          │      └──────────────┬──────────────┘
 │ build job   forecast.py, update.py,  │ R2 upload           │ DATA binding
 │             check.py, commit state/, │ ───────────► ┌──────┴──────────────────────┐
 │             upload to R2             │              │ Worker msh-weather           │
 │ satellite   Sentinel-2 passes over   │              │                              │
 │             3DEP terrain, one image  │              │                              │
 └──────────────────────────────────────┘              │  /data/*: from the bucket    │
   fetches: NOMADS, ECMWF open data, api.weather.gov,  │  everything else: the site   │
   NRCS AWDB, NOHRSC, Forest Service, Earth Search,    └──────────────┬───────────────┘
   the Sentinel-2 buckets, USGS 3DEP
                                                                     browsers
```

Its own `satellite` job renders the mountain from recent Sentinel-2 passes as `satellite.webp` with `satellite.json` (plan 02, ADR-0010). Each run uploads its JSON to the R2 bucket `msh-weather-data` with a token that can write only there; the Worker answers `/data/*` from the bucket and everything else from its static assets (ADR-0007). Code reaches the site only through `npx wrangler deploy`.

## Layers

| Directory                                       | Holds                                                                                                                                                        | May import                                                            |
| ----------------------------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------ | --------------------------------------------------------------------- |
| `pipeline/`                                     | The Python fetch and compute scripts and their tests                                                                                                         | Python standard library, the pinned requirements; nothing from `src/` |
| `state/`                                        | Files the workflow commits back each run (forecast log, notes, source hashes)                                                                                | Data only                                                             |
| `src/pages/`, `src/layouts/`, `src/components/` | The Astro page, its shell and its sections                                                                                                                   | `src/lib`, `src/client`                                               |
| `src/client/`                                   | Browser scripts: fetch this run's JSON, mount the charts, the season control                                                                                 | `src/lib`; the DOM                                                    |
| `src/lib/`                                      | Pure code: JSON shapes, chart geometry to SVG, and `settings.ts`, the one home of settings (site URL, data paths, verdict thresholds as the page shows them) | Nothing outside `src/lib`; no DOM (`tsconfig.json` has no DOM types)  |
| `src/worker.ts`                                 | The Worker's entry; its logic (`/data/*` from R2, the rest to the static assets) is `src/lib/dataRoute.ts`                                                   | `src/lib`                                                             |
| `src/scripts/hub/`                              | The project record's lint and query command                                                                                                                  | `yaml`                                                                |
| `e2e/`                                          | Real browser tests                                                                                                                                           | `@playwright/test`, `e2e/e2eSettings.ts`                              |
| `reference/`                                    | The old page and its scripts, frozen as of 2026-12-02                                                                                                        | Never imported; read only                                             |
| `mockups/`                                      | Plain HTML design rounds                                                                                                                                     | Never imported                                                        |

These directories are planned by plan 01; each gets its README when it lands.

## Data

There is no database. The data model is the JSON the pipeline writes, in exactly the shapes the old page used (see `reference/artifact-2026-12-02/*.json`). `climo.json` (past seasons) is static and refreshed once a year by `climo_stations.py`.
