---
id: ADR-0011
title: The satellite view is the header's mountain, close under the readouts, with the drawing kept until it loads
status: superseded
superseded-by: ADR-0013
date: 2026-12-04
decision-makers: [peter]
topics: [ui, data-sources]
---

## Context

Q-0005 asked where plan 02's satellite view goes. Five layouts were in `mockups/satellite-view/`. Peter picked the first, the photo in place of the drawn skyline, and asked for less space above the summit: "the text can be over the 3d section (sky)", keeping some margin between the text and the mountain itself. In the mockup the render carried 140 empty rows of sky, which pushed the summit far below the readouts.

## Options

1. **Layout 1, the header photo** (chosen by Peter), with the age line and credit under it.
2. A switch between drawing and photo, a section of its own, inside the elevation picker, or at the top of snow depth (layouts 2 to 5).

## Outcome

Layout 1 (Peter, 2026-12-04). How it was built, by the session (Peter can reverse any of these):

- **The space above the summit:** the pipeline now keeps 8 rows of sky instead of 140 (`MSH_SCENE.sky_rows`). The sky is transparent, so trimming it looks the same as letting the readouts overlap it, and the gap above the mountain is one Tailwind margin in `SiteHeader.astro` (about 20 px at every width). A browser test holds at least 16 px.
- **Loading:** `satellite.json` is fetched apart from the page's data. The drawn skyline shows until the photo has loaded, and stays for good when nothing is published yet (404). Any other failure keeps the drawing and is reported in the console.
- **The ragged foot:** the render's lower edge is transparent, so the page's color sits behind the bottom third of the image and a fade takes the dark forest into it, in light and dark.
- **The line under the photo** is worded on the page from the pipeline's shares ("Mostly from the satellite pass on Dec 2. Each spot shows its latest clear view, so some date from Nov 4 to Nov 20."), then the Copernicus credit with the passes' year. The footer's data line names Copernicus Sentinel-2 too.

## Consequences

The header's height changes slightly when the photo replaces the drawing (the photo is about 19% of the width tall, the drawing about 16%). On phones the photo keeps a 9rem minimum height and crops its sides, as the drawing does. The image address carries the run's time, so a browser never shows an old image under a new date line.
