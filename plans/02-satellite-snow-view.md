# 02. The mountain as it looks now, from satellite images

**Status:** In progress
**Blocked by:** Peter's deploy and the first scheduled refresh that publishes a satellite view.
**Lands in:** `pipeline/` (a new composite and render step), `docs/Data-sources.md`, the header
**Last touched:** 2026-12-04, the photo loads as a plain image, with a stale note (session 2026-12-04-03).

## Problem and approach

Peter wants the page to show the mountain as it looks lately: recent satellite imagery laid correctly over the real terrain. Two things make it hard. Most winter days are cloudy, and to the eye cloud and snow are both white.

- **Cloud versus snow.** In shortwave infrared (about 1.6 µm) snow is dark and cloud is bright. Sentinel-2's processed product (L2A) ships a per-pixel scene classification with snow, cloud, thin cirrus and cloud shadow classes built on that difference; Landsat 8 and 9 carry similar flags. We also compute the snow index ourselves and drop "snow" that the SNOTEL depths at that elevation contradict.
- **Mostly cloudy.** No single clear day is needed. Each pixel takes its most recent clear pass in the last few weeks, and the page states how old the view is ("From Nov 28; north side from Nov 21").
- **Draping it.** Render one still image per refresh: the composite laid over the USGS 3DEP elevation grid, seen from the header skyline's viewpoint (`scripts/msh-skyline.py`), so it lines up with the drawing. No 3D library in the browser.

## Decisions

1. **Still image or interactive 3D?** Proposed: a still image rendered in the refresh job. An interactive model (three.js or MapLibre terrain) is far more code and weight; revisit only if the still image earns its place.
2. **Which satellites?** Proposed: Sentinel-2 L2A first (10 to 20 m, a pass every few days), Landsat 8 and 9 added if stage A shows too few clear passes.
3. **Where it shows.** Proposed: decided after stage A, from the test image. Candidates are the header (in place of the flat skyline) or a section of its own. Five layouts in `mockups/satellite-view/`. Peter, 2026-12-04: layout 1, the header, with the readouts allowed over the sky (Q-0005, ADR-0011).

## Read first

- `docs/Data-sources.md` (add the satellite rows before any fetch)
- `scripts/msh-skyline.py` (the viewpoint and elevation grid to reuse)
- Plan 01's refresh workflow, which stage B joins

## Tasks

**A. Test on this Mac (must)**

- [x] Check and record the license and credit for Sentinel-2 (Copernicus) and Landsat, and a way to read Sentinel-2 with no account. Proved by the rows in `docs/Data-sources.md` (2026-12-03): both free; Sentinel-2 L2A reads anonymously from the AWS Open Data bucket.
- [ ] For Landsat, find a free download route that needs no account (only if Sentinel-2 alone falls short). Not needed so far: the Dec 2026 runs had 92% of the view from one Sentinel-2 pass.
- [x] Fetch every Sentinel-2 L2A pass over the mountain in the last 30 days, cropped to the skyline's elevation grid. Proved by `scripts/satellite-test.py` and its output in `mockups/satellite-test/` (2026-12-03).
- [x] Mask cloud, cirrus and cloud shadow with the scene classification, check snow with the snow index, and build a most-recent-clear-pixel composite with a matching age layer. Proved by `scripts/satellite-test.py` and its output in `mockups/satellite-test/` (2026-12-03).
- [x] Render the composite over the elevation grid from the skyline viewpoint, the same scale across and up. Proved by `scripts/satellite-test.py` and its output in `mockups/satellite-test/` (2026-12-03).
- [x] Show Peter the image, the dates it draws on, and how much of the mountain is older than 7 and 14 days. Peter, 2026-12-03: "AWESOME".

**B. In the refresh (only if Peter wants it after A)**

