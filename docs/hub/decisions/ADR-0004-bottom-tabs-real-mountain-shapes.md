---
id: ADR-0004
title: Bottom tabs on phones, snow depth above the forecasters, and every drawing of the mountain from real elevation data
status: superseded
superseded-by: ADR-0005
date: 2026-12-03
decision-makers: [peter]
topics: [ui, data-sources]
---

## Context

Peter's notes on round 2 of the look (`mockups/look-2/`), 2026-12-03.

## Options

Round 2's four phone menus (chip bar, bottom tabs, section title, jump button); a drawn mountain or one taken from data or a photo.

## Outcome

- Phones get round 2's B: a bottom tab bar with More.
- Winter order: snow depth this season moves above what forecasters are saying.
- Any drawing of Mount St. Helens comes from USGS 3DEP elevation data (`scripts/msh-skyline.py`): the header uses the skyline a camera sees from about 22 km south-southeast, the elevation picker a true-scale cross-section from Marble Mountain Sno-Park to the crater. No hand-drawn mountains. A photo was the other route; public domain data avoids a license.
- The header is to be less busy (round 3 tries three ways), and the elevation picker shows each fact once.

## Consequences

The port ships `msh-skyline.py` output as a static file; it changes only if the viewpoint or the cross-section line does. The footer credits the U.S. Geological Survey.
