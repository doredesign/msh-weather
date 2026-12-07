# Mount Rainier: setup report

Written by `scripts/mountain-setup.py` on 2026-12-07, from:

```
python3 -I scripts/mountain-setup.py mt-rainier --summit 46.8528267,-121.7604408 --name "Mount Rainier" --base paradise:46.78622,-121.7353718 --source "Summit: USGS GNIS feature 1533614, Mount Rainier (Summit), from the GNIS Washington names file (checked 2026-12-07). Paradise: USGS GNIS feature 1533605, Paradise (Populated Place), from the same file; the National Park Service's page Paradise, https://www.nps.gov/mora/planyourvisit/paradise.htm, describes the place (the Jackson Visitor Center and the climbing start) but gives no coordinates (checked 2026-12-07). Heights: USGS 3DEP at each point."
```

Where the points come from: Summit: USGS GNIS feature 1533614, Mount Rainier (Summit), from the GNIS Washington names file (checked 2026-12-07). Paradise: USGS GNIS feature 1533605, Paradise (Populated Place), from the same file; the National Park Service's page Paradise, https://www.nps.gov/mora/planyourvisit/paradise.htm, describes the place (the Jackson Visitor Center and the climbing start) but gives no coordinates (checked 2026-12-07). Heights: USGS 3DEP at each point.

The draft config is `mountains/mt-rainier.json`. Every field the script could not decide is a `{"draft": "..."}` object, which the config reader refuses, so the draft cannot run until a person has filled them in (the checklist at the end).

## Checks