- [x] Move the steps into `pipeline/` with tests (masking, compositing and age on small synthetic grids) and run them in the refresh job. Proved by `msh-satellite`, its tests and the `satellite` job in `.github/workflows/refresh.yml` (2026-12-04, `npm run verify` passing).
- [x] Publish the image and its age line with the rest of the refresh's data, and show it where decision 3 lands. Proved by the publish job's upload, the Worker test, and the browser tests in `e2e/page.spec.ts` (2026-12-04).
- [x] Credit line on the page. Proved by the browser test that reads "Contains modified Copernicus Sentinel data 2026." under the photo, and the footer's data line (2026-12-04).

## Done when

- [x] Peter has seen the stage A image and said yes or no. Peter, 2026-12-03: "AWESOME".
- [ ] If yes: the refresh publishes a new image each run, the page shows it with its age and credit, and `npm run verify` and the pipeline checks pass.

## Left out on purpose

- Interactive 3D, until a still image proves worth it.
- Radar satellites (they see through cloud but look nothing like a photo) and daily coarse snow maps (500 m pixels are too coarse for one mountain).

## Log

- 2026-12-03: Written. Nothing run yet.
- 2026-12-03: Checked that both image sources are free (Peter required it). Sentinel-2: Copernicus legal notice read; anonymous read of the AWS bucket works and has November 2026 passes. Next: stage A test run.
- 2026-12-03: Stage A run. 15 passes in 30 days; only Dec 2 was mostly clear (89% of the mountain), most others 0 to 3%. Median pixel age 1 day, 7.9% older than 14 days, 1.3% never clear. Raw reflectance with a gamma curve keeps snow texture (the ready-made color layer clipped it). Known flaws: dark forest in low December sun, a stray gray column at the bottom edge. Next: Peter's look at `mockups/satellite-test/index.html`.
- 2026-12-03: Peter saw stage A and wants it. Stage B (into the refresh) is next once plan 01's refresh job exists; where it shows (decision 3) is still open.
- 2026-12-03: Stage B started (ADR-0010). `msh-satellite` is in `pipeline/` with tests, runs as its own job in the refresh, and the Worker serves its two files. Fixed stage A's bottom-edge smear (the gray column), regression test first. Live run: 2 min, 37 KB, 92% of the view from Dec 2. Not ticked: `npm run verify` stops at basedpyright until Peter applies `/Users/peter/personal/msh-weather-gate-patches/02-satellite-dependencies.patch` and relocks. Five layouts for decision 3 in `mockups/satellite-view/` (Q-0005). Next: the page, once both land.
- 2026-12-04: Peter applied the patch and picked layout 1 with less space above the summit (Q-0005). The pipeline keeps 8 rows of sky instead of 140; the header shows the photo once it loads, with the date line and credit, and keeps the drawing when nothing is published. Unit and browser tests pass at three widths. Left: the deploy and a scheduled run that publishes, then the last Done when box.
- 2026-12-04: Deployed. The live header showed the dark-mode drawing because no refresh had run the satellite job yet, and the 12:52 UTC scheduled run never started. Fixed the dark-mode flash with a regression test first: the photo is now a plain image of the last published view, the drawing shows only when none exists, and the line under the photo says when the view has not been updated for over a day (ADR-0013). Peter started a refresh by hand; its satellite job succeeded.
- 2026-12-04: Run 47410262436 (started by hand) passed but wrote no satellite view: the USGS elevation service answered "504 Gateway Time-out", and the satellite job is allowed to fail, so the page kept the old still and the 3D view had no top-down photo. Fixed, regression test first: the elevation is asked again after 15, 30 and 60 s (`DEM_RETRY_WAITS_S`) before the run gives up on this refresh's view.
- 2026-12-04: Peter: the ground is static, so fetch it once and keep it. The refresh no longer fetches elevation at all: `scripts/msh-terrain.py` writes the 10 m grid to `pipeline/terrain/elevation-10m.u16.gz` (5.9 MB, decimeters) and the satellite step reads it (`satellite_terrain.py`), test first. The retries added earlier today are gone with the fetch. The still from the kept grid matches the fetched one (0.5% of pixels differ by more than 8 levels, from rounding to the decimeter).
