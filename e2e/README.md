# e2e

Real browser tests, with Playwright. They sit outside `npm run verify`: they build the site and start a server of their own. `CLAUDE.md`, "Before reporting complete", says which changes owe a run.

```sh
npx playwright test                  # every spec, at all three widths
npx playwright test --project=phone  # one width
```

`page.spec.ts` checks the page on fixed data: every request for `data/*.json` is answered from `reference/artifact-2026-12-02/` with `page.route`, and the satellite view from `fixtures/` (`satellite.json` and `satellite.webp` from a real run on 2026-12-04, which `scripts/fill-local-bucket.mjs` also uses). The two top-down photos for the 3D view, `satellite-map-1920.webp` and `satellite-map-960.webp`, keep the real names but are a real run's photo shrunk to 480 and 240 px to keep the repo small; the `maps` list in `satellite.json` gives those sizes. `share.jpg` is a share image made by `scripts/share-image.mjs` from a satellite run on 2026-12-04 and the saved data; `scripts/fill-local-bucket.mjs` uses it too. `mountains.spec.ts` checks every other live mountain's page, on Mount Hood's run from 2026-12-07 (`fixtures/mt-hood/`, gzipped) laid over each mountain's own keys by `mountainData.ts`, and Hood's nearest station words exactly once Hood is live; `frontDoor.spec.ts` checks the front door, built once two or more mountains are live. Both skip what is not live yet, so they hold for any count. `sharePage.spec.ts` checks the share image's page, at desktop only, since the image is made in Chrome; `linkPreview.spec.ts` checks every page's link preview tags.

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
