---
id: Q-0001
title: How does each twice-daily refresh's data reach the Cloudflare Worker?
status: answered
ask: [peter]
raised: 2026-12-03
topics: [architecture, hosting, pipeline]
answered: 2026-12-03
answer: R2, option 1 (ADR-0007).
---

The refresh has to run outside Cloudflare: it decodes GRIB2 weather model files with pygrib and numpy, which a Worker can't run. So GitHub Actions runs it (plan 01), and its output (a few JSON files, about 0.3 MB) has to reach the Worker twice a day with no one deploying by hand. This choice decides what the workflow is allowed to touch in Cloudflare, what a code deploy means, and whether a push deploys.

1. **Recommended: the workflow uploads the JSON to an R2 bucket; the Worker serves the site from its static assets and `/data/*.json` from R2.** Code reaches the site only when Peter runs `npx wrangler deploy`; data reaches it every run without touching the code. The workflow holds an R2 token that can write to that one bucket and nothing else. Adds a small Worker entry (`src/worker.ts`) and an R2 binding. R2's free tier likely covers a bucket this size; that is to be checked on Cloudflare's pricing page before building.
2. **The workflow builds the site and runs `wrangler deploy` itself** each run. Simplest Worker (assets only), but every refresh is a deploy of whatever is on `main`, and the workflow holds a Cloudflare API token that can deploy Workers on the account.
3. **The workflow commits the JSON, and Workers Builds deploys on every push.** No Cloudflare token in GitHub, but two deploys a day from data commits, history fills with generated files, and pushing code deploys too.

Until this is answered, `wrangler.jsonc` serves static assets only.
