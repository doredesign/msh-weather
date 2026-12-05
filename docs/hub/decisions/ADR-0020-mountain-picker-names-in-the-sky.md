---
id: ADR-0020
title: The mountain picker is layout 4, names in the sky, for now
status: accepted
date: 2026-12-04
decision-makers: [peter]
topics: [ui]
---

## Context

ADR-0017 made the site one page per mountain at `/peak/<mountain>`, with a front door. Plan 08, stage A, mocked up five ways for a reader to pick a mountain and move between them (`mockups/mountains/`).

## Options

1. **Conditions list:** the front door is a table comparing every mountain; an "Other mountains" button on each page.
2. **Summits to scale:** the summits drawn side by side at true height.
3. **Map and tabs:** a sketch map, and a row of mountain tabs on each page.
4. **Names in the sky:** the front door is the mountains' names set large in the alpenglow, each with its snow at the base; on phones and iPad the first bottom tab is the mountain you are on and opens a sheet of the others; on desktop a "Mountains" list sits above "On this page".
5. **A band of mountains:** no front door; a thin band of every mountain on every page.

## Outcome

Layout 4 (`mockups/mountains/4-names-in-the-sky.html`), Peter, 2026-12-04, "for now": it is the direction the site move to `/peak/<id>` builds on, and Peter may revisit it once real mountains are on it.

## Consequences

- The bottom tabs gain a mountain tab on phones and iPad, reusing the More sheet's pattern; the desktop menu gains a Mountains list. One sheet convention serves both (CLAUDE.md, one convention per job).
- The front door lists each mountain's snow at the base with its kind: measured, estimate, nearest station (ADR-0018) or no number.
