# 07. A share image: the turned mountain, made each refresh

**Status:** In progress
**Blocked by:** Nothing to build. The last ticks wait on a refresh run (Peter triggers it) and a deploy.
**Lands in:** `mockups/share-image/` (stage A), `src/pages/share.astro`, `src/layouts/BaseLayout.astro`, `src/lib/` (settings and the meta tags), `scripts/share-image.mjs`, `.github/workflows/refresh.yml` (a `share` job; the publish step), `src/lib/dataRoute.ts`, `scripts/fill-local-bucket.mjs`, `e2e/`, `docs/Data-sources.md`
**Last touched:** 2026-12-04, stages A to C built (session 2026-12-04-06); waiting on the first refresh run to prove the runner draws WebGL. The tags and the Worker route built (session 2026-12-04-06).

## Problem and approach

A link to the site, pasted into a text, Slack or Facebook, shows no picture: the page has no Open Graph tags at all, only a title and a description. Peter wants the preview to carry a still of the 3D mountain, as it looks lately.

The approach in one line: each refresh renders a 1200 by 630 page built for the purpose, with the real 3D view from a chosen angle, in headless Chrome, and publishes the screenshot beside the satellite images as `/data/share.jpg`; every page's `<head>` points at it.

- **Why a screenshot of the real 3D view.** The image should look like the mountain on the page: the same three.js scene, the same blurred edge, the same photo of the day. Drawing it a second way (in Python, in the satellite step) would mean a second renderer to keep in step with the first.
- **Where it runs.** A new `share` job in the refresh workflow, after `data` and `satellite`, with no secrets and a read-only token like them: `npm ci`, install Playwright's Chromium, `astro build`, then `scripts/share-image.mjs` opens `/share/` from the build and this run's files (served from disk by the script through Playwright's request routing, so no server or port) and writes `share.jpg`. The publish job uploads it with the rest, or keeps the live one if the job failed. This run's files are in the workflow before anything is published, so the image always matches the data it went out with.
- **What is on it.** Settled by mockups in stage A. The starting idea: the header's alpenglow sky, the mountain turned to the angle Peter picks, the site's title, one line of the day (the Marble Mountain estimate and its verdict), the date, and the Copernicus credit. The credit has to be on the image itself: a preview on Facebook has no caption under it, and the Copernicus legal notice requires "Contains modified Copernicus Sentinel data [year]" on modified data.
- **One address.** `og:image` is `https://msh-weather.nodecreek.com/data/share.jpg`, always. Each platform keeps its own copy of a preview for a while (how long, per platform, not checked), so an old share can show an older picture; the date on the image says which day it is.

## Decisions

1. **How the image is made.** Each refresh, in GitHub Actions, from the real 3D view, as above (Peter, 2026-12-04, "for now"; Q-0009). Other options weighed:
   - **Once, by hand, on this Mac,** committed to `public/`. No new job, no numbers on it, and the snow on it never changes. The cheap version if a fresh picture is not worth a job.
   - **In the satellite step, in Python.** No browser in the workflow, but a second renderer that will drift from the three.js view.
   - **Cloudflare Browser Rendering.** Cloudflare is the default vendor, but its docs say nothing about WebGL, one community report says it has no GPU and screenshots of WebGL pages are slow, and the free plan allows 10 minutes of browser time a day. The workflow already holds this run's files before publishing, so the job fits there better.
2. **Which image each page shows.** Proposed: both pages share the one image for now; a Lone Butte image with its own estimate is a should.
3. **A failed share job keeps the live image,** like the satellite step. The script fails, rather than publishing, when the 3D view does not reach ready (WebGL missing in the runner falls back to the still on the page; a share image of the still is not what this plan is for).
4. **JPEG, 1200 by 630, at 1x.** Every platform reads JPEG; its size is measured and reported, not assumed.

## Read first

- `src/components/SiteHeader.astro`, `src/client/mountain3dStart.ts` and `src/lib/mountain3d.ts` (the 3D view, its opening camera and its ready signal, `data-mountain3d=ready`)
- `.github/workflows/refresh.yml` (the jobs, and how publish handles the satellite files)
- `src/lib/dataRoute.ts` (`PUBLISHED_FILES`)
- `docs/Data-sources.md` (the Copernicus and 3DEP credit rows)

## Tasks

**A. The look (must)**

- [x] 3 to 5 layouts in `mockups/share-image/`, linked from one `index.html` table, built from screenshots of the real 3D view at two or three angles. Each shown at full size and at the size a phone shows a preview (about 500 px wide), since the words must still read there. Peter picks a layout and an angle.
  - Four layouts, three angles each. Peter picked layout 1 from the south-southeast, with the Copernicus notice as the only credit (Q-0010, Q-0011). The mockups now show that angle only.

**B. The page and the tags (must)**

- [x] `src/pages/share.astro`: the picked layout at exactly 1200 by 630, `noindex`, linked from nowhere, with routes off ~~and the camera from `SHARE_IMAGE` in `settings.ts` (turn, tilt, zoom)~~. Words come from the pure code the header already uses (`readouts.ts`, `format.ts`). Proved by e2e/sharePage.spec.ts and src/lib/shareImage.test.ts.
  - No camera setting: the angle Peter picked is the 3D view's opening view, so the page uses `openingView` as the header does, and the two stay in step. The words come from `src/lib/shareImage.ts` over `format.ts` and `pageText.ts`.
- [x] The Open Graph and Twitter tags in `BaseLayout.astro`, from one pure function in `src/lib/` with a unit test: `og:title`, `og:description`, `og:url`, `og:type`, `og:site_name`, `og:image` with its width, height, type and alt, and `twitter:card` as `summary_large_image`. Proved by src/lib/linkPreview.test.ts and e2e/linkPreview.spec.ts.
- [x] The Worker serves `share.jpg` (added to `PUBLISHED_FILES`, test first); `scripts/fill-local-bucket.mjs` and `e2e/fixtures/` get one. Proved by src/lib/dataRoute.test.ts (failed with 404 first); `e2e/fixtures/share.jpg` made by `scripts/share-image.mjs`.
- [x] Browser tests: both pages carry the tags with an absolute image address ~~that answers 200 as `image/jpeg`~~; `/share/` at 1200 by 630 reaches ready, with the title and credit inside the frame and nothing overflowing. Proved by e2e/linkPreview.spec.ts and e2e/sharePage.spec.ts.
  - Struck: the browser tests' Worker reads a local bucket the tests do not fill, and the type is set by the publish step's upload, so no browser test can prove it. The Worker serving the name is unit tested; the live address answering 200 as `image/jpeg` is Peter's check after the first refresh (`curl -I`), under Done when.

**C. Made each refresh (must)**

- [x] `scripts/share-image.mjs`: opens the build's `/share/` with this run's data, waits for the 3D view to be ready, writes `share.jpg`, prints its size with a timestamp, and fails with the reason when the view falls back to the still. Uses Chrome (`channel: "chrome"`) on this Mac and Playwright's Chromium on the runner. Run by `node scripts/share-image.mjs`, so no `package.json` change. Proved by running it on this Mac (70 KB, about a second to draw with Chrome; about 10 s with WebGL in software, the same picture); its failure path by e2e/sharePage.spec.ts (no WebGL, no satellite view).
- [ ] The `share` job and the publish step's upload (`image/jpeg`), with `continue-on-error` so it can never stop the data going out. Whether WebGL draws in the runner's headless Chromium without a GPU is unverified (it may need SwiftShader switched on with a flag); the first run Peter triggers proves it, and the job's time is measured then.
  - Built: the job uses Playwright's Chromium with SwiftShader switched on (`--use-angle=swiftshader --enable-unsafe-swiftshader`), which drew the same image in Chrome on this Mac. A run with no new satellite view takes the live one from the site. Unticked until a run has drawn on the runner (R-0003).
- [x] `docs/Data-sources.md`: the Copernicus and 3DEP rows note the share image, with the credit on it.

**Should**

- [ ] Lone Butte's page gets its own image with its own estimate (`share-lone-butte.jpg`).

## Done when

- [ ] A link to the site pasted into a text or Slack shows the mountain from the refresh before (Peter's check after a deploy).
- [x] The image carries the Copernicus credit and its date. Proved by e2e/sharePage.spec.ts.
- [ ] `npm run verify` and `npx playwright test` pass, and one refresh run has published `share.jpg`.

## Left out on purpose

- A new address for each refresh's image (so platforms always fetch the newest) through the Worker rewriting the page's `<head>`: more moving parts in the Worker for a picture that already carries its date.
- A picture for each section or a picture per link.
- Animated or video previews.
- Routes drawn on the share image.

## Log

- 2026-12-04: Written from Peter's ask. Nothing built. Checked: the page has no Open Graph tags; Cloudflare Browser Rendering documents no WebGL support, and its free plan is 10 minutes of browser time a day.
- 2026-12-04: Peter answered Q-0009: made by each refresh, for now. Stage A can start.
- 2026-12-04: Stage A built: four layouts from three angles of the real 3D view, on a satellite run made on this Mac (Q-0010 asks for the pick). Built ahead of the pick: the link preview tags (`src/lib/linkPreview.ts`) and the Worker serving `share.jpg`. The share image's settings are in `src/lib/shareImageSettings.ts`, since `settings.ts` is at its length limit; the camera setting joins them. The 3D view cannot zoom past its opening view on a wide screen, so the share image frames the mountain at about the header's scale.
- 2026-12-04: Peter picked the angle from the south-southeast and asked for the credit line at the bottom to go. Mockups changed to match. Q-0011: the Copernicus notice asks for the credit on modified data, and a preview shows the image with nothing around it.
- 2026-12-04: Q-0011 answered: the credit stays, as the Copernicus notice only, "Contains modified Copernicus Sentinel data [year]" (no terrain credit). On the share page its year or years come from the passes shown, as the header's credit does (`satelliteCredit` in `src/lib/satelliteView.ts`).
- 2026-12-04: Peter picked layout 1 (Q-0010). Built the share page, its words (`src/lib/shareImage.ts`), the script, the `share` job and its upload, the fixture image and the browser tests. The 3D view takes `hasRoutes: false`, so the share page fetches no routes. The camera is the opening view, so no camera setting. Software WebGL (SwiftShader) drew the same picture as the GPU in Chrome on this Mac; whether the runner's Chromium does is R-0003.
