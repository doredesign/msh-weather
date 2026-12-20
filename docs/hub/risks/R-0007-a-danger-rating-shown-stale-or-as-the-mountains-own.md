---
id: R-0007
title: A danger rating shows after it has expired, or reads as being about Mount St. Helens alone
status: open
likelihood: low
impact: high
topics: [ui, data-sources]
mitigation: Plan 12, the page decides from its own clock whether NWAC's forecast is still in force and shows no rating once it is not, and always words it as NWAC's rating for the West Slopes South zone
---

An avalanche danger rating is the one thing on the page a reader may act on with their life. Two ways it could mislead (plan 12, not built yet):

- **Stale.** A forecast is valid for one day and expires at 6 PM Pacific. If the fetch fails, or NWAC stops for the season, yesterday's "moderate" could sit on the page through a "high" day. The avalanche.org API's guidance says displays "must be published and expired accordingly". So the expiry is checked by the page at the moment it is read, not by the refresh: a held or missing part can only ever make the rating disappear.
- **Too local.** The rating is for a zone that runs from the Mount Rainier area to south of Mount St. Helens, with bands from 3,500 to 8,000 ft; the summit is above the top band. Shading the 3D mountain by it makes it look surveyed slope by slope. The wording, the key under the mountain and the link to NWAC's full forecast say whose rating it is and what it covers.

If either happened: take the section and the layer off the page until fixed, and tell NWAC.
