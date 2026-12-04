---
id: ADR-0016
title: The pipeline's state lives in the R2 bucket under state/, and a Cloudflare Cron Trigger starts each refresh
status: accepted
date: 2026-12-04
decision-makers: [peter]
topics: [pipeline, hosting, architecture, security]
---

## Context

Each refresh committed `state/` (the forecast log, the AI notes, the forecasters' notes and the source hashes) back to `main`. That put a bot commit in the history twice a day and rejected Peter's pushes whenever a refresh had landed since his last pull (2026-12-04). Plan 01 chose git while the site was headed for GitHub Pages; ADR-0007 later put the published data in R2, but the state stayed in git. This changes the part of ADR-0009 where the data job commits `state/`; the rest of ADR-0009 stands.

The state commits were also what kept GitHub from switching off the schedule: "In a public repository, scheduled workflows are automatically disabled when no repository activity has occurred in 60 days." And on 2026-12-04 GitHub's scheduler started no run at 12:52 UTC at all.

Plan 06 proposed three decisions; Peter approved the plan as written ("build plan 6", 2026-12-04).

## Options

1. **Same bucket under a `state/` prefix, or a bucket of its own.** One token already reads and writes `msh-weather-data`, and the Worker serves only the names in `PUBLISHED_FILES`, so `state/` is never public. A second bucket pays off only with a second, narrower token, and nothing in the state is secret.
2. **Cloudflare's cron instead of GitHub's schedule, or both.** Both would start two runs at every slot, and the `refresh` concurrency group would cancel the one waiting.
3. **How the Worker authenticates to GitHub.** A fine-grained token limited to this repository with one permission, Actions: write (GitHub's permissions table lists write for the dispatch endpoint). The worst anyone holding it could do is start this workflow.

## Outcome

1. **The same bucket, `state/` prefix.** A `state` job downloads the four files and fails the run if any is missing; `publish` uploads them back after `data.json` and `forecast.json`, with `Cache-Control: private, no-store`.
2. **Cloudflare's cron instead.** `wrangler.jsonc` sets `52 12,22 * * *` (UTC); `refresh.yml` keeps only `workflow_dispatch`, so a run by hand still works.
3. **The fine-grained token**, kept as the Worker secret `GITHUB_DISPATCH_TOKEN`. Expiry is Peter's pick when he creates it.

Two guards against the state silently starting over: the `state` job refuses a missing file, and `msh-check` refuses a forecast log with fewer issued forecasts than the one downloaded (`forecast.py` starts an empty log when it cannot read one).

Found while building, and decided by the session: since REST API version 2026-03-10 the dispatch endpoint answers 200 with the run it started, where it used to answer 204 (GitHub's breaking changes page). The Worker pins `X-GitHub-Api-Version: 2026-03-10` and treats only 200 as started; any other answer throws, so Workers Logs record it.

## Consequences

No bot commits, and Peter's pushes are never rejected by a refresh. The schedule no longer depends on repository activity, and does not depend on GitHub's scheduler.

The refresh now depends on the Worker being deployed with the cron and the secret. If the token expires or is revoked, every cron run fails and the refresh stops; that shows in Workers Logs and in the page's note when its data is more than a day old (R-0002). The state has no history in R2: a bad upload overwrites the last good copy. The shrink check covers the one file that builds up history; the others rebuild from their sources on the next run.

Revisit if the refresh needs more than four state files, a second writer, or old copies kept (R2 object versioning, or D1).
