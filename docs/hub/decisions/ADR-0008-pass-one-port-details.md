---
id: ADR-0008
title: Pass 1 of the port takes the old page's numbers, the look's layout, and builds charts as data drawn by the browser script
status: proposed
date: 2026-12-03
decision-makers: [claude]
topics: [ui, architecture]
---

## Context

Pass 1 of plan 01 rebuilt the page in Astro and Tailwind to match `mockups/look-3/1-two-numbers.html` (ADR-0006), with the old page (`reference/artifact-2026-12-02/`) as the bar for every number. Where the two disagreed, and where the rules (no markup from strings, pure `src/lib`, one `@theme` block) left a choice, a session chose.

## Options

Each call below had one other reasonable option, named beside it.

## Outcome

- **Numbers follow the old page where the mockup differed:** the snow depth projection and its range start from today's estimate (the mockup drew the pipeline's same-day projection, a drop on today); the 7-day sentence sums the NWS forecast's new snow (`sevenDayOutlook`) and sits under the 7-day heading (the mockup had no 7-day total); the base falls back to the usual season (December 15 to May 15) when the Forest Service status can't be read; "How the estimate works" keeps the old page's coefficients and typical errors (7 to 8 in, 6 to 7 in). Other option: the mockup's figures.
- **Charts are data:** `src/lib` returns each chart as a tree of plain SVG nodes and `src/client/dom.ts` draws it with `createElementNS`. Other option: build SVG directly in the browser script, untestable without a DOM.
- **Chart colors are theme variables:** `@theme static` emits every token, and the SVG names `var(--color-...)`. One color home. Other option: a second color map in TypeScript.
- **Animations:** the meteogram's draw and fade are `@keyframes` inside `@theme` with `pathLength="1"` on the lines, shown only with `motion-safe:`. Other option: drop the animation.
- **The credits footer uses `docs/Data-sources.md`'s wording,** not the mockup's longer line.
- **All three data files are required:** if any fails to load or lacks a field, the header says the data couldn't load, with the reason. The old page carried on without `forecast.json` or `climo.json`. Other option: partial pages.
- **Season view:** winter unless the link carries `#climbing`; the old page's `#lone-butte` still picks Lone Butte. The rule that picks the season from the date is still open (plan 01).
- **Small copy:** "lot" became "sno-park" in page copy (vocabulary); a "Projection range across models" key item was added to the snow depth chart (the old page had it); grid lines on the season and mountain charts share one gray.

## Consequences

The pure logic has 79 unit tests; the browser layer is covered only by `e2e/page.spec.ts`, so `npm run test:coverage` falls under its thresholds (Peter to decide: exclude `src/client` from coverage, or add a DOM test environment). Gaps against the old page are listed in plan 01's Log.
