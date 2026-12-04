---
id: ADR-0013
title: The header photo loads as a plain image of the last published view, with a note when it is stale
status: proposed
date: 2026-12-04
decision-makers: [peter]
topics: [ui, data-sources]
supersedes: ADR-0011
---

## Context

ADR-0011 put the satellite view in the header (layout 1, Peter's pick, unchanged here) but showed the drawn skyline until the page script had fetched `satellite.json` and loaded the photo. In dark mode the drawing is filled in the dark page color, so every load flashed a black mountain before the photo (Peter, 2026-12-04, on the live site). Peter wanted the flash gone, but "showing nothing and waiting doesn't seem like it's much better", and asked why the page didn't fall back to the last refresh's view and say so.

## Options

1. **The photo is a plain `<img>` of `/data/satellite.webp` in the built page.** The browser fetches it at once, with no script in the way. The bucket keeps the last published view (a cloudy or failed run publishes nothing), so this is always the last refresh's view. The drawing shows only when the image is missing, which means no view has ever been published.
2. Keep the script-driven swap, but start with nothing in the mountain's place. Peter turned this down.
3. Ship a baseline photo with the site. This goes stale between deploys and still swaps on every load.

## Outcome

Option 1. Everything from ADR-0011 holds (layout 1, 8 rows of sky, the gap above the summit, the fade, the date line and credit). Also:

- **A stale note.** When `made_utc` in `satellite.json` is more than `STALE_AFTER_HOURS` (30) old, the line under the photo adds "Not updated since Dec 3: newer satellite passes were too cloudy or could not be read, so recent snow may not show." The pass dates in the line already say how old each part of the view is.
- **The credit.** It shows in the page's markup from the start, then gains the passes' year once `satellite.json` arrives.
- **No cache-busting address.** The image is served with the data's 5 minute cache, so for up to 5 minutes after a refresh the image can be one run behind its date line.

## Consequences

A regression test holds the fix: with `satellite.json` never answering, in dark mode, the photo shows and the drawing does not. While nothing has been published, a dark-mode reader still sees the dark drawing. That lasts only until the first refresh with the satellite job publishes.
