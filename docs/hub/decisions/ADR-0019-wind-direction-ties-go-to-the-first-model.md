---
id: ADR-0019
title: A forecast period's wind direction breaks ties by model order, not by chance
status: proposed
date: 2026-12-04
decision-makers: [claude]
topics: [forecast, testing]
---

## Context

Plan 08 pins forecast.json byte for byte with golden-output tests before the forecast code reads the mountain's config. Replaying one recorded run three times gave three different files. Each period's wind direction is the most common one across the models, picked with `max(set(dirs), key=dirs.count)`; when the models split evenly, the pick depended on the order of a set of strings, which Python changes in every process. On the 2026-12-04 run 13 periods came out differently between two replays (S or SSE, NW or WNW, SE or ENE). A reader could see the direction change between two refreshes of the same data.

## Options

1. **The first model in model order wins a tie** (`max(dirs, key=dirs.count)`): GFS, ECMWF, ECMWF AI, HRRR, then NWS. One of the answers the old code could already give.
2. **The mean wind vector's direction.** Better on paper, but a new formula, and the forecast math changes only through a plan.

## Outcome

Option 1: the smallest change that makes the output repeatable. `tests/test_golden.py` runs the same inputs under three hash seeds and requires the same bytes; it failed before the change and passes after.

## Consequences

The goldens were made from the pre-plan-08 scripts with only this one line changed. Peter may prefer the mean vector; that would be a plan's change with new goldens.
