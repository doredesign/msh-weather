---
id: ADR-0027
title: One data contract in zod, the refresh published in parts, and an email when a part is held back
status: accepted
date: 2026-12-17
decision-makers: [peter]
topics: [architecture, pipeline, ui, testing]
---

## Context

On 2026-12-17 the live page failed to load for everyone: the Forest Service's Bivouac page lost its conditions line, the refresh wrote a null, and the page, whose types said the field was always text, crashed (R-0006). The shape of the published data was written down twice (the pipeline's dictionaries and `src/lib/dataShapes.ts`) and checked nowhere, and almost everything shipped in one file, so a refresh was all or nothing. Peter asked for the producer to write only known shapes, the page to handle all of them, a refresh to publish what it can and say quietly which parts are from when, and an email when anything is held back (plan 11).

## Options

Weighed in plan 11's decisions: the contract in zod exported to JSON Schema, or hand-written JSON Schema with generated TypeScript and `ajv`, or Pydantic models as the source; parts split by a new step after the scripts, or by each script; the alert as a watch in the Worker, or GitHub's own notifications, or a workflow job posting to the Worker.

## Outcome

Plan 11's eight decisions, as written there (Peter, 2026-12-17, when he said to do plan 11):

1. The contract is TypeScript with zod; the page parses each part with it and takes its types from it; `npm run schemas` exports `schemas/<part>.schema.json`, which `msh-check` validates against with Python's `jsonschema`.
2. Parts are split after the scripts run, by `msh-parts`, so `update.py`, `forecast.py` and their goldens stay as they are.
3. Each part carries `refreshed_utc`; a part is held back when it is older than the newest by more than `PART_STALE_AFTER` (2 hours to start).
4. Two dependencies: zod 4.6.7 on the page, jsonschema 4.26.0 in the pipeline's `forecast` group, imported only by `contract_check.py`.
5. Every nullable field says in the contract what its null means.
6. Contract changes are additive between deploys; a part the page cannot parse shows a line in its section and the rest draws.
7. A number built from two parts takes the older part's time and says so when they differ.
8. The alert is a second Cron Trigger in the Worker, an hour after each refresh starts, that emails Peter through Cloudflare Email Sending when a part is stale, with the run's failed step and link. His address is a Worker secret.

## Consequences

The refresh and the page can no longer disagree about shape, and one bad part no longer takes the page down. The page gains a run-time dependency (zod; `zod/mini` if its size matters). The parts are published beside today's `data.json` and `forecast.json` until the page reads them. A source changing its page still loses that part until the scraper is fixed, and a number of the right type can still be wrong (ADR-0026 scores that).
