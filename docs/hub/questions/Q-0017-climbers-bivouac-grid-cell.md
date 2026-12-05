---
id: Q-0017
title: Climbers Bivouac (3,700 ft) is read from Marble Mountain's NWS grid cell, whose ground is 2,710 ft. Pin it to a cell nearer its height?
status: answered
ask: [peter]
raised: 2026-12-04
topics: [forecast]
answered: 2026-12-04
answer: Pin PQR/134,130 (Peter, 2026-12-04). And every point's cell is now chosen once by height and kept in the config, never looked up at run time. ADR-0021.
---

Found by the setup script's grid cell check (Q-0016). Bivouac's point has no NWS grid cell in the config, so each refresh looks it up on api.weather.gov, which answers PQR/135,129, the same cell as Marble Mountain Sno-Park. That cell's ground is 2,710 ft, 990 ft below the Bivouac. The neighboring cell PQR/134,130 stands at 3,691 ft.

What it touches: the NWS line in the mountain forecast's climbing season base level. The forecast already moves NWS temperatures to the Bivouac's height by a standard lapse rate, so temperatures are corrected; the precipitation, snow level and wind are the lower cell's. The other four models are read from their own profiles at the Bivouac's height and are not affected.

Options:

- **Pin PQR/134,130** in the config, as Lone Butte keeps a cell nearer its height. The NWS line at the Bivouac changes, through plan 08 with new goldens.
- **Leave it:** the lapse rate already handles the temperature, the number most affected by height.

Proposal: pin PQR/134,130, for the same reason Peter kept Lone Butte's.
