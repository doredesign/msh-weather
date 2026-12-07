---
id: ADR-0024
title: The pages move to /peak/<id> on today's address, with / forwarding to Mount St. Helens until a second mountain is live
status: proposed
date: 2026-12-05
decision-makers: [claude]
topics: [architecture, hosting, ui]
---

## Context

ADR-0017 puts each mountain at `/peak/<id>`, and ADR-0020 picks layout 4's picker. Peter has not chosen the domain, and asked for the move on `msh-weather.nodecreek.com` now, with the address in one setting, and left two calls to the session: whether `/` shows a front door or forwards, and how the old addresses forward.

## Options

1. **`/` shows layout 4's front door** with Mount St. Helens on it alone. A page whose one job is choosing, with one choice.
2. **`/` forwards to `/peak/mt-st-helens/`** until a second mountain is live, then becomes the front door.
3. Forwarding in the Worker's code, or in **`public/_redirects`**, which Workers static assets read (Cloudflare's docs, checked 2026-12-05).

## Outcome

Option 2, by `public/_redirects`: `/` with a 302, which browsers do not keep, since it will become the front door; `/lone-butte` with a 301, since Lone Butte has moved for good. No Worker change. The address lives in `site.json`, read by the site, the build and the pipeline's User-Agent; the workflow and `wrangler.jsonc` cannot import it, so a test holds them to it.

Pages are built for the live mountains only (`src/lib/liveMountains.ts`), never from every file in `mountains/`, since a draft config is refused on purpose.

## Consequences

- Links shared before the move keep working, with their `?today=` and `#lone-butte`.
- The front door is built when Hood goes live (stage D); until then layout 4 shows as the first bottom tab, its sheet and the desktop Mountains list.
- The domain swap is `site.json`, the workflow's four env lines and `wrangler.jsonc`'s route, which the test names.
