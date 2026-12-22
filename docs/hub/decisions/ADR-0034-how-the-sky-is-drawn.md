---
id: ADR-0034
title: How the sky is drawn on the 7-day cards and in "Weather on the mountain"
status: accepted
date: 2026-12-21
decision-makers: [peter]
topics: [ui]
---

## Context

Plan 15 puts the sky on the page from the five forecasts (ADR-0032). Six mockups were made on real numbers in `mockups/sky/`. Peter's notes over several rounds settled the look on variant 6 (`6-both-sections.html`): "ok that works".

## Options

1. **The sky only on a dry day's chip** (variant 1): almost no sky in a stormy week.
2. **One big icon a day, a strip of daylight** (variants 2 and 4): not picked.
3. **The sky under the weekday on every card, and in "Weather on the mountain" by day and night** (variants 3, 5 and 6).

## Outcome

Option 3, as variant 6 draws it:

1. **7-day cards:** a line under the weekday on every card. On a wet day it holds the icon for what falls, and the chip below keeps only its words. On a dry day it holds the sky's icon and word (sunny, mostly sunny, partly sunny, mostly cloudy, cloudy).
2. **"Weather on the mountain" chart:** a row of icons over the days, one for each day and one for each night (two a day, for now), the chart moved down to fit them, each group centered on its daylight or night and slid just enough not to overlap. No line in the chart's key.
3. **Each level's card:** one icon for the next 24 hours: what falls if any of it is wet, otherwise the day's sky.
4. **The each-forecast table:** a Sky row with each forecast's word and percent.
5. **Wet:** the page's own icon for what falls, with no cloud ("we all know it's cloudy when snowing"): a snowflake with a V near the tip of each arm, a raindrop, or the two set diagonally for rain and snow. The same icons are proposed for the 7-day chip, so the page draws each kind of weather one way.
6. **Dry:** a sun by day and a moon at night, in the NWS's day and night words, with cloud added in five steps; three new colors (`cloud`, `cloud-back`, `cloud-edge`) and `moon` beside the sun's.
7. **A split:** the two icons with a slash and no words.

## Consequences

The settled look is the spec for plan 15's stage D. Morning and afternoon (three icons a day) are left for later; the mockup's data still holds them. How many forecasts on each side make a split stays open in plan 15 (decision 4).
