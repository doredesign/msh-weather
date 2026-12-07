# Mount Adams: setup report

Written by `scripts/mountain-setup.py` on 2026-12-07, from:

```
python3 -I scripts/mountain-setup.py mt-adams --summit 46.2024372,-121.4907742 --name "Mount Adams" --base coldsprings:46.135752,-121.497575 --source "Summit: USGS GNIS feature 1515726, Mount Adams (Summit), from the GNIS Washington names file (checked 2026-12-07). Cold Springs: the Forest Service's Gifford Pinchot National Forest page Trailhead: South Climb (also called Cold Springs), https://www.fs.usda.gov/r06/giffordpinchot/recreation/trailhead-south-climb, its Latitude / Longitude (checked 2026-12-07). Heights: USGS 3DEP at each point."
```

Where the points come from: Summit: USGS GNIS feature 1515726, Mount Adams (Summit), from the GNIS Washington names file (checked 2026-12-07). Cold Springs: the Forest Service's Gifford Pinchot National Forest page Trailhead: South Climb (also called Cold Springs), https://www.fs.usda.gov/r06/giffordpinchot/recreation/trailhead-south-climb, its Latitude / Longitude (checked 2026-12-07). Heights: USGS 3DEP at each point.

The draft config is `mountains/mt-adams.json`. Every field the script could not decide is a `{"draft": "..."}` object, which the config reader refuses, so the draft cannot run until a person has filled them in (the checklist at the end).

## Checks

