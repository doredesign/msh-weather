---
id: ADR-0005
title: Bottom tabs on phones, snow depth above the forecasters, and every drawing of the mountain from real elevation data
status: accepted
date: 2026-12-03
supersedes: ADR-0004
decision-makers: [peter]
topics: [ui, data-sources]
---

## Context

Peter's notes on round 2 of the look (`mockups/look-2/`), 2026-12-03, and his follow-up the same day to use the skyline for the elevation picker too. Replaces ADR-0004, which had the picker as a cross-section.

## Options

Round 2's four phone menus (chip bar, bottom tabs, section title, jump button); a drawn mountain or one taken from data or a photo.

## Outcome

- Phones get round 2's B: a bottom tab bar with More.
- Winter order: snow depth this season moves above what forecasters are saying.
- Any drawing of Mount St. Helens comes from USGS 3DEP elevation data (`scripts/msh-skyline.py`): the header uses the skyline a camera sees from about 22 km south-southeast, the elevation picker the same skyline with summit, mid-mountain (6,000 ft on Monitor Ridge), Climbers Bivouac and Marble Mountain Sno-Park marked where they project from their real places on the ground. (A true-scale cross-section was tried first; Peter preferred the skyline.) No hand-drawn mountains. A photo was the other route; public domain data avoids a license.
- The header is to be less busy (round 3 tries three ways), and the elevation picker shows each fact once.

## Consequences

The port ships `msh-skyline.py` output as a static file; it changes only if the viewpoint or the cross-section line does. The footer credits the U.S. Geological Survey.
