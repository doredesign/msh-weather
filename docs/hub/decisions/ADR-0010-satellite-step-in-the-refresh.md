---
id: ADR-0010
title: The satellite view runs as its own refresh job with rasterio alone, and publishes only when half the ground in view was clear
status: proposed
date: 2026-12-03
decision-makers: [peter]
topics: [pipeline, data-sources, architecture]
---

## Context

Plan 02 stage B moves the stage A test (`scripts/satellite-test.py`) into the refresh. Stage A used rasterio, pyproj and Pillow, ran as one script, and always wrote an image. The refresh already has three jobs (ADR-0009), and the satellite step needs none of their secrets.

## Options

1. **A `satellite` job beside `notes` and `data`, read-only, no secrets; rasterio is its only new dependency** (it also does the map projection through GDAL and writes WebP), in a `satellite` dependency group. The publish job uploads its files only when they exist.
2. Run it as a step inside the `data` job. One job fewer, but a slow or failing satellite read would hold up or fail the data.
3. Keep pyproj and Pillow as in stage A. Two more dependencies for things rasterio already does.

## Outcome

Option 1, by the session building it after Peter said "do plan 2". Also decided:

- **Publish rule:** the image is written only when at least half the ground in view had a clear pass in the last 30 days (`MIN_SEEN_CLEAR_SHARE`); otherwise the step exits 1, the job goes on, and the live image stays.
- **Age data, not age words:** `satellite.json` holds each day's share of the ground in view and the share never seen clear; the page writes the age line from those.
- **Fixed stage A's bottom-edge smear:** ground below the nearest ground in view is now left transparent instead of repeating that ground's color down the image (the gray bar Peter saw), with a regression test.
- **rasterio's types:** it ships none, so `pipeline/typings/rasterio/` declares the calls the pipeline makes, instead of ignore comments.

## Consequences

The data publishes even when the satellite step fails. A run adds about 2 minutes in its own job. Earth Search is best effort with no guarantee, so an outage only means a stale image. The image is 1600 px wide; the mockups show it slightly soft across a desktop header on a 2x screen, though the 10 m source pixels limit how much a wider render would add.
