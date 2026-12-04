---
id: Q-0011
title: May the share image leave out the Copernicus credit, which its legal notice asks for on modified data?
status: answered
ask: [peter]
raised: 2026-12-04
topics: [licensing, ui]
answered: 2026-12-04
answer: No. The share image keeps a small credit with only the Copernicus notice, "Contains modified Copernicus Sentinel data [year]", and drops the terrain credit (Peter, "the small text needs to be there").
---

Plan 07. Peter asked for the small credit line at the bottom of the share image to go (2026-12-04), and the mockups in `mockups/share-image/` now have none. The share image is modified Sentinel-2 data, and the Copernicus Sentinel data legal notice (`docs/Data-sources.md`) says modified data must carry "Contains modified Copernicus Sentinel data [Year]". A link preview shows the image on its own, with no caption or page around it, so the page's own credit does not travel with it. Whether a credit only in the image's alt text or on the linked page is enough has not been checked against the notice.

The terrain credit (U.S. Geological Survey 3DEP) can go either way: USGS data is public domain.

Proposal: keep only "Contains modified Copernicus Sentinel data 2026" on the image, small and quiet, and drop the terrain credit. The share page is not built until this and Q-0010 are answered.
