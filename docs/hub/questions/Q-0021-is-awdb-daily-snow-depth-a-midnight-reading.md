---
id: Q-0021
title: Is NRCS AWDB's daily snow depth (SNWD) a start of day, midnight reading?
status: answered
ask: [claude]
raised: 2026-12-17
topics: [estimate, data-sources]
answered: 2026-12-17
answer: "No: as update.py fetches it, a daily SNWD dated X is the depth at midnight at the END of day X. The scorecard's ACTUAL_DAY_OFFSET is now 0."
---

Plan 10's scorecard compares a projection row dated d (the depth at the end of day d) with a station reading. It assumed a daily SNWD value dated d is the reading at midnight at the start of d, so it compared the row with the reading dated d + 1 (`ACTUAL_DAY_OFFSET` in `pipeline/src/pipeline/score_settings.py`). If it is an end of day reading, the offset should be 0, and every projection lead day in the scorecard is off by one.

**Answer (2026-12-17, recorded, not inferred).** NRCS's prose pages gave no answer: the AWDB REST API's description (https://wcc.sc.egov.usda.gov/awdbRestApi/v3/api-docs, the `periodRef` parameter of `/services/v1/data`) says only that data comes "with a timestamp at the START of the period for which it was recorded or the END", default END, and the Report Generator's help and NRCS's predefined reports page refused the fetch (403). So it was measured. June Lake (553:WA:SNTL), 2026-12-10 to 2026-12-17, daily and hourly SNWD from the same endpoint `update.py` uses:

- With the default (`periodRef` END, which `update.py` uses), the daily value dated Dec 10 is 5 in, which is the hourly reading at Dec 11 00:00 (5 in), not Dec 10 00:00 (0 in). The same holds on every day of the week: Dec 13 is 18 in (Dec 14 00:00: 18), Dec 14 is 12 in (Dec 15 00:00: 12), Dec 16 is 19 in (Dec 17 00:00: 19).
- With `periodRef=START`, the same values carry the next day's date, and Dec 17 appears.

So a daily value dated X is the midnight reading that ends day X. `ACTUAL_DAY_OFFSET` is now 0: a projection row dated d is scored against the reading dated d, and a model's snow on day d against the formula's change from the reading dated d less 1 to the one dated d. A lead day counts the refresh's own date as 1, so leads still run 1 to 7. Tests in `pipeline/tests/test_score_projection.py` and `test_score.py`.

The estimate itself (`update.py`) labels each daily reading by its date and uses the latest hourly reading for today, which this does not change.
