---
id: R-0001
title: A data source throttles or blocks requests from GitHub's runners
status: open
likelihood: medium
impact: medium
topics: [pipeline, data-sources]
mitigation: Named User-Agent, 10 s between NOMADS grib filter requests, back off on errors, keep the last good data on failure, and start a refresh that missed the snow data again on a new machine (ADR-0036)
---

NOMADS says excessive grib filter requests can be mistaken for a denial-of-service attack and blocked; api.weather.gov publishes no limit; the state and nonprofit sites may block cloud IP ranges. It would show as a failed or partial refresh. Plan 01's parallel run days check every source from the runner before cutover.

**Seen with NRCS, December 2026.** Recorded, from the logs of 40 refreshes, Dec 4 to 22: GitHub runs its jobs on Azure or on AWS machines, and each job's log names which. The `data` job has landed on AWS six times. The three up to Dec 8 reached NRCS; the three since (Dec 16 morning, Dec 21 afternoon, Dec 22 morning) timed out on every request. No `data` job on Azure timed out (one got a 504, on Dec 19). On Dec 21 and 22 the `sources` job, on Azure, ran minutes later with no NRCS timeout logged. Inferred, not confirmed: something between AWS and NRCS has dropped the requests since mid December. The three tries do not help, since they all come from the same machine.

**Seen with the Forest Service, 2026-12-22.** Recorded: every page the refresh reads on www.fs.usda.gov answered 403 at 5:15 AM Pacific, and again at 8:22 AM from Peter's network with "The request is blocked", so this one is not about GitHub's machines. The refresh the evening before read them. Not known: whether a browser is let in, and whether it will lift by itself.

**Lowered for NRCS, 2026-12-22.** A refresh that misses the snow data is started again 30 and 60 minutes later, each time on a new machine (ADR-0036). About 1 in 6 `data` jobs landed on AWS, so two more tries should rarely both land there. Plan 17 would take NOMADS out of this risk.
