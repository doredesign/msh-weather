---
id: ADR-0014
title: Lone Butte moves to a page of its own, and the main page becomes Marble Mountain's
status: accepted
date: 2026-12-04
decision-makers: [peter]
topics: [ui, architecture]
---

## Context

Lone Butte was on the old page because its snow is good to know, but it sits far from Mount St. Helens and doesn't fit a Mount St. Helens page. Peter wanted it at hand without being woven through the page, and reachable from the main page without much scrolling (plan 04).

## Options

1. **Its own page, `/lone-butte/`,** built from the same sections with the sno-park fixed, linked from the main page's first screen.
2. A closed "Lone Butte" section at the foot of the main page.
3. Keep the sno-park switches, starting on Marble Mountain.

## Outcome

Option 1 (Peter, 2026-12-04). Each page is about one sno-park, so the sno-park switch is gone; `MoreSection` shows the page's own estimate method and links (`SourceLink.park`); the main page's header links to Lone Butte beside the refresh time, and the snow depth heading links to it too; the old `#lone-butte` link forwards to the new page. The pipeline still estimates both.

## Consequences

The main page's code no longer carries a sno-park choice. Lone Butte's page has no mountain view, season switch or menus. A third sno-park would get a page the same way.
