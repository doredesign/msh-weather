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

2026-12-17 (session 2026-12-17-02): the Bivouac's four fields are now settled at the source (`pipeline/src/pipeline/bivouac.py`, a test per state of the Forest Service's page), and the page no longer calls the Bivouac closed when its status could not be read. Two more cases of the same failure were found and fixed: a failed fetch of the Forest Service's page left `access` out of forecast.json (the page needed it; now `access: {}`), and an empty status heading was written as open. Still open, for plan 11's stages B and E: when the forecast discussion cannot be fetched, `afd` is left out of forecast.json and the page requires it; when the forecasters' notes cannot be read, `forecasters` is left out and `pageText.ts` reads it; and the discussion's synopsis stores the whole product if its marker is missing.

2026-12-17 (session 2026-12-17-03): plan 11's contract (`src/lib/dataContract.ts`, exported to `schemas/`) is in place at both ends. The page parses what it fetches with it and takes its types from it; the refresh's `msh-check` holds back any part that does not match it. The missing `afd` and missing `forecasters` cases are fixed from failing tests (with `e2e/leftOut.spec.ts`), along with three more the contract surfaced: no `notes` in data.json, a notes file without `checked_utc` ("Reports checked Invalid Date"), and no current reading at a formula's stations ("give or take null in"). Still open: the discussion's synopsis storing the whole product when its marker is missing, which the contract cannot catch, since it checks shape, not length. Not checked by the refresh: `satellite.json`, written in the satellite job, which does not install jsonschema (the page still checks it).
