---
id: ADR-0017
title: One site with a page per mountain, at /peak/<mountain>
status: accepted
date: 2026-12-04
decision-makers: [peter]
topics: [architecture, hosting, ui]
---

## Context

Plan 08 adds Rainier, Hood, Adams, Shasta and others to a site built for Mount St. Helens alone, at `msh-weather.nodecreek.com`. Either way the mountains share one codebase, one Worker, one refresh workflow and one bucket; what was open was the addresses and the name (Q-0012).

## Options

1. **One site, a page per mountain.** One name, one front door with a mountain picker, and a new mountain needs no DNS or route. Needs a name that is not about one mountain.
2. **A site per mountain** on its own subdomain, served by the same Worker by host name. Each keeps a name of its own, but each new mountain needs a DNS record and a route, and moving between mountains is a link to another site.

## Outcome

Option 1 (Peter, 2026-12-04). Each mountain's page is at `/peak/<mountain>`, with the mountain id as the last part (`/peak/mt-st-helens`). Peter is considering `terraforecast.com` for the site; the name is not settled.

## Consequences

- Mountain ids are the URL slugs (`mt-st-helens`, `mt-hood`), used for config files, bucket keys and data paths too, so one id names a mountain everywhere.
- `msh-weather.nodecreek.com` forwards to `/peak/mt-st-helens` on the new site, and its `/lone-butte` to Lone Butte's page under it, once the new site is live.
- The site's URL, the pipeline's User-Agent (`docs/Data-sources.md`), the page titles and the share image's address all change with the name.
- Buying the domain and pointing it at the Worker are Peter's.
