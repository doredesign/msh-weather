---
id: Q-0023
title: Should the refresh read the Bivouac's dated line from where the Forest Service moved it?
status: answered
ask: [peter]
raised: 2026-12-17
topics: [data-sources, ui]
answered: 2026-12-17
answer: "Yes. With no Current Conditions box, the refresh reads the line under the status. Settled by Claude as a fix toward the acceptance bar (the old page showed the line), after Peter asked what the question meant (session 2026-12-17-03)."
---

The Forest Service's Climbers Bivouac page no longer has its Current Conditions box. The dated line ("12/01/2026: Forest Road 81-830 is closed and gated...") is still on the page, now under the status heading. The refresh writes `conditions: null` (plan 11, stage D), so the page shows the status alone. Reading the line from its new place, when the box is missing, would bring back the "Forest Service, December 1" callout and leave the golden tests' bytes alone (their page has the box). It changes what the page shows, so it waits on Peter. Recommended: yes.

**Answer (2026-12-17).** Built: `pipeline/src/pipeline/bivouac.py` reads the Current Conditions box's line when the box is there (as on every page before 2026-12-17, so the golden tests' bytes are unchanged), and otherwise the line under the status (`status__details`). A blank line there is still no line. Tests in `pipeline/tests/test_bivouac.py`, on the saved 2026-12-17 page. The page needs no change: it already shows the line with its date when `conditions` is set.