- Every point lies in UTM zone 10 (the satellite grid's zone).
- Every point is inside NWS coverage (api.weather.gov `/points` answered for each).
- Forecast office: **PDT** (the summit's; its forecast discussion is the one to quote).

## Points

| Point | Lat, lon | Elevation | From | USGS 3DEP there | NWS grid | Office | State (nearest town) |
| --- | --- | --- | --- | --- | --- | --- | --- |
| summit | 46.2024372, -121.4907742 | 12,276 ft | USGS 3DEP ground height at the point | 12,276 ft | PDT/49,141 | PDT | WA (Trout Lake) |
| coldsprings | 46.135752, -121.497575 | 5,560 ft | USGS 3DEP ground height at the point | 5,560 ft | PDT/48,137 | PDT | WA (Trout Lake) |

## NWS grid cells

Each base's and station's NWS forecast comes from one grid cell, chosen here once and kept in the config, never looked up by a refresh (ADR-0021). A cell's forecast is for its own ground height, so where the cell a place sits in stands more than 300 ft above or below it, the neighbor closest to its height is chosen instead. The summit keeps its own cell: the pipeline moves the forecast's temperature up to each level.

- coldsprings: its own cell PDT/48,137 stands at 4,567 ft, 993 ft below it, more than 300 ft off. Chosen instead: the neighbor closest to its height, PDT/49,137, at 5,328 ft, 232 ft below it.
- Potato Hill: its own cell PDT/50,147 stands at 4,892 ft, 412 ft above it, more than 300 ft off. Chosen instead: the neighbor closest to its height, PDT/51,147, at 4,446 ft, 34 ft below it.
- Surprise Lakes: its own cell PQR/147,124 stands at 4,199 ft, 81 ft below it; kept.
- Spencer Meadow: its own cell PQR/143,129 stands at 3,537 ft, 137 ft above it; kept.
- Lost Horse: its own cell PDT/64,145 stands at 4,829 ft, 271 ft below it; kept.
- Lone Pine: its own cell PQR/143,134 stands at 3,668 ft, 272 ft below it; kept.
- Pinto Rock: its own cell PQR/144,136 stands at 4,518 ft, 68 ft above it; kept.
- Pepper Creek: its own cell PQR/141,126 stands at 1,936 ft, 204 ft below it; kept.

## NOMADS boxes

- GFS: north 46.5, south 45.75, west -121.75, east -121.0: the 0.25 degree grid lines with at least one cell beyond every point.
- HRRR: north 46.3, south 46.05, west -121.6, east -121.4: at least 2 of HRRR's 3 km cells beyond every point (the pipeline reads the 4 nearest grid points), rounded outward to 0.05 degrees.

## SNOTEL candidates

Active stations within 40 km (25 mi) of the summit, nearest first, from NRCS AWDB station metadata. The draft lists them all; keep the ones the page uses. NOHRSC id: the AWDB shefId, kept only when NOAA NOHRSC's Northwest snow depth file of 2026-12-06 carries it (the pipeline's fallback when AWDB fails).

| # | Station | Triplet | From summit | Bearing | Elevation | Record since | Seasons | NOHRSC id |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 1 | Potato Hill | 702:WA:SNTL | 16.5 km (10.2 mi) | 354 (N) | 4,480 ft | 1980-10-01 | 46 | PTHW1 |
| 2 | Surprise Lakes | 804:WA:SNTL | 24.2 km (15.0 mi) | 240 (WSW) | 4,280 ft | 1978-10-01 | 48 | SPLW1 |
| 3 | Spencer Meadow | 776:WA:SNTL | 33.6 km (20.9 mi) | 266 (W) | 3,400 ft | 1980-10-01 | 46 | SPMW1 |
| 4 | Lost Horse | 599:WA:SNTL | 35.9 km (22.3 mi) | 61 (ENE) | 5,100 ft | 1989-10-01 | 37 | LOHW1 |
| 5 | Lone Pine | 591:WA:SNTL | 37.1 km (23.1 mi) | 282 (WNW) | 3,940 ft | 1978-10-01 | 48 | LPSW1 |
| 6 | Pinto Rock | 1263:WA:SNTL | 37.2 km (23.1 mi) | 291 (WNW) | 4,450 ft | 2014-10-01 | 12 | PINW1 |
| 7 | Pepper Creek | 1104:WA:SNTL | 37.5 km (23.3 mi) | 253 (WSW) | 2,140 ft | 2007-08-15 | 19 | PPCW1 |

## Snow at each base

Q-0013 (Peter, 2026-12-04). A base is **measured** when a station is at it (here: within 1 mile and 500 ft), **fitted** when past depth readings exist, **nearest-station** when a station is within 10 miles, within 1,000 ft of the base (500 ft for a Washington or Oregon base below 4,000 ft) and on the same side of the mountain (bearings from the summit within 60 degrees), preferring the smallest height gap; otherwise **none**.

### coldsprings

5,560 ft, 184 degrees (S) from the summit; height gap allowed 1,000 ft.

**none**: no station passes the rule, so this base gets no snow number.

Stations within 15 miles of the base:

| Station | Distance | Height | Round the mountain | Passes the nearest-station rule |
| --- | --- | --- | --- | --- |
| Surprise Lakes (804:WA:SNTL) | 13.0 mi | 1,280 ft below | 56 degrees | no: more than 10 miles away, height gap too big |
| Potato Hill (702:WA:SNTL) | 14.8 mi | 1,080 ft below | 170 degrees | no: more than 10 miles away, height gap too big, other side of the mountain |

## Still to pick

- [ ] The summit's height: 12,276 ft is USGS 3DEP's ground at the summit point; use the published summit height if there is one (pass it as the third number of --summit).
- [ ] Each level's place name (`levels[].place`), in a climber's words.
- [ ] The mid level's height (`levels[1].elev_ft`) and the place it stands for.
- [ ] Which SNOTEL stations the page shows: trim `stations` to them, and give each a short key.
- [ ] Which bases are sno-parks (`parks`), and each one's name.
- [ ] The access block (a land manager's status page), if the mountain has one; otherwise leave it out.
- [ ] The written sources to summarize (`notes`), each with its row in `docs/Data-sources.md`, approved by Peter.
- [ ] The ground: look over the skyline (`mountains/<id>/skyline.json`) and the viewpoint; pick the climbing routes and trails in `mountains/<id>/setup.json` from the trail candidates, and the mid level's place as a skyline mark; run `--ground <id>` again; upload `r2/` with `npx tsx src/scripts/ground/uploadGround.ts` (Peter runs it).
- [ ] Run `python3 -I scripts/mountain-setup.py --check <id>` until it passes.

## Ground

- Contour heights for the center fit: 2,200, 2,400, 2,650, 2,850, 3,100, 3,300 m (0.59 to 0.88 of the summit's 12,276 ft).
- Where the ground around the summit stops falling: not within 15,000 m; the farthest base is 7,442 m from the summit. The rule's radius: **15,000 m** (held to the 15,000 m most).
- Median ground on rings round the summit: 1 km 3,375 m, 2 km 2,747 m, 3 km 2,408 m, 4 km 2,197 m, 5 km 2,010 m, 6 km 1,868 m, 7 km 1,763 m, 8 km 1,635 m, 9 km 1,533 m, 10 km 1,426 m, 11 km 1,341 m, 12 km 1,284 m, 13 km 1,243 m, 14 km 1,197 m, 15 km 1,122 m, 16 km 1,066 m
- The rule's grid: 15,600 m each way; heightmap cells of 50 m.
- The rule's view: 45.8731, -121.5244, eye 500 m (ground there 434 m), 16 degrees either side of the summit.
- The config's: radius 15,000 m, grid 15,600 m each way (the same as the rules); viewpoint 45.8731, -121.5244 (0 m from the rule's), eye 500 m. The config's are used.

How well the contours fit circles (rms: how far the kept points lie from their circle; dropped: points too far off, such as canyons, ridges and an open crater side):

| Height | Circle radius | rms | Kept | Dropped | Its center from the overall |
| --- | --- | --- | --- | --- | --- |
| 2,200 m | 4,108 m | 524 m | 720 | 0 | 171 m |
| 2,400 m | 3,199 m | 492 m | 720 | 0 | 190 m |
| 2,650 m | 2,390 m | 432 m | 720 | 0 | 202 m |
| 2,850 m | 1,921 m | 344 m | 720 | 0 | 45 m |
| 3,100 m | 1,446 m | 269 m | 720 | 0 | 128 m |
| 3,300 m | 1,148 m | 231 m | 720 | 0 | 184 m |

Fitted center: 46.201494, -121.491505, 119 m at 208 degrees from the summit point; the heights' centers lie 45 to 202 m from it. The grid is centered on 46.201493, -121.491508, 0.3 m from the fit (allowed 2 m).

Routes drawn that a person must confirm:

- South Climb Trail (183, climbing): Cold Springs to below Lunch Counter; the climb above the trail's end has no Forest Service line (copy-draft.md, question 7)
- Round the Mountain Trail (9, loowit): South side only, from the Pacific Crest Trail to Bird Creek Meadows, drawn in the layer the site names loowit (copy-draft.md, question 7)

## Trail candidates

Every named Forest Service trail with a piece inside the 3D view's circle, highest first (EDW, public domain). Pick the climbing routes, the trail round the mountain and the trails worth drawing into `setup.json`.

| Number | Name | Inside the circle | Ground | Nearest the center | Drawn |
| --- | --- | --- | --- | --- | --- |
| 183 | SOUTH CLIMB | 5.2 km | 1,693 to 2,527 m | 3,588 m | yes |
| 114 | HIGHLINE | 8.7 km | 1,770 to 2,365 m | 3,757 m |  |
| 10 | HIGH CAMP | 1.3 km | 1,856 to 2,090 m | 5,181 m |  |
| 9 | ROUND THE MOUNTAIN | 12.1 km | 1,791 to 1,961 m | 4,709 m | yes |
| 11 | SNIPES MOUNTAIN | 8.5 km | 1,147 to 1,916 m | 6,398 m |  |
| 16 | SHORTHORN | 4.3 km | 1,431 to 1,874 m | 4,885 m |  |
| 2000 | PCT: GIFFORD PINCHOT | 40.0 km | 1,169 to 1,873 m | 5,792 m |  |
| 113 | KILLEN CREEK | 5.2 km | 1,399 to 1,856 m | 6,354 m |  |
| 112 | DIVIDE CAMP | 4.5 km | 1,438 to 1,837 m | 6,015 m |  |
| 9A | LOOKING GLASS LAKE | 1.3 km | 1,706 to 1,833 m | 5,227 m |  |
| 13 | MUDDY MEADOWS | 7.6 km | 1,341 to 1,784 m | 7,261 m |  |
| 12 | STAGMAN RIDGE | 6.6 km | 1,279 to 1,767 m | 6,874 m |  |
| 64 | RILEY CAMP | 7.2 km | 1,120 to 1,748 m | 6,055 m |  |
| 72 | COLD SPRINGS | 5.5 km | 1,150 to 1,679 m | 7,424 m |  |
| 117 | COUNCIL BLUFF | 0.3 km | 1,508 to 1,559 m | 13,615 m |  |
| 18 | TABLE MOUNTAIN | 6.9 km | 870 to 1,516 m | 11,150 m |  |
| 1 | BOUNDARY | 5.4 km | 1,289 to 1,507 m | 12,167 m |  |
| 71 | PINE WAY | 4.1 km | 1,305 to 1,499 m | 9,308 m |  |
| 73 | CROFTON RIDGE | 4.4 km | 1,277 to 1,451 m | 8,421 m |  |
| SNO-R2329 | 2329 SNOWMOBILE | 14.8 km | 1,297 to 1,446 m | 9,504 m |  |
| 64A | RILEY SOUTH | 2.8 km | 1,350 to 1,432 m | 9,460 m |  |
| 40 | GOTCHEN CREEK | 4.7 km | 1,093 to 1,412 m | 9,106 m |  |
| 136 | TAK TAK MEADOW | 2.2 km | 1,344 to 1,406 m | 10,710 m |  |
| 116 | HIGH LAKES | 11.5 km | 1,082 to 1,369 m | 12,852 m |  |
| 134 | TAKHLAKH LOOP | 1.4 km | 1,342 to 1,349 m | 11,426 m |  |
| 265 | EAST CANYON RIDGE | 2.0 km | 1,255 to 1,329 m | 13,159 m |  |
| 120 | KEENES | 0.9 km | 1,299 to 1,326 m | 12,722 m |  |
| SNO-R2300 | 2300 SLED | 6.8 km | 1,092 to 1,323 m | 10,810 m |  |
| SNO-R5601 | 5601 SNOWMOBILE | 2.5 km | 1,204 to 1,314 m | 12,973 m |  |
| 120A | LOOP | 1.9 km | 1,202 to 1,298 m | 13,253 m |  |
| 39 | MORRISON CREEK | 9.2 km | 1,007 to 1,277 m | 10,401 m |  |
| 116B | HORSESHOE LAKE | 0.3 km | 1,266 to 1,275 m | 13,286 m |  |
| 115 | SPRING CREEK | 1.7 km | 1,197 to 1,273 m | 13,560 m |  |
| 110 | GREEN MOUNTAIN | 0.6 km | 1,211 to 1,237 m | 14,528 m |  |
| 75 | SALT CREEK | 5.2 km | 958 to 1,128 m | 9,385 m |  |
| SNO-R82-181 | PIPELINE XC LOOP | 2.2 km | 1,004 to 1,088 m | 14,384 m |  |
| SNO-R9000 | 9000 SLED | 8.0 km | 814 to 1,085 m | 11,179 m |  |
| 39A | WICKY SHELTER | 0.5 km | 1,034 to 1,074 m | 12,564 m |  |
| 54 | BUCK CREEK | 3.0 km | 889 to 1,052 m | 12,846 m |  |
| 38 | WICKY CREEK | 2.5 km | 933 to 1,034 m | 13,008 m |  |
| 51 | BIG TREE | 1.2 km | 902 to 962 m | 14,023 m |  |
| 54A | WHITE SALMON RIVER | 0.6 km | 825 to 906 m | 14,807 m |  |
