---
id: Q-0010
title: Which layout should the share image use, and from which angle?
status: answered
ask: [peter]
raised: 2026-12-04
topics: [ui]
answered: 2026-12-04
answer: Layout 1 (like the page's header) from the south-southeast, the 3D view's opening view, with only the Copernicus notice as credit (Peter; Q-0011).
---

Plan 07, stage A. Four layouts in `mockups/share-image/` (`index.html` lists them), each shown from three angles of the real 3D view: A, from the south-southeast (where the page opens); B, from the north, low, into the crater; C, from the north-northwest, higher. Each is at full size and at the width a phone shows a preview.

The share page (`src/pages/share.astro`), its camera setting and the refresh job wait on this answer. The tags, and the Worker serving `share.jpg`, are already built and do not depend on it.

Proposal (before the angle was picked): layout 1 (like the page's header) from angle B. It carries the site's own look, the number reads at a phone's size, and the open crater is the view people know the mountain by.

2026-12-04: Peter picked the angle: from the south-southeast (A). The mockups now show only that angle, with the credit line removed at his ask (Q-0011 covers what the Copernicus notice says about that). The layout is still open.
