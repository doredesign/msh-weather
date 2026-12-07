---
id: ADR-0025
title: Each mountain's ground (center fit, grid, views' radius, heightmap, viewpoint) comes from rules that give St. Helens' values back
status: proposed
date: 2026-12-05
decision-makers: [claude]
topics: [architecture, pipeline, ui]
---

## Context

Plan 08, stage C: `scripts/msh-terrain.py`, `msh-skyline.py` and `msh-routes.py` were generalized into `scripts/mountain-setup.py`. Their St. Helens settings were hand picked: contours at 1,500 to 2,250 m for the center fit, a 9,600 m half wide grid, a 9 km circle for the views, a 30 m heightmap, and a viewpoint 22 km south-southeast at 1,000 m. Peter left the per-mountain rules to the session. Rainier is much bigger than St. Helens; Hood is less round.

## Options

For each choice, a fixed value (St. Helens' own), or a rule from the mountain's shape and its bases.

## Outcome

Rules, each chosen so it gives St. Helens' values back exactly:

- **Center fit contours:** 0.59 to 0.88 of the summit's height, six steps, rounded to 50 m (not fixed heights, which would miss a taller or lower cone).
- **The views' radius:** the first 1 km ring round the summit whose median ground is no higher than the next ring's (where the cone meets the country around it), at least the farthest base plus 1 km, at most 15 km (not a fixed 9 km, nor the bases alone).
- **The grid:** the radius plus 600 m, in 300 m steps.
- **The heightmap:** the finest multiple of 10 m that keeps it at most 640 cells across (the 3D view's budget), not a fixed 30 m.
- **The viewpoint:** 2.45 radii out on the line from the summit through the main base, the eye 100 m above the ground there, rounded to 100 m, 16 degrees each side. St. Helens keeps its hand placed viewpoint (the rule lands 47 m from it); the setup script reports both.
- Per-mountain picks that neither the pipeline nor the site reads (climbing routes and their names, landmarks, a person's own route lines) live in `mountains/<id>/setup.json`; each mountain's skyline in `mountains/<id>/skyline.json` (small, read at build time, so in git).

Proved on St. Helens: the heightmap, the 10 m elevation and the skyline come out byte for byte the same, the terrain and routes files value for value, and the fit lands 0.2 m from the config's center (USGS's ground has not moved: 0 cells differ).

## Consequences

- Hood: radius 10 km, grid 10.8 km, 40 m heightmap, center 295 m south-southwest of the summit point; its contours fit a cone loosely (rms 89 to 346 m, St. Helens 56 to 132), which the report says.
- Adams and Shasta reach the 15 km cap; Rainier comes out near 12 km. Revisit the cap when one of them is set up and its 3D view is seen.
