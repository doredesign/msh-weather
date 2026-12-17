---
id: ADR-0023
title: A recent reported depth, carried forward by the formula's change since, is the estimate; every refresh is logged
status: accepted
date: 2026-12-16
decision-makers: [peter]
topics: [estimate, pipeline, data-sources, ui]
---

## Context

The estimate came only from nearby SNOTEL stations, by formulas fitted to 33 Forest Service readings from 2013 to 2017, give or take 7 to 8 in. Two people on the ground now write a depth at the sno-park into their pages: the Forest Service's sno-park pages ("12/14/2026: ... about 8" of snow at Marble Mountain") and the Mount St. Helens Institute's conditions report ("about a foot"). On 2026-12-14 the formula said 12.6 in against the Forest Service's 8. Peter asked that a recent report be used when the snow has not changed much since, that each refresh say how its number was worked out, and that every refresh's inputs and outputs be kept so the misses can be measured later (plans 09 and 10). The plan's decisions were approved when Peter said to build plan 09 on 2026-12-16.

## Options

1. **Carry the newest usable report forward by the formula's change since its date.** The report is used as it is; the stations, which see storms and rain settle the snow, move it.
2. **Blend report and formula** with weights. Drags a fresh reading toward a formula that is off by 7 in on a typical day, and the weights would be a guess.
3. **Show the report beside the formula** and change nothing. Leaves the headline number knowingly wrong.

## Outcome

Option 1 (plan 09, "The rule"). A report is usable when it is no older than `REPORT_MAX_AGE_DAYS` (7), the formula moved less than `REPORT_MAX_CHANGE_IN` (6 in) either way since its date, and the formula can be worked out on both days; otherwise the formula stands. The depth is read from the page by a fixed pattern, never by Claude, so the number stays a formula over fetched data. With it, plan 09's decisions:

- The newest usable report wins; two on the same day are averaged and both listed.
- The give or take stays the formula's typical error until a season of reports can measure a better one.
- The verdict, the header, the share image and the projection's start follow the shown number; the season chart's line stays the formula's history, with reported depths drawn as dots.
- Every reported depth is kept in `state/reported_depths.json`, and every refresh appends its estimate, inputs and projection to `state/estimate_log.json`, kept for good (plan 10 reads both).
- Reading reports is its own step, `msh-reports`, in the data job, with no Claude call.
- How the number was worked out is structured data (`basis` in `data.json`), worded by the page; the page never parses prose from the pipeline.
- The info mark beside the estimate is new to the page, so it starts as mockups (`mockups/estimate-info/`), and its panel reuses the chart readout's look.

## Consequences

The headline number can jump when a report lands, and the line on the chart will sit away from today's number; the dots and the info mark explain both. A misread pattern could put a wrong report in charge for up to a week: the change limit catches storms, the phrase is shown beside the number, and plan 09's should-task warns when a report sits far from the formula. Revisit the two limits once plan 10's scorecard has a season of pairs, and the rule itself if Q-0020 finds the Forest Service reads its depth from the June Lake station.
