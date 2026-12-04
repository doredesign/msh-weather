---
id: ADR-0007
title: Each refresh uploads its JSON to an R2 bucket, and the Worker serves /data/ from it
status: accepted
date: 2026-12-03
decision-makers: [peter]
topics: [architecture, hosting, pipeline]
---

## Context

The refresh runs on GitHub Actions (it needs pygrib and numpy, which a Worker can't run) and its output has to reach the Worker twice a day without a person deploying (Q-0001).

## Options

1. Upload the JSON to R2; the Worker serves the site from static assets and `/data/*` from R2.
2. The workflow runs `wrangler deploy` every refresh.
3. The workflow commits the JSON and Workers Builds deploys every push.

## Outcome

Option 1, chosen by Peter on 2026-12-03. A bucket named `msh-weather-data`, bound to the Worker. The workflow writes with an R2 API token limited to "Object Read & Write" on that one bucket, through R2's S3-compatible endpoint. Code reaches the site only when Peter runs `npx wrangler deploy`. Checked 2026-12-03 on Cloudflare's pricing page: the free tier (10 GB-month storage, 1 million Class A and 10 million Class B operations a month, free egress) covers this many times over.

## Consequences

The Worker gains an entry (`src/worker.ts`) that answers `/data/*` from the bucket and leaves everything else to the static assets. `wrangler.jsonc` gains the binding. Pushing to GitHub still does not deploy. Plan 02's satellite image can travel the same way.
