# src/client

The browser script, bundled by Astro from `src/pages/index.astro`. It fetches this run's JSON from `data/` at load (as the old page did), keeps the reader's choices in one state value (`state.ts`), and fills the sections.

- `page.ts`: the entry. Loads, checks, renders, and holds the actions (season, sno-park, level, base, period).
- `dom.ts`: building elements with `createElement`, `createElementNS` and `textContent`. Nothing parses markup; fetched and AI-written text stays text.
- `headerView.ts`, `mountainView.ts`, `chartView.ts`, `tooltip.ts`, `sevenDayView.ts`, `snowDepthView.ts`, `notesView.ts`: one file per part of the page.
- `menus.ts`: section order, the desktop scroll spy list, the phone bottom tabs and More sheet.

All logic worth testing lives in `src/lib`; this layer is checked by the Playwright specs in `e2e/`.
