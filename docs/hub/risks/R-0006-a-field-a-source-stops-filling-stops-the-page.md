---
id: R-0006
title: A field a source stops filling stops the whole page from loading
status: mitigating
likelihood: medium
impact: high
topics: [ui, data-sources, testing]
mitigation: Plan 11, one contract for data.json and forecast.json that msh-check enforces before publishing and the page takes its types from, with every scraped field a known value or a named null
---

On 2026-12-17 the Forest Service's Climbers Bivouac page dropped its dated conditions line and said only "Site Temporarily Closed". `forecast.py` wrote `conditions: null`, the page's type said it was always text, and the live page showed "Couldn't load this run's data" for everyone until the fix (session 2026-12-17-01). Nothing between the refresh and the page checks the deeper fields: the page's fetch check (`toPageData`) looks only at the top-level fields, and `msh-check` checks the forecast and estimate, not what the page reads.

It shows up as the whole page failing over one optional line. Fixed for the Bivouac's conditions, with a browser test. The other fields read from scraped pages (the Bivouac's badge and dates, the forecasters' notes) can fail the same way.
