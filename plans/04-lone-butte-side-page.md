# 04. Lone Butte on a page of its own

**Status:** Done
**Blocked by:** Nothing.
**Lands in:** `src/pages/` (a new page), `src/components/`, `src/client/`, `src/lib/` (settings, season view, page text), `e2e/`
**Last touched:** 2026-12-04, done: Peter looked at the page and approved it (session 2026-12-04-02).

## Problem and approach

Lone Butte was on the old page because its snow is good to know, but it sits far from Mount St. Helens and doesn't fit a Mount St. Helens page. Peter wants it easy to reach when he wants it and out of the way the rest of the time: a side trip, not part of the main thing.

Today it is woven through the page: one of the two winter readouts in the header, a sno-park switch on the 7-day, snow depth and how-the-estimate-works sections, half of the climbing-season sno-park line, its reports among the reports, its stations in the station table, and the old `#lone-butte` link.

The approach: **Lone Butte gets its own page, `/lone-butte`, and the main page becomes Marble Mountain's.** The Lone Butte page reuses the same sections with the sno-park fixed: its estimate and verdict at the top, its 7-day, its snow depth chart and past seasons, its reports, and how its estimate works. Nothing new is built for it, so it costs little to keep. Peter bookmarks it; the main page links to it from the first screen, with no scrolling. The pipeline does not change: it keeps working out both estimates, so nothing about Lone Butte's numbers is lost.

Options weighed:

1. **Its own page (proposed).** Out of the main page entirely, one bookmark away, and the main page's code loses its sno-park switch.
2. A closed "Lone Butte" section at the foot of the main page. Still on the page, still loaded with it, and not something to bookmark.
3. Keep the switches but start on Marble Mountain. Barely changes anything; Lone Butte is still in every section.

## Decisions

1. **Its own page at `/lone-butte`.** The old `#lone-butte` link sends the reader there, so old bookmarks keep working.
2. **The main page shows Marble Mountain only.** The sno-park switches go from the 7-day, snow depth and how-the-estimate-works sections. Lone Butte's reports (its WA State Parks grooming log, its Forest Service page, the Forest Road 30 plowing link) move to its page. The station table keeps every station, since Pepper Creek feeds both estimates, with its "used for" column as it is. The page's description (`SITE_DESCRIPTION` in `settings.ts`) drops Lone Butte.
3. **The header's winter readouts.** With Lone Butte gone there is one sno-park left for two readout slots. Peter (Q-0007): the second slot should change with the weather and the time of year, which is plan 05. Until plan 05 lands, it shows the new snow coming at Marble Mountain in the next 3 days (middle forecast), which suits early season.
4. **Where the link sits.** Peter wants it reachable without much scrolling (2026-12-04). Proposed: a small "Lone Butte sno-park" link in the header's top line, beside the time of the last refresh, styled like that time, so it is on the first screen at every width; a second one in the snow depth section heading, where the sno-park switch was. The screenshots at phone, iPad and desktop widths check that the top line still fits. The Lone Butte page has a plain header (its name, its estimate, a link back) without the mountain view.
5. **The page state keeps `park`,** set by the page rather than chosen by the reader, so each view keeps reading the same value and no view needs to know which page it is on.

## Read first

- `src/client/page.ts`, `src/client/state.ts` and `src/lib/seasonView.ts` (how the sno-park choice flows today, and the `#lone-butte` hash)
- `src/client/notesView.ts` (`renderParkToggles`, `renderReports`, `renderParksLine`)
- `src/components/README.md` and `src/pages/index.astro`

## Tasks

**Must**

- [x] `src/pages/lone-butte.astro` from the existing sections, with the sno-park fixed and no switches; the page script takes the sno-park from the page rather than from a reader's pick. Proved by e2e/page.spec.ts, "Lone Butte's page".
- [x] The main page fixed to Marble Mountain: switches removed, Lone Butte's reports moved, the climbing-season sno-park line about Marble Mountain only, the header's second winter readout as new snow coming at Marble Mountain until plan 05 replaces it (plan 05 landed in the same session). Proved by src/lib/pageText.test.ts and e2e/page.spec.ts.
- [x] `#lone-butte` on the main page goes to `/lone-butte`. Proved by e2e/page.spec.ts, "the old #lone-butte link opens Lone Butte's page".
- [x] The two links (header top line, snow depth heading). Proved by e2e/page.spec.ts, "links to Lone Butte's page from the first screen".
- [x] Unit tests for the page text that changes (the sno-park line, the readouts). Browser tests: the main page names no Lone Butte number and has no sno-park switch; `/lone-butte` shows its estimate, 7-day, chart and reports; the old `#lone-butte` link lands on it. Proved by src/lib/pageText.test.ts, src/lib/seasonView.test.ts and e2e/page.spec.ts.
- [x] Screenshots of both pages at phone, iPad and desktop widths, shown to Peter before the browser tests are final.

## Done when

- [x] The main page is about Mount St. Helens and Marble Mountain only, with a small link to Lone Butte on its first screen.
- [x] `/lone-butte` shows everything the old page showed for Lone Butte, from the same data.
- [x] `npm run verify` and `npx playwright test` pass.

## Left out on purpose

- Any change to the pipeline or the estimate.
- A Lone Butte weather view of its own (summit levels, the mountain chart): it never had one.
- A list or switcher for more sno-parks.

## Log

- 2026-12-04: Written from Peter's ask. Nothing built.
- 2026-12-04: Peter approved the own page, and wants the link reachable without much scrolling: moved from the footer to the header's top line.
- 2026-12-04: Q-0007 answered: the second readout changes with conditions (plan 05); new snow coming fills it until then.
- 2026-12-04: Built. Lone Butte's page reuses the 7-day, snow depth, reports and More sections with the sno-park fixed (`parkPage.ts`, `ParkHeader.astro`); the main page lost its sno-park switches; `MoreSection` shows each page's own estimate method and links; the old `#lone-butte` link forwards. `npm run verify` and all 71 browser tests pass. Screenshots taken at three widths; the last task waits on Peter's look.
- 2026-12-04: Peter looked at the Lone Butte page on the local site: "lone butte page is fine." Done.
