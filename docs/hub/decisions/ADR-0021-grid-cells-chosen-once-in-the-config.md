---
id: ADR-0021
title: Every point's NWS grid cell is chosen once, by height, and kept in the config
status: accepted
date: 2026-12-04
decision-makers: [peter]
topics: [forecast, pipeline]
---

## Context

The NWS forecast is issued per grid cell, about 1.5 miles square, for the cell's own ground height. The config named a cell for the summit and the two sno-parks, but the refresh asked api.weather.gov which cell the rest sat in on every run: Climbers Bivouac and all six SNOTEL stations. The Bivouac (3,700 ft) landed in Marble Mountain's cell, whose ground is 2,710 ft (Q-0017); June Lake's cell is 730 ft below it and Swift Creek's 437 ft below. For Lone Butte Peter had already kept the neighboring cell nearer its height (Q-0016).

## Options

1. **Look each cell up every run** (as before): no choice is ever recorded, and a place can sit in a cell far from its height.
2. **Choose each cell once, by a fixed rule, and keep it in the config.**

## Outcome

Option 2 (Peter, 2026-12-04: "use PQR/134,130 for bivvy. also don't ask which square every time for any point. find it once, thoughtfully, and remember which one to ask about going forward").

The rule: the cell the place sits in, unless that cell's ground is more than 300 ft above or below the place; then the neighboring cell closest to its height. The summit keeps its own cell (a cell's ground is always far below a summit; the pipeline moves the forecast's temperature to each level's height). `scripts/mountain-setup.py` applies the rule and writes the chosen cells into a new mountain's draft; the config reader refuses a point or station without one.

Mount St. Helens' changes: the Bivouac PQR/134,130 (3,691 ft), June Lake PQR/136,128 (3,478 ft), Swift Creek PQR/136,131 (4,446 ft). Lone Butte keeps PQR/143,122. The other points and stations keep the cells they had.

## Consequences

- The NWS forecasts at the Bivouac, June Lake and Swift Creek change: rain, snow, snow level and wind come from a cell at their height. Marble Mountain's and Lone Butte's estimates do not change (they use station depths, not these forecasts). The golden tests were made again from a fresh recorded run.
- A refresh makes fewer requests (no `/points` lookups) and cannot silently move to another cell if NWS redraws its grid; if a kept cell stops answering, that point's NWS line fails loudly.
- The 300 ft limit is judgment (Q-0016 rejected 475 ft); revisit if it picks badly somewhere.