- Every point lies in UTM zone 10 (the satellite grid's zone).
- Every point is inside NWS coverage (api.weather.gov `/points` answered for each).
- Forecast office: **SEW** (the summit's; its forecast discussion is the one to quote).

## Points

| Point | Lat, lon | Elevation | From | USGS 3DEP there | NWS grid | Office | State (nearest town) |
| --- | --- | --- | --- | --- | --- | --- | --- |
| summit | 46.8528267, -121.7604408 | 14,406 ft | USGS 3DEP ground height at the point | 14,406 ft | SEW/136,29 | SEW | WA (Ashford) |
| paradise | 46.78622, -121.7353718 | 5,425 ft | USGS 3DEP ground height at the point | 5,425 ft | SEW/136,26 | SEW | WA (Ashford) |

## NWS grid cells

Each base's and station's NWS forecast comes from one grid cell, chosen here once and kept in the config, never looked up by a refresh (ADR-0021). A cell's forecast is for its own ground height, so where the cell a place sits in stands more than 300 ft above or below it, the neighbor closest to its height is chosen instead. The summit keeps its own cell: the pipeline moves the forecast's temperature up to each level.

- paradise: its own cell SEW/136,26 stands at 5,151 ft, 274 ft below it; kept.
- Paradise: its own cell SEW/135,26 stands at 4,813 ft, 337 ft below it, more than 300 ft off. Chosen instead: the neighbor closest to its height, SEW/136,26, at 5,151 ft, 1 ft above it.
- Mowich: its own cell SEW/130,34 stands at 2,851 ft, 319 ft below it, more than 300 ft off. Chosen instead: the neighbor closest to its height, SEW/129,33, at 3,182 ft, 12 ft above it.
- Cayuse Pass: its own cell SEW/143,29 stands at 4,580 ft, 680 ft below it, more than 300 ft off. Chosen instead: the neighbor closest to its height, SEW/143,30, at 5,262 ft, 2 ft above it.
- Morse Lake: its own cell PDT/56,173 stands at 5,404 ft, 4 ft above it; kept.
- Skate Creek: its own cell SEW/131,20 stands at 4,029 ft, 259 ft above it; kept.
- Burnt Mountain: its own cell SEW/132,39 stands at 4,203 ft, 43 ft above it; kept.
- Huckleberry Creek: its own cell SEW/143,38 stands at 2,635 ft, 385 ft above it, more than 300 ft off. Chosen instead: the neighbor closest to its height, SEW/143,39, at 2,283 ft, 33 ft above it.
- Corral Pass: its own cell SEW/147,35 stands at 5,351 ft, 459 ft below it, more than 300 ft off. Chosen instead: the neighbor closest to its height, SEW/148,35, at 5,814 ft, 4 ft above it.
- Bumping Ridge: its own cell PDT/60,168 stands at 4,603 ft, 3 ft above it; kept.
- White Pass E.S.: its own cell PDT/57,160 stands at 4,672 ft, 232 ft above it; kept.
- Pigtail Peak: its own cell PDT/56,159 stands at 5,827 ft, 27 ft above it; kept.
- Lynn Lake: its own cell SEW/138,46 stands at 3,225 ft, 675 ft below it, more than 300 ft off. Chosen instead: the neighbor closest to its height, SEW/139,45, at 3,862 ft, 38 ft below it.

## NOMADS boxes

- GFS: north 47.25, south 46.5, west -122.25, east -121.25: the 0.25 degree grid lines with at least one cell beyond every point.
- HRRR: north 46.95, south 46.7, west -121.85, east -121.65: at least 2 of HRRR's 3 km cells beyond every point (the pipeline reads the 4 nearest grid points), rounded outward to 0.05 degrees.

## SNOTEL candidates

Active stations within 40 km (25 mi) of the summit, nearest first, from NRCS AWDB station metadata. The draft lists them all; keep the ones the page uses. NOHRSC id: the AWDB shefId, kept only when NOAA NOHRSC's Northwest snow depth file of 2026-12-06 carries it (the pipeline's fallback when AWDB fails).

| # | Station | Triplet | From summit | Bearing | Elevation | Record since | Seasons | NOHRSC id |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 1 | Paradise | 679:WA:SNTL | 7.9 km (4.9 mi) | 173 (S) | 5,150 ft | 1979-10-01 | 47 | AFSW1 |
| 2 | Mowich | 941:WA:SNTL | 16.8 km (10.5 mi) | 300 (WNW) | 3,170 ft | 1998-09-30 | 28 | MHSW1 |
| 3 | Cayuse Pass | 1085:WA:SNTL | 17.3 km (10.7 mi) | 84 (E) | 5,260 ft | 2006-10-01 | 20 | none |
| 4 | Morse Lake | 642:WA:SNTL | 21.9 km (13.6 mi) | 74 (ENE) | 5,400 ft | 1978-10-01 | 48 | MRSW1 |
| 5 | Skate Creek | 1257:WA:SNTL | 23.9 km (14.8 mi) | 193 (SSW) | 3,770 ft | 2014-10-15 | 11 | SKTW1 |
| 6 | Burnt Mountain | 942:WA:SNTL | 25.3 km (15.7 mi) | 327 (NNW) | 4,160 ft | 1999-07-01 | 27 | BUSW1 |
| 7 | Huckleberry Creek | 928:WA:SNTL | 27.1 km (16.8 mi) | 29 (NNE) | 2,250 ft | 1997-10-01 | 29 | HKSW1 |
| 8 | Corral Pass | 418:WA:SNTL | 29.1 km (18.1 mi) | 50 (NE) | 5,810 ft | 1979-10-01 | 47 | COPW1 |
| 9 | Bumping Ridge | 375:WA:SNTL | 33.0 km (20.5 mi) | 98 (E) | 4,600 ft | 1978-10-01 | 48 | BMPW1 |
| 10 | White Pass E.S. | 863:WA:SNTL | 37.2 km (23.1 mi) | 129 (SE) | 4,440 ft | 1979-10-01 | 47 | WHPW1 |
| 11 | Pigtail Peak | 692:WA:SNTL | 38.4 km (23.9 mi) | 132 (SE) | 5,800 ft | 1979-10-01 | 47 | PGPW1 |
| 12 | Lynn Lake | 1069:WA:SNTL | 38.8 km (24.1 mi) | 358 (N) | 3,900 ft | 2007-08-30 | 19 | LAKW1 |

## Snow at each base

Q-0013 (Peter, 2026-12-04). A base is **measured** when a station is at it (here: within 1 mile and 500 ft), **fitted** when past depth readings exist, **nearest-station** when a station is within 10 miles, within 1,000 ft of the base (500 ft for a Washington or Oregon base below 4,000 ft) and on the same side of the mountain (bearings from the summit within 60 degrees), preferring the smallest height gap; otherwise **none**.

### paradise

5,425 ft, 166 degrees (SSE) from the summit; height gap allowed 1,000 ft.

**measured**: Paradise (679:WA:SNTL) is at the base, 0.6 mi away and 275 ft below it.

Stations within 15 miles of the base:

| Station | Distance | Height | Round the mountain | Passes the nearest-station rule |
| --- | --- | --- | --- | --- |
| Paradise (679:WA:SNTL) | 0.6 mi | 275 ft below | 7 degrees | yes |
| Skate Creek (1257:WA:SNTL) | 10.8 mi | 1,655 ft below | 27 degrees | no: more than 10 miles away, height gap too big |
| Cayuse Pass (1085:WA:SNTL) | 11.1 mi | 165 ft below | 82 degrees | no: more than 10 miles away, other side of the mountain |
| Mowich (941:WA:SNTL) | 14.2 mi | 2,255 ft below | 134 degrees | no: more than 10 miles away, height gap too big, other side of the mountain |
| Morse Lake (642:WA:SNTL) | 14.5 mi | 25 ft below | 91 degrees | no: more than 10 miles away, other side of the mountain |

## Still to pick

- [ ] The summit's height: 14,406 ft is USGS 3DEP's ground at the summit point; use the published summit height if there is one (pass it as the third number of --summit).
- [ ] Each level's place name (`levels[].place`), in a climber's words.
- [ ] The mid level's height (`levels[1].elev_ft`) and the place it stands for.
- [ ] Which SNOTEL stations the page shows: trim `stations` to them, and give each a short key.
- [ ] paradise: keep Paradise in `stations` under the key `paradise`, which its `snow` block names.
- [ ] Which bases are sno-parks (`parks`), and each one's name.
- [ ] The access block (a land manager's status page), if the mountain has one; otherwise leave it out.
- [ ] The written sources to summarize (`notes`), each with its row in `docs/Data-sources.md`, approved by Peter.
- [ ] The ground: look over the skyline (`mountains/<id>/skyline.json`) and the viewpoint; pick the climbing routes and trails in `mountains/<id>/setup.json` from the trail candidates, and the mid level's place as a skyline mark; run `--ground <id>` again; upload `r2/` with `npx tsx src/scripts/ground/uploadGround.ts` (Peter runs it).
- [ ] Run `python3 -I scripts/mountain-setup.py --check <id>` until it passes.

## Ground

- Contour heights for the center fit: 2,600, 2,850, 3,100, 3,350, 3,600, 3,850 m (0.59 to 0.88 of the summit's 14,406 ft).
- Where the ground around the summit stops falling: 12,000 m; the farthest base is 7,656 m from the summit. The rule's radius: **12,000 m**.
- Median ground on rings round the summit: 1 km 4,003 m, 2 km 3,376 m, 3 km 2,898 m, 4 km 2,571 m, 5 km 2,251 m, 6 km 1,964 m, 7 km 1,805 m, 8 km 1,710 m, 9 km 1,607 m, 10 km 1,507 m, 11 km 1,453 m, 12 km 1,341 m, 13 km 1,346 m, 14 km 1,299 m, 15 km 1,303 m, 16 km 1,218 m
- The rule's grid: 12,600 m each way; heightmap cells of 40 m.
- The rule's view: 46.5971, -121.6642, eye 400 m (ground there 339 m), 16 degrees either side of the summit.
- The config's: radius 12,000 m, grid 12,600 m each way (the same as the rules); viewpoint 46.5971, -121.6642 (0 m from the rule's), eye 400 m. The config's are used.

How well the contours fit circles (rms: how far the kept points lie from their circle; dropped: points too far off, such as canyons, ridges and an open crater side):

| Height | Circle radius | rms | Kept | Dropped | Its center from the overall |
| --- | --- | --- | --- | --- | --- |
| 2,600 m | 3,951 m | 480 m | 696 | 24 | 284 m |
| 2,850 m | 3,205 m | 352 m | 690 | 30 | 109 m |
| 3,100 m | 2,649 m | 315 m | 705 | 15 | 38 m |
| 3,350 m | 2,209 m | 309 m | 717 | 3 | 49 m |
| 3,600 m | 1,793 m | 359 m | 720 | 0 | 68 m |
| 3,850 m | 1,417 m | 343 m | 720 | 0 | 82 m |

Fitted center: 46.853971, -121.764969, 368 m at 290 degrees from the summit point; the heights' centers lie 38 to 284 m from it. The grid is centered on 46.85397, -121.764991, 1.7 m from the fit (allowed 2 m).

No routes drawn: the setup file names none, so routes.json lists none.

## Trail candidates

Every named Forest Service trail with a piece inside the 3D view's circle, highest first (EDW, public domain). Pick the climbing routes, the trail round the mountain and the trails worth drawing into `setup.json`.

| Number | Name | Inside the circle | Ground | Nearest the center | Drawn |
| --- | --- | --- | --- | --- | --- |
