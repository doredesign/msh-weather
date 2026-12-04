# Look, round 3: brief

Peter's notes on round 2 (2026-12-03): B's bottom tabs for phones; snow depth this season goes above what forecasters are saying; the hero should be less busy; and if the header shows the mountain, its profile must be accurate.

Every rule in `../look-2/BRIEF.md` and `../look/BRIEF.md` still applies unless this file says otherwise.

## The page

- **Start from a copy of `../look-2/b-bottom-tabs.html`.** Keep its bottom tabs on phones and the scroll spy left menu on desktop. Change only what this brief lists.
- **Winter order:** header; weather on the mountain; 7-day forecast at the sno-park; snow depth this season; what forecasters are saying; latest reports; More about this page. The bottom tabs and the left menu follow it. Climbing season keeps round 2's order.
- **The mountain in the header is the real one.** Load `_shared/msh-skyline.js`, which sets `window.MSH_SKYLINE = { viewBox, d }`: an SVG path of Mount St. Helens' skyline as seen from about 22 km south-southeast (past Marble Mountain Sno-Park), computed from USGS 3DEP elevation data by `scripts/msh-skyline.py`. Use that path as it is: no hand-drawn peaks, no vertical stretching (set `preserveAspectRatio` so it scales evenly; crop the sides on narrow screens rather than squash it). It replaces round 2's drawn crater ridge.
- **Keep 09's alpenglow colors** (`#1C1842`, `#2D2670`, `#5A3A8C`, `#B4628E`, `#F3B2A8`), with the skyline in the page's snow white so the page seems to rise out of the mountain.
- **Credit:** add "Mountain profile from USGS 3DEP elevation data" to the footer's data line.

## The elevation picker in weather on the mountain (Peter, 2026-12-03)

Round 2's picker had an ugly hand-drawn mountain, and its level rows repeated what the "Next 24 hours" panel beside them said. Fix both, the same in all three variants:

- **The drawing is the header's skyline, with the levels marked where they really are** (Peter, 2026-12-03, replacing the cross-section). Use `window.MSH_SKYLINE` (same path as the header) and its `landmarks`: `summit` (the crater rim's high point), `mid` (6,000 ft on Monitor Ridge), `bivouac` (Climbers Bivouac) and `marble` (Marble Mountain Sno-Park), each with SVG `x`, `y` in the skyline's viewBox and `ground_ft`. Each was projected from its real place on the ground from the same viewpoint, so draw the markers at exactly those coordinates. Show `marble` as the base in winter and `bivouac` as the base in climbing season when the Bivouac is open, as the level list does. You may crop the viewBox around the cone (keep its aspect ratio; never stretch one axis). Label the levels with their official elevations (8,363 ft, 6,000 ft, 3,700 ft, 2,700 ft), not `ground_ft`. The selected level's marker is the strong one; tapping a marker selects that level. `MSH_PROFILE` is no longer used.
- **Each fact once.** The level rows carry what differs by level, so they can be compared at a glance: temperature range, strongest wind, new snow. The panel beside them is gone; what was only in it (freezing level, which is one number for the mountain; rain; the model range of new snow) appears once, under the rows or in the chart's heading for the selected level. Nothing appears in two places.
- Keep the empty slot beside each level for an avalanche rating later.

## Less busy hero: three variants

Round 2's header has a refreshed line, a two-line headline, a sentence about the next 7 days, then per park a name, elevation, number, "give or take", a verdict chip and another sentence. Cut it down. What a reader needs in the first second is each sno-park's depth and verdict; the 7-day sentence already lives in the 7-day section, and "give or take" can move into the snow depth section.

| # | File | Hero |
| --- | --- | --- |
| 1 | `1-two-numbers.html` | No headline at all. The two sno-parks side by side: name, the big number with "in", and the verdict as a short word in a quiet color. The refreshed time moves into the top bar in small type. The skyline below, generous sky above. |
| 2 | `2-one-sentence.html` | One short sentence as the whole headline, carrying both numbers ("2 in at Marble Mountain, 1 in at Lone Butte: not enough snow yet."), set large, then the skyline. Nothing else in the header but the top bar. |
| 3 | `3-mountain-first.html` | The skyline is the hero, taller (more sky, the mountain wider on desktop). The two readouts are small and quiet, set in the sky to the left and right of the cone (not pinned to map positions they don't have). |

In climbing season, each variant's header carries the same amount of text as its winter header: the Bivouac status (loud only while it's news, as round 2 does) or the summit's next 24 hours, in the variant's own style.
