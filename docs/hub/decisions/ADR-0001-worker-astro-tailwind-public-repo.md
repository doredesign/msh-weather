---
id: ADR-0001
title: Serve the page from a Cloudflare Worker at msh-weather.nodecreek.com, built with Astro and Tailwind, from a public repo
status: accepted
date: 2026-12-03
decision-makers: [peter]
topics: [hosting, architecture, ui]
---

## Context

The page was a Claude artifact refreshed by a Claude scheduled task. Plan 01 (imported from the Claude Doc of 2026-12-03) moves the refresh to GitHub Actions and suggested GitHub Pages for hosting.

## Options

1. **GitHub Pages**, as the doc proposed. Free and deployed from the same workflow, but a second platform beside Peter's other sites.
2. **A Cloudflare Worker with static assets.** Deployed with `npx wrangler deploy`, like Peter's other nodecreek.com sites, and other Cloudflare services (R2, D1, cron triggers) can be added to it later.

## Outcome

Option 2, chosen by Peter on 2026-12-03: a Worker named `msh-weather`, custom domain `msh-weather.nodecreek.com`, `account_id` pinned to the account that holds the nodecreek.com zone. The site is Astro with every style in Tailwind. The repo is public, named `msh-weather`.

## Consequences

Each refresh's data has to reach the Worker without a person deploying (Q-0001). A public repo means nothing private ever lands in it, and the API key lives only in a GitHub environment secret.
