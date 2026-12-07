# src/client

The browser scripts, bundled by Astro from `src/pages/index.astro`, `src/pages/lone-butte.astro` and `src/pages/share.astro`. It fetches this run's JSON from `data/` at load (as the old page did), keeps the reader's choices in one state value (`state.ts`), and fills the sections.

- `page.ts`: the main page's entry, Marble Mountain's. Loads, checks, renders, and holds the actions (season, level, base, period, depth chart). Sends the old `#lone-butte` link to Lone Butte's page.
- `parkPage.ts`: the entry of a sno-park's own page (Lone Butte, plan 04): the header, 7-day, snow depth charts, reports and background for that sno-park, with only the depth chart's actions.
- `pageData.ts`: the page's mountain from its JSON island (`island.ts`, written by `JsonIsland.astro`), then fetching and checking that mountain's three JSON files, for both pages.
- `frontDoor.ts`: the front door at `/`: each live mountain's snow at its base, from its `data.json`.
- `dom.ts`: building elements with `createElement`, `createElementNS` and `textContent`. Nothing parses markup; fetched and AI-written text stays text.
- `headerView.ts`, `mountainView.ts`, `chartView.ts`, `sevenDayView.ts`, `snowDepthView.ts`, `notesView.ts`: one file per part of the page. `snowDepthView.ts` holds the three snow charts: this season (with its station picker and range switch), past seasons, and the calibration chart.
- `satelliteView.ts`: the header's satellite view. The photo itself is a plain image in the page (the last published view), so it never waits on a script. This file adds the pass dates, the credit's year and the stale note from `satellite.json`, swaps in the drawn skyline only when no view has been published (the image is missing), and hands the checked `satellite.json` on to the 3D view.
- `mountain3dStart.ts`, `mountain3dView.ts`, `mountain3dScene.ts`, `mountain3dGestures.ts`: the header's satellite view in 3D (plan 03). The start file waits for the page's data and `satellite.json`, checks for WebGL 2, then loads the rest as a separate chunk (three.js, about 135 KB compressed), fades the view in over the still and wires the sky bar (routes, zoom, back to the start). Any failure leaves the still. The view writes `data-from`, `data-heading`, `data-tilt`, `data-zoom` and `data-layers` on `#mountain-3d` for the browser tests. The limits and the touch rules are in `src/lib/mountain3d.ts`.
- `sharePage.ts`: the share image's page (plan 07): the words from `src/lib/shareImage.ts`, the 3D view from its opening view with no routes (`hasRoutes: false`), then `<html data-share>` set to ready, or to failed with the reason in `data-share-error`.
- `tooltip.ts`: the one readout box every chart uses. A mouse leaving a chart hides it; a lifted finger does not, so a tap's readout stays until the next tap.
- `menus.ts`: section order, the desktop scroll spy list, the phone bottom tabs and More sheet.

All logic worth testing lives in `src/lib`; this layer is checked by the Playwright specs in `e2e/`.
