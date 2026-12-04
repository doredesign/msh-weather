# Look variants: brief

The page is a free public snow and weather page for Mount St. Helens: how much snow is at the Marble Mountain and Lone Butte sno-parks (2,700 and 3,160 ft), the 7-day forecast there, weather on the mountain from base to summit (8,363 ft), what forecasters are saying, past seasons, and the SNOTEL stations behind the estimate. Readers are local skiers, snowshoers, snowmobilers and climbers in southwest Washington deciding whether to drive up this weekend, often on a phone.

The current page is `reference/artifact-2026-12-02/index.html` (screenshot it with `node scripts/screenshot.mjs`). Its content and sections stay; the look changes. Primary job of the page: answer "is there enough snow at the sno-park, and is more coming?" in the first screen.

## Every variant

- One self-contained HTML file, `mockups/look/NN-slug.html`, styled with Tailwind only (v4 browser build: `<script src="https://cdn.jsdelivr.net/npm/@tailwindcss/browser@4"></script>`, with an `<style type="text/tailwindcss">@theme { ... }</style>` block for the variant's tokens). No hand-written CSS outside `@theme` and the odd `@layer` rule.
- Real data: `<script src="_shared/data.js"></script>` sets `window.MSH = { data, forecast, climo }` (the live page's JSON from the 2026-12-02 refresh). Read the reference page's script to see how it uses them. Draw charts with a small inline script building SVG from that data. No chart libraries. It's an early-season, near-bare day (1 to 2 in); show it honestly.
- Sections, in this order (lower ones may be shorter than today, but all present): header with the two sno-park depth readouts and verdicts; snow depth this season with the past-season range and projection; 7-day forecast at the sno-park; weather on the mountain (the three elevations, next-24-hours summary, a temperature/wind/snow chart); what forecasters are saying (NWS discussion excerpt, NWAC and Cliff Mass notes); this date in past seasons (bar chart); latest reports; SNOTEL stations table; how the estimate works (short); other sources (links).
- Footer: a data credit line (NOAA/NWS, NRCS SNOTEL, ECMWF open data under CC BY 4.0, USDA Forest Service, NWAC, WA State Parks, Mount St. Helens Institute) and, on the bottom line beside "© 2026", small and muted like it: `Website by <a href="https://nodecreek.com" target="_blank" rel="noopener">NodeCreek</a>`.
- Copy: plain, sentence case, words a skier uses. No em dashes, sparing hyphens. No ALL CAPS eyebrows, no middle-dot meta strings, no arrows appended to links, no numbered 01/02 markers.
- Works at 390 px (phone), 820 px (iPad) and 1280 px (desktop) with no horizontal page overflow (wide charts may scroll inside their own box). Visible keyboard focus. Text contrast at least 4.5:1.
- Fonts from Google Fonts are fine in a mockup. Each variant's palette differs from the others: don't grow two variants from one color.

## Order on the screen, and a winter and a climbing-season view (added 2026-12-03, Peter)

What a reader needs first changes with the season, so each variant has a small control near the top, "Winter" and "Climbing season", that reorders the page (move the section elements in the DOM; no reload). Winter is the default on this data. In the finished site the season will be picked from the date and conditions; the control is only so Peter can compare both orders in each look.

- **Winter** (snow at the sno-parks is the question): 1. the two sno-parks, depth now and verdict; 2. the 7-day forecast at the sno-park; 3. snow depth this season; 4. latest reports (grooming, road and lot conditions); 5. weather on the mountain; 6. what forecasters are saying.
- **Climbing season** (getting up the mountain is the question): 1. Climbers Bivouac access (open or closed, the Forest Service line) and the next 24 hours at summit, mid-mountain and base; 2. weather on the mountain (summit wind, freezing level, the chart); 3. what forecasters are saying; 4. latest reports; 5. the sno-parks shrink to one line ("No snow at the sno-parks since ...").
- **Background is out of the way in both.** This date in past seasons, the SNOTEL stations table, how the estimate works, the full NWS discussion text, per-model detail tables, and other sources start collapsed (a disclosure the reader opens) or sit under a "More about this page" area at the bottom that would become its own page. Show one collapsed and one opened state somewhere so Peter can judge both.
- **NWAC is a link only** (its terms forbid scraping): no NWAC summary text in any variant. Label the other summaries "Summary written by AI; check the source." The Mountain-Forecast link goes to https://www.mountain-forecast.com/ (home page only). Near the model chart, show ECMWF's credit: "Based on data and products of the European Centre for Medium-Range Weather Forecasts (ECMWF), licence CC BY 4.0." (full wording in `docs/Data-sources.md`).

## Directions

| # | File | Direction |
| --- | --- | --- |
| 01 | `01-peterdore-dark.html` | Peter's own consulting site, peterdore.co: graphite background (#111 to #303030 steps), text #e2e8f0, cyan #22d3ee and rose #ff3860 accents, Raleway headings and DM Sans body. Rose for "not enough snow", cyan for snow. |
| 02 | `02-peterdore-light.html` | The same peterdore.co type (Raleway, DM Sans) and its cyan/rose pair used as ink on a cool snow white (not cream), with cyan-dim #0e7490 and rose-dim #8a001f for text-safe contrast. |
| 03 | `03-meteo-grid.html` | A national weather service's clean grid (think MeteoSwiss): pure white, strict 12-column grid, one signal red, data set large in a grotesk (Schibsted Grotesk). The verdict leads. |
| 04 | `04-topo-quad.html` | A USGS topographic quad: map paper white, contour brown, water blue, vegetation green tint, contour lines drawn behind the header; Source Serif 4 and Public Sans; chart lines styled like map symbols. |
| 05 | `05-ranger-sign.html` | Forest Service routed wood signs: deep brown and cream-yellow letters, sign-board panels for the two sno-parks, Overpass (highway-sign letters) for figures. |
| 06 | `06-trail-map.html` | A ski area trail map: snow white, sky blue, pine green, and the green circle / blue square / black diamond used to mark verdicts; Bricolage Grotesque. Playful but legible. |
| 07 | `07-ash-and-ember.html` | The volcano itself: pumice and ash grays, basalt near-black text, one ember orange used only for warnings; Archivo in mixed widths; a large mountain profile in the header with the current snow line drawn on it. |
| 08 | `08-avalanche-bulletin.html` | An avalanche bulletin: navy, white and safety yellow, Barlow Condensed for figures and Barlow for text; a dense dashboard first screen with the verdict as a big rated banner. |
| 09 | `09-alpenglow.html` | Dawn on the crater: a deep indigo to alpenglow pink header, snow white body, Instrument Serif headings with Figtree text; calm, spacious, the depth number as the one big moment. |
