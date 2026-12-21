---
id: Q-0025
title: May the forecast's correction for each source's bias update itself each refresh, which ADR-0026 turned down for the estimate?
status: open
ask: [peter]
raised: 2026-12-20
topics: [forecast, pipeline, architecture]
---

Plan 13, stage D2 corrects each source's temperature (and later precipitation) at the base level and the sno-parks for how far it has run off the SNOTEL stations' measurements. There are two ways to hold that correction, and the choice shapes the stage:

1. **A fixed table, set by hand through a plan,** as ADR-0026 requires of the estimate's formula and constants. Nothing drifts, and the goldens stay simple. But a source's bias moves with the weather pattern within weeks and with each model upgrade (GFS 17 is due in late 2027), so a table set in December is stale by spring.
2. **A running average, worked out each refresh from the source log:** new bias = most of the old one plus a little of the latest miss, kept per source, station and lead day. This is what the National Weather Service's own blend does, and it is the form the research measured: a week or two of history is enough for temperature, about 40 days for precipitation.

ADR-0026's reasons against self-adjusting math were drift nobody sees and one misread report pulling a rule off. Here the truth is an instrument read every hour at six stations, not a rounded report written once a week, and both risks can be bounded: a cap on any correction, a minimum number of pairs before one applies, plan 10's spike rule on the readings, and the correction in use written into each refresh's log. The golden tests would pin the log they read as one more input.

Recommended: the second way, for temperature first, with those bounds, and only once plan 13's scores show a bias that is real and steady. It would take a new decision that limits ADR-0026 to the estimate. Nothing waits on this until stage D2; stages A and B are the same either way. R-0008 is the risk it carries.
