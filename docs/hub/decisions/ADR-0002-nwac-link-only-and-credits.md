---
id: ADR-0002
title: Link to NWAC instead of summarizing it, label AI summaries, and credit every source as docs/Data-sources.md says
status: proposed
date: 2026-12-03
decision-makers: [claude]
topics: [data-sources, licensing, notes]
---

## Context

Peter asked that every data source be one we may legally use. The check of 2026-12-03 (`docs/Data-sources.md`) found NWAC's terms of use forbid "data mining, robots, or similar data gathering or extraction methods designed to scrape or extract data" without written consent, and the old page fetched and summarized NWAC's mountain weather forecast.

## Options

1. **Keep summarizing NWAC,** relying on its forecasters being Forest Service staff. Contradicts its published terms.
2. **Link only,** and ask NWAC for permission if the summary is missed (Q-0002).

## Outcome

Option 2. Also: every Claude summary is labeled as AI-written with its source link and date (Anthropic's terms require telling readers); ECMWF's required credit sits near the model charts; the Mountain-Forecast link goes to its home page; the User-Agent names the site, not a person; grib filter requests are spaced 10 s apart.

## Consequences

The forecasters section loses its best mountain-specific note until NWAC agrees. `notes.py` summarizes four sources, not five.
