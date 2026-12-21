---
id: ADR-0030
title: How plan 13's stages A and B were built
status: proposed
date: 2026-12-20
decision-makers: [claude]
topics: [forecast, pipeline, data-sources]
---

## Context

Peter approved plan 13's decisions and had stage A widened (ADR-0029). The build made choices the plan had left open or had drafted differently. Each is recorded here for Peter to accept or reverse; until he does, it is what the code does.

## Options

Each item below names the way taken and the way turned down.

## Outcome

1. **The source log is one file per refresh, written once.** The plan's draft had one file a month, downloaded, added to and uploaded by every run; a failed download would have started the month over and overwritten it. A write-once file needs no download to log and no check that the log did not shrink.
2. **The new steps run in a job of their own, `sources`,** after `data` and beside the satellite and share jobs, each step allowed to fail alone. The other way, three more steps in the data job, could have run it past its time limit and stopped the page's data from publishing.
3. **`forecast.py` gained one optional output, `--rows`, and no math.** The other way, reading the forecast step's pickle from a checked module, is refused by the lint rules. The goldens are the same bytes, and the rows are a golden of their own.
4. **The candidate inputs are kept raw:** each source's own 2 m temperature and dew point on its own ground, with the ground's height, and for ECMWF at 0.1 degree and RRFS their precipitation totals too. No rule is applied when logging, so stage D can try any.
5. **ECMWF at 0.1 degree is read from ECMWF's own portal.** Its AWS copy answered "slow down" to about half the requests on 2026-12-20 and lost the set. Google's copy answered every request and faster, but is a new host that would need its own row in `docs/Data-sources.md`. Switching is one setting.
6. **GRIB is decoded in one new checked module, `candidate_grib.py`,** the second place pygrib is allowed, through Peter's gate patch.
7. **The scores are a step and a file of their own** (`msh-source-score`, `state/source_scorecard.json`), not new questions in `msh-score`, which fetches nothing by design.
8. **Both refreshes of a day are scored,** and each block also counts distinct station days, since the two are not independent.
9. **`ready` counts the middle forecast's pairs.** Counting the fewest across sources could never be met at lead day 3, where HRRR has none.
10. **Messy readings.** A precipitation total that dips by up to 0.3 in counts as no rain, and only a larger fall leaves the day out: the hourly total dips by 0.1 in about once a day at every station, so "any fall" would have left out most days. A temperature more than 10 F from both neighbors is a spike. A day needs three quarters of its hours and no gap over 2 hours. Water in the snow moving more than 1 in in an hour leaves the day out. Nothing is filled in.
11. **Rain or snow skips a source that forecast under 0.01 in that day,** since the forecast writes a snow share of 0 for it, which would read as rain.
12. **The balloon's heights are feet above sea level,** by the code's definition (Aviation Weather Services, AC 00-45E) and by measurement against 14 of Salem's soundings. A coded group outside the definition is refused, and the entry is written without flights.
13. **The scores read this month's log and the two before it.** A longer window is one setting.

## Consequences

Each refresh fetches about 560 MB more than before, from NOAA's AWS buckets and ECMWF's portal, in about 5 minutes, in a job that cannot hold up the page. The scorecard's numbers mean little until `ready` is met. The workflow's download of past months lists the bucket, which the token's "Object Read & Write" permission is understood to allow but which no run has yet done; if it is refused, the log is still written and the scorecard covers one refresh until it is fixed. RRFS's bucket has no registry page of its own that names it (`docs/Data-sources.md`). Known limits of the scores: the measured snow share counts rain soaked up by the snowpack as snow, and the refresh day's forecast precipitation can include up to 3 hours before the refresh.
