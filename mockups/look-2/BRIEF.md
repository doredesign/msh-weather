# Look, round 2: brief

Round 1 (`mockups/look/`, brief in `mockups/look/BRIEF.md`) produced no winner. Peter's notes of 2026-12-03 set one direction, built here as one page in four variants that differ only in how the section menu works on a phone. Every rule in round 1's brief still applies (Tailwind only, real data from `../look/_shared/data.js`, credits and footer, no NWAC text, AI summaries labeled, Mountain-Forecast home page only, no page overflow at 390, 820 and 1280 px, visible focus, 4.5:1 text contrast), except where this file says otherwise.

## The direction

- **Base: `../look/02-peterdore-light.html`.** Peter found it the easiest to read: cool snow white, Raleway and DM Sans, cyan-dim and rose-dim ink. Start from a copy of it.
- **Header colors from `../look/09-alpenglow.html`:** the indigo to violet to alpenglow pink gradient (`#1C1842`, `#2D2670`, `#5A3A8C`, `#B4628E`, `#F3B2A8`) behind the header and the sno-park readouts, fading into the page. Only the header; nothing else from 09.
- **The left menu updates as you scroll:** the section on screen is marked in the desktop "On this page" menu (scroll spy, with `aria-current`), and the menu still follows the season order.
- **Weather on the mountain is the main attraction.** It comes right after the header in both seasons.
- **Its chart does not change.** Port `drawMeteogram`, `renderOutlook`, `renderKey`, `renderPerDetail` and their helpers from `reference/artifact-2026-12-02/index.html` as they are: the temperature line and model band, the freezing level line on its right scale, the wind line with direction arrows, night shading, and the new snow by day and night bars with whiskers. Change only colors. For the bars, use the precipitation colors of `../look/05-ranger-sign.html`, which tell snow, mix and rain apart best: on the chart's dark panel, snow `#FFFFFF`, mix `#C9A0DC`, rain `#5FA8DD`. Snow, mix and rain must be told apart by more than hue where it is cheap to do so (the old key's outlined squares are fine).
- **Pick the elevation with a selector, not three cards.** Use the old page's mountain diagram and level list (`renderElevPick`, `renderPeak`), restyled, with the level picker treatment of `../look/08-avalanche-bulletin.html` (its colors no). Picking summit, mid-mountain or base changes the next-24-hours line and the chart. Leave room beside each level for an avalanche danger rating later (NWAC rates above, near and below treeline); show nothing there now.
- **The 7-day forecast at the sno-park goes back to the old page's day cards** (`renderForecast`): big middle number, the range bar, the "falls as" chip, then precip, high and low, chance, and on the ground. No table. Add the weather icons from `../look/06-trail-map.html` (`KIND_ICON`: sun for dry, flake for snow, flake and drop for mix, drop for rain) beside each day's "falls as".
- **Climbers Bivouac status is loud only while it is news.** A closed (or newly opened) Bivouac gets the red callout only within 14 days of the date in the Forest Service line (`forecast.access.bivouac.conditions` starts with it, `12/01/2026`). After that it is one quiet line in the mountain section. Add a `?today=YYYY-MM-DD` URL parameter that sets the date the page compares against, so Peter can see both states (`?today=2026-12-20` shows the quiet line). Put the 14 days in one named constant.
- **Lower priority:** snow depth this season and latest reports sit below the mountain, the 7-day and the forecasters.
- **Drop:** 07's mountain hero, 08's colors, the three next-24-hours cards.

## Order

- **Winter:** header with the two sno-park readouts; weather on the mountain; 7-day forecast at the sno-park; what forecasters are saying; snow depth this season; latest reports; More about this page (collapsed: past seasons, SNOTEL stations, how the estimate works, other sources).
- **Climbing season:** header with Bivouac status; weather on the mountain (summit selected); what forecasters are saying; latest reports; the sno-parks as one line with a way back to them; More about this page.

## The four variants: the section menu on a phone

Desktop and iPad landscape keep 02's left menu with scroll spy in all four. Below that width:

| # | File | Phone menu |
| --- | --- | --- |
| A | `a-chip-bar.html` | A sticky bar under the header of horizontally scrolling section chips; the current section's chip is marked and scrolls itself into view. |
| B | `b-bottom-tabs.html` | A bottom tab bar within thumb reach: the four main sections with small icons, plus "More" opening a sheet with the rest. The current section's tab is marked. |
| C | `c-section-title.html` | A slim sticky bar that shows the current section's name; tapping it drops down the full list of sections with the current one marked. |
| D | `d-jump-button.html` | No bar: a round "Sections" button floating bottom right that opens a sheet listing the sections, current one marked, with the season switch inside the sheet. |
