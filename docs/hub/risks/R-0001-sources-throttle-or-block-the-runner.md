---
id: R-0001
title: A data source throttles or blocks requests from GitHub's runners
status: open
likelihood: medium
impact: medium
topics: [pipeline, data-sources]
mitigation: Named User-Agent, 10 s between NOMADS grib filter requests, back off on errors, and keep the last good data on failure
---

NOMADS says excessive grib filter requests can be mistaken for a denial-of-service attack and blocked; api.weather.gov publishes no limit; the state and nonprofit sites may block cloud IP ranges. It would show as a failed or partial refresh. Plan 01's parallel run days check every source from the runner before cutover.
