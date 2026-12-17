---
id: ADR-0026
title: Score the estimate's misses each refresh, and change the math only by hand
status: accepted
date: 2026-12-17
decision-makers: [peter]
topics: [estimate, pipeline]
---

## Context

Every number the page shows comes from fixed rules: the fitted formula, the carry forward (ADR-0023), and the projection's three constants (new snow settles to 60%, 0.25 in of melt per degree above freezing, an inch of snow lost per inch of rain). Nothing measured how far off they are. Peter asked how to learn from the misses, and noted the data is messy: reports are rounded and roughly dated, stations glitch, refreshes fail (plan 10, R-0005).

## Options

1. **A scorecard each refresh, and retunes by hand through a plan** once there is enough data, adopted only if the new math beats the old on days it was not fitted to.
2. **Self-adjusting math:** each refresh nudges the constants toward the latest misses.
3. **A script run by hand now and then** in place of a step in the refresh.

## Outcome

Option 1 (Peter, 2026-12-17, when he said to do plan 10), as plan 10's four decisions:

1. No self-adjusting math. A rule that tuned itself would drift unseen, and one misread report would pull it off; the golden tests pin every number, so a change has to be deliberate.
2. The scorecard (`msh-score`, writing `state/scorecard.json`) runs in every refresh, so it is always current and a run that breaks it shows up the same day. It never fails the refresh.
3. The scorecard stays off the page until its numbers mean something (plan 10, task C, on Peter's word).
4. Its thresholds (rounding by wording, the echo share, the station spike, the depth bands, the retune minimums) are starting values in `pipeline/src/pipeline/score_settings.py`, revisited at the first retune.

## Consequences

A retune is its own plan, may start only when plan 10's minimums are met, and remakes the goldens from a fresh recorded run. The scorecard reads the station readings the refresh fetched that run, so it covers the current season only; last season's pairs lose their actuals when the season turns, which is acceptable while every retune minimum is reachable within one winter. Revisit if a retune needs more than one season of pairs.
