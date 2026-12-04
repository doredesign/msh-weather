# src/pages

`index.astro`: the one page. It lays out the header, the desktop section menu, the sections and the footer, and loads `src/client/page.ts`.

`lone-butte.astro`: Lone Butte Sno-Park's own page (plan 04), with `src/client/parkPage.ts`.

`share.astro`: the share image's page (plan 07), exactly 1200 by 630, linked from nowhere and kept out of search. `scripts/share-image.mjs` screenshots it each refresh as `share.jpg`; `src/client/sharePage.ts` fills it and sets `<html data-share>` to ready or failed.
