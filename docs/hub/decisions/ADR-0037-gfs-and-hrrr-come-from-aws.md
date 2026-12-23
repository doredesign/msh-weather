---
id: ADR-0037
title: The forecast reads GFS and HRRR from NOAA's copies on AWS, not NOMADS
status: accepted
date: 2026-12-22
decision-makers: [peter]
topics: [pipeline, forecast, data-sources]
---

## Context

NOMADS asks for 10 seconds between requests, and a refresh made 66 of them: about 12 of its 16 to 20 minutes. NOAA keeps the same files on AWS, open to the public, with no spacing asked for. Peter said to start plan 17, which proposes the switch, with a timing test on GitHub's machines.

Recorded, one whole run (2026-12-22, 12Z) read both ways on a GitHub machine: AWS took 3.1 minutes and 2,156 MB, NOMADS 12.4 minutes. Of 4,004 values in `forecast.json`, 2 differed, both by the last digit (0.64 and 0.65 in of precipitation).

## Options

1. **Stay on NOMADS.** Slow, and it may block a caller it thinks is asking too much (R-0001).
2. **AWS, with NOMADS kept as a fallback.** Two routes to keep working, and the second one used too rarely to be trusted.
3. **AWS alone.**

## Outcome

Option 3, through `noaa_fields.py` and plan 13's index, download and grid modules. No formula changed.

- A field missing from an hour's index, or with no value at a point, fails that model, naming the file. So does an hour with no precipitation amount, which used to count as a dry one.
- When a model fails, the forecast is made from the others, as before.
- The golden test serves the recorded NOMADS cutouts as AWS files. A real recording would be about 250 MB, and the whole files are proved by the comparison above.
- Plan 13's modules keep their `candidate_` names until plan 17's stage C: renaming the one that reads GRIB needs a gate patch to `pipeline/pyproject.toml`.

## Consequences

A refresh should take about 9 minutes less. It downloads about 2.2 GB more. AWS being down now costs the forecast two of its five sources. Revisit if NOAA limits or closes the buckets.
