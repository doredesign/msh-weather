---
id: ADR-0018
title: A base with no station of its own shows the nearest SNOTEL station only within 10 miles, 1,000 ft and on the same side
status: accepted
date: 2026-12-04
decision-makers: [peter]
topics: [estimate, ui, data-sources]
---

## Context

Plan 08 sorts each new mountain's base into measured (a station at the base), fitted (past depth readings to fit a formula to, as Marble Mountain has), or neither. Q-0013 asked what the page shows for neither. Peter leaned to the nearest stations, but only where one is close enough to mean something, and asked what limits the research supports.

What the research found (session 2026-12-04-08): no published rule or operational product sets a distance or elevation cutoff for using a station's reading at a point. Kongoli and Smith (2023, Frontiers in Earth Science) put the correlation of snow depth falling to 1/e over about 461 m (1,500 ft) of height in western North American mountains; a Colorado study they cite (Liu et al. 2015) used only stations within 300 m (1,000 ft). Sproles et al. (2013, HESS) put the Oregon Cascades' rain-snow zone at 1,300 to 3,900 ft. On a volcano the side matters as much: June Lake (south side of St. Helens) has a 40 in April 1 median, Spirit Lake (north side, about the same height, 8 miles away) 1 in (NRCS AWDB medians, pulled by the session, not a published study). The 10 mile limit and the side rule are judgment, not sourced.

## Options

1. **10 miles, 1,000 ft (500 ft for Washington and Oregon Cascade bases below 4,000 ft), same side within 60 degrees.**
2. **Looser: 15 miles and 1,500 ft, same side.**
3. **10 miles and 1,000 ft without the side rule.**

## Outcome

Option 1 (Peter, 2026-12-04). A station passes when it is within 10 miles in a straight line, within 1,000 ft of the base's elevation (500 ft for a Washington or Oregon Cascade base below 4,000 ft), and its bearing from the summit is within 60 degrees of the base's. It may be above or below the base; the smallest height gap wins. One rule everywhere for now.

## Consequences

- The page names the station and says how far and how much higher or lower it is ("station 740 ft higher, 1.5 mi away"), and never calls it the base's depth. A base with no passing station shows no snow number.
- Applied to the list on 2026-12-04: Timberline on Hood passes (Mt Hood Test Site, 0.7 mi, 580 ft lower) and Paradise on Rainier has its own station; Cold Springs on Adams fails (nearest 13 mi and 1,300 ft lower); Bunny Flat on Shasta has no SNOTEL within 58 mi (a California state sensor at Sand Flat is close, but it is a new source needing its own row in docs/Data-sources.md first).
- The setup script (plan 08, stage C) applies the rule and writes each base's sort into its report.
- Revisit if a mountain outside the Pacific-influenced Cascades is added: the limits may need to differ by snow climate.
