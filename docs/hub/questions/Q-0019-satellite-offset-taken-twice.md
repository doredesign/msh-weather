---
id: Q-0019
title: Fix the satellite view taking Sentinel-2's reflectance offset out twice, which turns forest black?
status: open
ask: [peter]
raised: 2026-12-07
topics: [satellite]
---

Found while building the year video (`scripts/msh-year.py`, session 2026-12-07-02). Element 84's copy of Sentinel-2 L2A already has the 0.1 reflectance offset of processing baseline 04.00 taken out: its items say `"earthsearch:boa_offset_applied": true`, and on the pass of 2025-07-28 (S2B_10TES_20250728_0_L2A) forest reads a median of 144 in red, 345 in green and 3207 in near infrared, a red reflectance of 0.014 with no offset and -0.086 with it. `pipeline/src/pipeline/satellite_composite.py` subtracts `REFLECTANCE_OFFSET` (-0.1) again, so every pixel darker than 0.1 reflectance, which is nearly all forest, shows black, snow is 0.1 darker than it is, and the snow index used against cloud is computed on shifted values. The year video's first render, which used the page's `add_pass` unchanged, had forest at 0 of 255; with the offset dropped (and a display gamma of 2.4) forest shows dark green.

Proposal: a regression test showing forest at 0, then set the offset to 0 (or read it from each item's `raster:bands`, which say -0.1 even though it is applied, so not that), and look at the still, the top-down photos and the share image again at phone, iPad and desktop widths. It changes how the live page looks, so it waits for Peter. Until then the page keeps the dark rendering.
