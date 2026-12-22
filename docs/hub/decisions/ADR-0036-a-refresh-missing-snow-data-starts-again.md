---
id: ADR-0036
title: A refresh that misses the snow data starts again after 30 and 60 minutes
status: accepted
date: 2026-12-22
decision-makers: [peter]
topics: [pipeline, estimate, data-sources]
---

## Context

On 2026-12-22 NRCS timed out for the morning refresh, so the page kept the night before's depths and station readings (ADR-0033). It answered from elsewhere. In 40 refreshes, the timeouts since mid December came only when GitHub ran the `data` job on an AWS machine (R-0001). The step's three tries all came from that one machine. Three steps each waited out the same timeouts, so the run took 33 minutes in place of about 18.

Peter, the same day: "why not make the refresh job do some kind of exponential backoff? or just plain old retry 30 and 60 min later?" and "having nothing hit NRCS for a run after it has failed 3 times makes sense."

## Options

1. **Longer waits between tries inside the job.** Helps a short outage. Every try still comes from the same machine, and nothing publishes until the job ends.
2. **A new refresh 30 and 60 minutes later.** A new machine each time, and time for an outage to clear. Repeats the whole refresh, about 20 minutes, for a part that needs seconds.
3. **A second job that fetches only the snow data.** Faster, but needs its own path through the state files and the publish step.

## Outcome

Option 2, with NRCS asked by one step only once it is down.

- The Worker's watch checks 30 and 60 minutes after each refresh starts (one Cron Trigger, `22,52 13,23 * * *`). When the estimate or the station readings are not from that refresh, and GitHub has no refresh under way, it starts one. The most in a row is the scheduled refresh and two more.
- Peter is emailed at the 60 minute check only, when a part is still held back. The email says when a last refresh was started.
- Nothing else held back starts a refresh. The Forest Service refusing the Bivouac page is not helped by asking more.
- In the `data` job, the first step whose three tries at NRCS all fail writes why to a file (`--nrcs-down`), and the later steps do not ask (`pipeline/src/pipeline/nrcs_outage.py`). The `sources` job runs on a machine of its own and still asks.

## Consequences

- With NRCS down a run should take about 22 minutes, which is what lets the first check come at 30. A run still going at a check is left alone, and the email then says so.
- One request that NRCS refuses for its own reasons, three times, also stops the later steps from asking. The refresh 30 minutes later is the remedy.
- If the refresh gets slower, `WATCH_AFTER_MINUTES` in `src/lib/refreshSettings.ts` has to move with it.
