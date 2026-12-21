# Mt. St. Helens Weather & Snow

Snow at the Marble Mountain and Lone Butte sno-parks and weather on Mount St. Helens, refreshed twice a day. Live at https://msh-weather.nodecreek.com once plan 01 ships; until then the page is the Claude artifact saved in `reference/artifact-2026-12-02/`.

## Folders

| Folder                   | Holds                                                                                    |
| ------------------------ | ---------------------------------------------------------------------------------------- |
| `src/`                   | The Astro site (Tailwind), the Worker (`src/worker.ts`) and the project record's command |
| `pipeline/`              | The Python refresh scripts and their checks (`pipeline/README.md`)                       |
| `docs/`                  | `Architecture.md`, `Data-sources.md`, and the project record in `docs/hub/`              |
| `plans/`                 | Numbered plans and their table                                                           |
| `mockups/`               | Plain HTML design rounds; `mockups/look/index.html` lists the look variants              |
| `reference/`             | The old page, its data and its scripts as of 2026-12-02. Read only                       |
| `e2e/`                   | Real browser tests (Playwright)                                                          |
| `scripts/screenshot.mjs` | Headless phone, iPad and desktop screenshots of any page or file                         |

## Ground data

Each mountain's ground data is made once, by the scripts that fetch it from USGS and the Forest Service, and kept in the R2 bucket, never in git (plan 08, stage B2): the satellite step's 10 m elevation (`ground/<id>/`, never served), the 3D view's terrain and routes (`terrain/<id>/`, served at `/terrain/<id>/`), and past seasons (`climo.json`, served at `/data/climo.json`). The scripts write into `r2/`, a gitignored folder that mirrors the bucket's keys, and one command uploads it, after checking the 3D view's files (`src/lib/terrainChecks.ts`) and refusing if they fail. It writes to the real bucket, so Peter runs it; `--dry-run` checks and prints the uploads only.

```zsh
cd /Users/peter/personal/msh-weather && npx tsx src/scripts/ground/uploadGround.ts
```

One piece of ground data is kept in git, since it is small and a component imports it: the relief map and skyline under "Snow at the stations" (`src/assets/README.md`, made by `scripts/stations-ground.py`).

Upload before deploying a Worker that serves a new file, so the page never asks for one the bucket does not hold. The tests never read the real files: they draw a made-up mountain (`e2e/fixtures/terrain/`, made by `npx tsx src/scripts/ground/makeTestTerrain.ts`).

## Run it locally

```zsh
cd /Users/peter/personal/msh-weather && npm install
```

The page fetches each refresh's `data.json` and `forecast.json` from `/data/`, which the Worker (`src/worker.ts`) answers from the R2 bucket (ADR-0007). Past seasons (`/data/climo.json`) and the 3D view's ground (`/terrain/<mountain id>/`) come from the same bucket: they are made once per mountain and kept there, not in git (plan 08, stage B2; see Ground data below). To view the site with its Worker, fill the local copy of the bucket, then build and serve:

```zsh
cd /Users/peter/personal/msh-weather && node scripts/fill-local-bucket.mjs
cd /Users/peter/personal/msh-weather && npm run preview
```

and open http://localhost:8787. The script only ever writes the local copy (it passes `--local`); give it a folder to load a refresh run's output instead (`node scripts/fill-local-bucket.mjs <folder>`). The parts the page reads (`parts/<part>.json`, plan 11) come from the folder's own `parts/` when a run made them, otherwise the script splits its `data.json` and `forecast.json` with the pipeline's own `msh-parts` (it needs `uv` and the pipeline's environment, as for the pipeline's checks). The station readings (`parts/stations.json`, plan 14) come from the folder's `parts/` too, otherwise from the browser tests' sample (`e2e/fixtures/stations.json.gz`, real readings as of the saved data's day). The satellite view's files (the still, the two top-down photos and `satellite.json`) come from that folder when it has all of them, otherwise from the browser tests' sample in `e2e/fixtures/`. The ground data comes from `r2/` when you have it (below), otherwise past seasons from the old page's saved data and the 3D view from the tests' made-up mountain (`e2e/fixtures/terrain/`).

`npm run dev` (Astro's dev server, quicker for editing) has no Worker, so it reads `public/` instead. Copy the saved data there (the first command also writes the parts the page reads into `public/data/parts/`, split as above), and the ground data from `r2/` or the live site (all of it gitignored there):

```zsh
cd /Users/peter/personal/msh-weather && node scripts/copy-reference-data.mjs
cd /Users/peter/personal/msh-weather && npx tsx src/scripts/ground/fetchGround.ts
```

Add `?today=YYYY-MM-DD` to see the page as it would read on another date (the Climbers Bivouac callout shows for 14 days after the Forest Service's date), and `#climbing` for the climbing-season order. To look at the old page, serve its folder (its charts fetch their JSON, so `file://` won't do):

```zsh
cd /Users/peter/personal/msh-weather/reference/artifact-2026-12-02 && python3 -m http.server 8731 --bind 127.0.0.1
```

and open http://127.0.0.1:8731/index.html.

## The share image

The picture a link to the site shows (plan 07) is a screenshot of the hidden page `/share/`, made each refresh by the workflow's `share` job. To make one here from a refresh run's folder (it needs `data.json`, `forecast.json`, `satellite.json` and `satellite-map-1920.webp`):

```zsh
cd /Users/peter/personal/msh-weather && npm run build && node scripts/share-image.mjs <folder> <folder>/share.jpg
```

It uses the installed Chrome; `--chromium` uses Playwright's own Chromium with WebGL drawn in software, as on the runner.

## Checks

```zsh
cd /Users/peter/personal/msh-weather && npm run verify
cd /Users/peter/personal/msh-weather && npx playwright test
cd /Users/peter/personal/msh-weather && npm run deploy:check
```

`verify` chains typecheck, lint and tests. The browser tests run at phone width, iPad (WebKit) and desktop. `deploy:check` builds and runs `wrangler deploy --dry-run`.

To see what the pre-commit hook will say before committing, without touching git: `node scripts/check-commit.mjs --all` (everything uncommitted) or `node scripts/check-commit.mjs <files>` (just those). It copies what the commit would contain to a temporary folder and runs the hook's tasks there.

## Deploy (Peter runs this)

```zsh
cd /Users/peter/personal/msh-weather && npm run deploy
```

`wrangler.jsonc` pins `account_id` to the Cloudflare account that holds the nodecreek.com zone, so the deploy can't land in another account, and serves the Worker on the custom domain `msh-weather.nodecreek.com`.

## The project record

`npm run hub -- lint` checks the records in `docs/hub/`; `npm run hub -- q questions --status open` lists open questions.
