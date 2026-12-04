---
id: ADR-0015
title: The main page's second header readout is picked by fixed rules in priority order
status: accepted
date: 2026-12-04
decision-makers: [peter]
topics: [ui, forecast]
---

## Context

With Lone Butte on its own page (ADR-0014) the winter header had one sno-park for two readouts. Peter (Q-0007): new snow coming suits early season only; the slot should show what matters most for the weather and the time of year, for skiers, snowmobilers and climbers (plan 05).

## Options

1. **One anchor readout that stays put, and one picked by fixed rules in priority order.**
2. Both readouts change with conditions.
3. A scoring or weighting scheme across candidates.

## Outcome

Option 1 (Peter approved plan 05, 2026-12-04). Winter: Marble Mountain's depth, then the first of rain on the snow, high summit wind, big snow coming, fresh snow, a warm-up; otherwise the snow coming. Climbing season: the Bivouac while it is news, otherwise the summit wind; then new snow or rain up top, a warm-up, a calm dry day; otherwise today's defaults. Thresholds are first guesses in `READOUT_RULE`, for Peter to tune from `mockups/readouts/`. "Not enough snow to ride" is left out (Peter: a judgment call the estimate can't back).

## Consequences

A reader always finds the depth in the same place. Sun needs the NWS sky cover added to the pipeline; avalanche danger needs NWAC's written permission (ADR-0002, Q-0002). Neither is built.
