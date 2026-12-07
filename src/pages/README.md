# src/pages

`peak/[mountain]/index.astro`: a mountain's page at `/peak/<id>/` (ADR-0017), one for each live mountain (`src/lib/liveMountains.ts`). It lays out the header, the desktop menu (the Mountains list, then the sections), the sections, the footer and the bottom tabs, and loads `src/client/page.ts`.

`peak/[mountain]/[park].astro`: a sno-park's own page at `/peak/<id>/<slug>/` for each of a live mountain's sno-parks after the first (plan 04; today Lone Butte), with `src/client/parkPage.ts`. The slug comes from the sno-park's name (`src/lib/peakPaths.ts`).

`share.astro`: the share image's page (plan 07), exactly 1200 by 630, linked from nowhere and kept out of search. `scripts/share-image.mjs` screenshots it each refresh as `share.jpg`; `src/client/sharePage.ts` fills it and sets `<html data-share>` to ready or failed.

`[...frontDoor].astro`: the front door at `/` (ADR-0020, layout 4), built only once two or more mountains are live (`HAS_FRONT_DOOR`). The old addresses (`/` while one mountain is live, and `/lone-butte/`) forward by `public/_redirects` (ADR-0024), which `src/lib/peakPaths.test.ts` holds to the page paths.
