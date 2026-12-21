---
id: R-0008
title: A forecast correction learned from a faulty or biased station reading moves the forecast the wrong way
status: open
likelihood: medium
impact: medium
topics: [forecast, data-sources]
mitigation: Plan 13 scores before it corrects, tests each messy-reading rule, caps any correction, and adopts a change only if it wins on days it was not fitted to
---

Plan 13 treats the SNOTEL stations' hourly readings as the truth for scoring each source and, in stage D, for correcting it. The readings have known faults: NRCS states its temperature sensors carry a bias that varies across their range; the precipitation gauges catch less than falls in wind; hourly depth has long gaps in storms and can jump (Surprise Lakes read 32, 84, 7 in across 2026-12-17 and 18); and a station can fail outright (Coldwater Ridge read 50 F in December 2026).

It would show up as a source "corrected" toward a sensor's error: the base forecast running warm or cold by a steady amount, or the rain or snow call moved the wrong way near freezing, where a degree decides it. Peter's own measurements (`mountains/mt-st-helens/observations.json`) are the independent check. If it happened, the correction is switched off in settings and the forecast falls back to the uncorrected sources, which is today's behavior.

Related: R-0005 (the same worry for the estimate) and Q-0025 (whether the correction may update itself).
