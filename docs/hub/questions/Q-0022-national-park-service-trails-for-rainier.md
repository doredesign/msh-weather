---
id: Q-0022
title: Should Rainier's routes come from the National Park Service's trail data, and should Peter get a free Park Service API key?
status: open
ask: [peter]
raised: 2026-12-07
topics: [data-sources, licensing]
---

Plan 08, decision 7. The Forest Service trail query finds no trails inside Rainier's 12 km circle, since the mountain is a national park. The National Park Service's trail data would be a new source: its row is drafted in `mountains/mt-rainier/sources-to-approve.md` (its own terms page could not be read; the row says so). Separately, the park's daily Longmire gate status is loaded by script from the Park Service API, which answered `API_KEY_MISSING`: reading it needs a free key, which means signing up for an account, Peter's call. Until then Rainier's 3D view has no route lines and the gate status is left out.
