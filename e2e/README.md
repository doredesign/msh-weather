# e2e

Real browser tests, with Playwright. They sit outside `npm run verify`: they build the site and start a server of their own. `CLAUDE.md`, "Before reporting complete", says which changes owe a run.

```sh
npx playwright test                  # every spec, at all three widths
npx playwright test --project=phone  # one width
```

`page.spec.ts` checks the page on fixed data: every request for the parts (`data/parts/<part>.json`, plan 11) is answered from `reference/artifact-2026-12-02/`, split into parts once per test worker by the pipeline's own `msh-parts` (`src/scripts/refreshParts.ts`, so the specs need `uv` and the pipeline's environment), and `climo.json` from the same folder, with `page.route`, and the satellite view from `fixtures/` (`satellite.json` and `satellite.webp` from a real run on 2026-12-04, which `scripts/fill-local-bucket.mjs` also uses). The two top-down photos for the 3D view, `satellite-map-1920.webp` and `satellite-map-960.webp`, keep the real names but are a real run's photo shrunk to 480 and 240 px to keep the repo small; the `maps` list in `satellite.json` gives those sizes. `share.jpg` is a share image made by `scripts/share-image.mjs` from a satellite run on 2026-12-04 and the saved data; `scripts/fill-local-bucket.mjs` uses it too. The station readings (`data/parts/stations.json`, plan 14) are not split from the saved files: they come from `fixtures/stations.json.gz`, described below. `referenceData.ts` holds that routing for every spec, lets a spec change any part (`serveReferenceData(page, { estimate, forecast, notes, bivouac, stations })`) and answer one with a 404 (`servePartMissing`): `estimateMark.spec.ts` (plan 09) adds the `basis` and `reported_depths` the saved data predates, to check the give or take chip, its note and the reported depth key. `parts.spec.ts` checks that one part the page cannot parse or fetch shows a short line in its own sections while the rest draws (plan 11, stage E); `freshness.spec.ts` checks the stamps and the header line while a part is held back, and that they go once it is fresh (stage F); `leftOut.spec.ts` checks fields a part may leave out or null. `sharePage.spec.ts` checks the share image's page, at desktop only, since the image is made in Chrome; `linkPreview.spec.ts` checks every page's link preview tags.

## The station readings' sample

`fixtures/stations.json.gz` is a real stations part: what NRCS holds for the seven stations as of the old page's saved refresh, made by the refresh's own step with its clock set to 2026-12-02T22:56:00Z, a minute before the saved estimate, so no part reads as newer or held back beside the saved files. It was fetched on 2026-12-20, so its daily values are complete where a refresh that day would have found the newest ones missing. There is little snow in it (0 to 5 in). It is gzipped because Prettier would spread its lists over thousands of lines; `src/scripts/refreshParts.ts` unpacks it for the specs and for the local bucket. To make it again (two requests to NRCS):

```sh
cd /Users/peter/personal/msh-weather && uv run --project pipeline python -c "import datetime as dt; from pipeline.stations_part import main; raise SystemExit(main(['/tmp/msh-stations-sample'], clock=lambda: dt.datetime(2026, 12, 2, 22, 56, tzinfo=dt.UTC)))"
cd /Users/peter/personal/msh-weather && gzip -n -c /tmp/msh-stations-sample/parts/stations.json > e2e/fixtures/stations.json.gz
```

For the mess a storm makes (long gaps in hourly depth, newest daily values not yet filled in, a spike, a station gone quiet), `src/lib/testing/stations-2026-12-20.json.gz` is the part made from the answers NRCS gave on 2026-12-20 at 08:47 PST, refreshed 2026-12-20T16:47:00Z. A spec that serves it must move the other parts' `refreshed_utc` to that time too, or every other part reads as held back.

## What runs

`playwright.config.ts` builds the site with `astro build` and serves `dist/` through the Worker with `wrangler dev` on port `E2E_PORT` (`e2e/e2eSettings.ts`), inside the Workers runtime: the same files and asset rules a deploy uploads, not Astro's dev server. It never reuses a server that is already running.

Three projects, the widths every screen is checked at:

- `phone`: 390 px wide, installed Chrome (`channel: "chrome"`).
- `ipad`: 820 px wide, WebKit, Safari's engine. Playwright's WebKit is in the machine's Playwright cache; on a machine without it, `npx playwright install webkit` (it downloads a browser, so Peter runs it).
- `desktop`: 1280 px wide, installed Chrome.

Playwright's own Chromium is not used: it has failed to launch on this Mac, and installed Chrome works.

## Writing a spec

- **Reach for the screen the way a person does:** by role, label and visible text. Do not add a test id to a page when a label would do.
- **Wait on what the screen shows,** never on a fixed sleep.
- **The data is fixed for a test.** A spec that depends on today's numbers fails tomorrow. Serve a known data file, not the live one.
- **No retries and no `.only`.** The config refuses both. A test that fails one time in three is a failing test.
- **Name the bug a test holds,** in a comment above it.
