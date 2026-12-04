# src/client

The browser script, bundled by Astro from `src/pages/index.astro`. It fetches this run's JSON from `data/` at load (as the old page did), keeps the reader's choices in one state value (`state.ts`), and fills the sections.

- `page.ts`: the entry. Loads, checks, renders, and holds the actions (season, sno-park, level, base, period).
- `dom.ts`: building elements with `createElement`, `createElementNS` and `textContent`. Nothing parses markup; fetched and AI-written text stays text.
- `headerView.ts`, `mountainView.ts`, `chartView.ts`, `sevenDayView.ts`, `snowDepthView.ts`, `notesView.ts`: one file per part of the page. `snowDepthView.ts` holds the three snow charts: this season (with its station picker and range switch), past seasons, and the calibration chart.
- `satelliteView.ts`: the header's satellite view. The photo itself is a plain image in the page (the last published view), so it never waits on a script. This file adds the pass dates, the credit's year and the stale note from `satellite.json`, and swaps in the drawn skyline only when no view has been published (the image is missing).
- `tooltip.ts`: the one readout box every chart uses. A mouse leaving a chart hides it; a lifted finger does not, so a tap's readout stays until the next tap.
- `menus.ts`: section order, the desktop scroll spy list, the phone bottom tabs and More sheet.

All logic worth testing lives in `src/lib`; this layer is checked by the Playwright specs in `e2e/`.
