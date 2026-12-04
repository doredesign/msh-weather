---
id: ADR-0003
title: The look builds on round 1's variant 02, with the old mountain chart kept and weather on the mountain first
status: accepted
date: 2026-12-03
decision-makers: [peter]
topics: [ui]
---

## Context

Nine look variants (`mockups/look/`) were built. Peter's notes of 2026-12-03: none is great; 02 is the easiest to read.

## Options

The nine variants of round 1, and parts of each.

## Outcome

- 02's type and colors, with 09's indigo to alpenglow header colors.
- Weather on the mountain is the main attraction and comes first after the header; snow depth this season and latest reports rank below it.
- The old page's mountain chart stays as built (freezing level, wind direction, the precipitation bars); only its colors change, with 05's snow, mix and rain colors because they are easier to tell apart.
- An elevation selector (the old mountain diagram, 08's picker treatment) instead of three next-24-hours cards; room kept for an avalanche rating per elevation band.
- The 7-day sno-park forecast keeps the old day cards, not a table, with 06's weather icons.
- The desktop section menu marks the section on screen; a phone menu is to be found by experiment (round 2, `mockups/look-2/`).
- A closed Climbers Bivouac is loud only for about two weeks after it changes; after that, a quiet line.
- Not taken: 07's mountain hero (not accurate enough), 08's colors.

## Consequences

Pass 1 of the port reuses the old meteogram, elevation picker and 7-day card code with new colors rather than redrawing them. The phone menu choice is still open (Q-0003).
