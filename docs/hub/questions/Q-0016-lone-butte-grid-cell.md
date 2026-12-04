---
id: Q-0016
title: Lone Butte's NWS grid cell is PQR/143,122 in the config, but api.weather.gov now puts its coordinates in PQR/144,123. Which should the page use?
status: open
ask: [peter]
raised: 2026-12-04
topics: [forecast, data-sources]
---

The setup script (plan 08, stage C) looked up every St. Helens point on api.weather.gov on 2026-12-04. The summit and Marble Mountain match the config. Lone Butte's coordinates (46.0443, -121.859) come back as PQR/144,123, but the config, and the old page before it, use PQR/143,122, a neighboring 2.5 km cell. The refresh still reads 143,122 without error, so nothing is broken; the question is which cell's forecast describes the sno-park.

Changing it moves Lone Butte's 7-day forecast and projection, so it goes through plan 08 with new goldens.

Proposal: check both cells' elevation against Lone Butte's 3,160 ft and use the closer one; if that is 144,123, switch and record why.
