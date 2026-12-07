# Mount Shasta: setup report

Written by `scripts/mountain-setup.py` on 2026-12-07, from:

```
python3 -I scripts/mountain-setup.py mt-shasta --summit 41.40917,-122.1948451 --name "Mount Shasta" --base bunnyflat:41.3551534,-122.2330647 --source "Summit: USGS GNIS feature 266054, Mount Shasta (Summit), from the GNIS California names file (checked 2026-12-07). Bunny Flat: USGS GNIS feature 257698, Bunny Flat (Flat), from the same file; the Forest Service's Shasta-Trinity National Forest page Bunny Flat, https://www.fs.usda.gov/r05/shasta-trinity/recreation/trails/bunny-flat, places the trailhead's parking area there but gives no coordinates, and its handout Access to the Mt. Shasta Wilderness, https://www.fs.usda.gov/media/134728, gives it as 6,900 feet (checked 2026-12-07). Heights: USGS 3DEP at each point."
```

Where the points come from: Summit: USGS GNIS feature 266054, Mount Shasta (Summit), from the GNIS California names file (checked 2026-12-07). Bunny Flat: USGS GNIS feature 257698, Bunny Flat (Flat), from the same file; the Forest Service's Shasta-Trinity National Forest page Bunny Flat, https://www.fs.usda.gov/r05/shasta-trinity/recreation/trails/bunny-flat, places the trailhead's parking area there but gives no coordinates, and its handout Access to the Mt. Shasta Wilderness, https://www.fs.usda.gov/media/134728, gives it as 6,900 feet (checked 2026-12-07). Heights: USGS 3DEP at each point.

The draft config is `mountains/mt-shasta.json`. Every field the script could not decide is a `{"draft": "..."}` object, which the config reader refuses, so the draft cannot run until a person has filled them in (the checklist at the end).

## Checks

- Every point lies in UTM zone 10 (the satellite grid's zone).
- Every point is inside NWS coverage (api.weather.gov `/points` answered for each).
- Forecast office: **MFR** (the summit's; its forecast discussion is the one to quote).

## Points

| Point | Lat, lon | Elevation | From | USGS 3DEP there | NWS grid | Office | State (nearest town) |
| --- | --- | --- | --- | --- | --- | --- | --- |
| summit | 41.40917, -122.1948451 | 14,159 ft | USGS 3DEP ground height at the point | 14,159 ft | MFR/119,27 | MFR | CA (Mount Shasta) |
| bunnyflat | 41.3551534, -122.2330647 | 6,981 ft | USGS 3DEP ground height at the point | 6,981 ft | MFR/118,25 | MFR | CA (Mount Shasta) |

## NWS grid cells

Each base's and station's NWS forecast comes from one grid cell, chosen here once and kept in the config, never looked up by a refresh (ADR-0021). A cell's forecast is for its own ground height, so where the cell a place sits in stands more than 300 ft above or below it, the neighbor closest to its height is chosen instead. The summit keeps its own cell: the pipeline moves the forecast's temperature up to each level.

- bunnyflat: its own cell MFR/118,25 stands at 7,644 ft, 663 ft above it, more than 300 ft off. Chosen instead: the neighbor closest to its height, MFR/117,25, at 6,785 ft, 196 ft below it.

## NOMADS boxes

- GFS: north 41.75, south 41.0, west -122.5, east -121.75: the 0.25 degree grid lines with at least one cell beyond every point.
- HRRR: north 41.5, south 41.3, west -122.35, east -122.1: at least 2 of HRRR's 3 km cells beyond every point (the pipeline reads the 4 nearest grid points), rounded outward to 0.05 degrees.

## SNOTEL candidates

Active stations within 40 km (25 mi) of the summit, nearest first, from NRCS AWDB station metadata. The draft lists them all; keep the ones the page uses. NOHRSC id: the AWDB shefId, kept only when NOAA NOHRSC's Northwest snow depth file of 2026-12-06 carries it (the pipeline's fallback when AWDB fails).

| # | Station | Triplet | From summit | Bearing | Elevation | Record since | Seasons | NOHRSC id |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |

## Snow at each base

Q-0013 (Peter, 2026-12-04). A base is **measured** when a station is at it (here: within 1 mile and 500 ft), **fitted** when past depth readings exist, **nearest-station** when a station is within 10 miles, within 1,000 ft of the base (500 ft for a Washington or Oregon base below 4,000 ft) and on the same side of the mountain (bearings from the summit within 60 degrees), preferring the smallest height gap; otherwise **none**.

### bunnyflat

6,981 ft, 208 degrees (SSW) from the summit; height gap allowed 1,000 ft.

**none**: no station passes the rule, so this base gets no snow number.

Stations within 15 miles of the base:

| Station | Distance | Height | Round the mountain | Passes the nearest-station rule |
| --- | --- | --- | --- | --- |
| none | | | | |

## Still to pick

- [ ] The summit's height: 14,159 ft is USGS 3DEP's ground at the summit point; use the published summit height if there is one (pass it as the third number of --summit).
- [ ] Each level's place name (`levels[].place`), in a climber's words.
- [ ] The mid level's height (`levels[1].elev_ft`) and the place it stands for.
- [ ] Which SNOTEL stations the page shows: trim `stations` to them, and give each a short key.
- [ ] Which bases are sno-parks (`parks`), and each one's name.
- [ ] The access block (a land manager's status page), if the mountain has one; otherwise leave it out.
- [ ] The written sources to summarize (`notes`), each with its row in `docs/Data-sources.md`, approved by Peter.
- [ ] The ground: look over the skyline (`mountains/<id>/skyline.json`) and the viewpoint; pick the climbing routes and trails in `mountains/<id>/setup.json` from the trail candidates, and the mid level's place as a skyline mark; run `--ground <id>` again; upload `r2/` with `npx tsx src/scripts/ground/uploadGround.ts` (Peter runs it).
- [ ] Run `python3 -I scripts/mountain-setup.py --check <id>` until it passes.

## Ground

- Contour heights for the center fit: 2,550, 2,800, 3,050, 3,300, 3,550, 3,800 m (0.59 to 0.88 of the summit's 14,159 ft).
- Where the ground around the summit stops falling: not within 15,000 m; the farthest base is 6,807 m from the summit. The rule's radius: **15,000 m** (held to the 15,000 m most).
- Median ground on rings round the summit: 1 km 3,749 m, 2 km 3,276 m, 3 km 2,991 m, 4 km 2,685 m, 5 km 2,418 m, 6 km 2,213 m, 7 km 2,044 m, 8 km 1,910 m, 9 km 1,776 m, 10 km 1,654 m, 11 km 1,560 m, 12 km 1,456 m, 13 km 1,375 m, 14 km 1,323 m, 15 km 1,223 m, 16 km 1,184 m
- The rule's grid: 15,600 m each way; heightmap cells of 50 m.
- The rule's view: 41.1176, -122.4012, eye 1,600 m (ground there 1,541 m), 16 degrees either side of the summit.
- The config's: radius 15,000 m, grid 15,600 m each way (the same as the rules); viewpoint 41.1176, -122.4012 (0 m from the rule's), eye 1,600 m. The config's are used.

How well the contours fit circles (rms: how far the kept points lie from their circle; dropped: points too far off, such as canyons, ridges and an open crater side):

| Height | Circle radius | rms | Kept | Dropped | Its center from the overall |
| --- | --- | --- | --- | --- | --- |
| 2,550 m | 4,477 m | 272 m | 715 | 5 | 194 m |
| 2,800 m | 3,598 m | 226 m | 704 | 16 | 13 m |
| 3,050 m | 2,852 m | 253 m | 720 | 0 | 15 m |
| 3,300 m | 2,200 m | 334 m | 720 | 0 | 88 m |
| 3,550 m | 1,642 m | 362 m | 720 | 0 | 64 m |
| 3,800 m | 1,013 m | 179 m | 720 | 0 | 394 m |

Fitted center: 41.408341, -122.201852, 592 m at 261 degrees from the summit point; the heights' centers lie 13 to 394 m from it. The grid is centered on 41.408346, -122.201851, 0.6 m from the fit (allowed 2 m).

Routes drawn that a person must confirm:

- Bunny Flat Trail (03W05, climbing): The start of the Avalanche Gulch climb; its mapped line stops short of Horse Camp, and the route above is cross-country with no Forest Service line (copy-draft.md, question 7)
- Sand Flat Trail (03W01, trails): The Forest Service's alternative start to Bunny Flat, under other trails (copy-draft.md, question 7)

## Trail candidates

Every named Forest Service trail with a piece inside the 3D view's circle, highest first (EDW, public domain). Pick the climbing routes, the trail round the mountain and the trails worth drawing into `setup.json`.

| Number | Name | Inside the circle | Ground | Nearest the center | Drawn |
| --- | --- | --- | --- | --- | --- |
| 03W31 | OLD SKI BOWL | 3.4 km | 2,392 to 2,883 m | 3,196 m |  |
| 03W16 | NORTH GATE | 5.3 km | 2,115 to 2,631 m | 4,178 m |  |
| 02W01 | CLEAR CREEK | 3.5 km | 1,964 to 2,525 m | 4,734 m |  |
| 03W02 | GRAY BUTTE | 2.1 km | 2,268 to 2,406 m | 5,889 m |  |
| 02W25 | BREWER CREEK | 2.1 km | 2,223 to 2,364 m | 5,606 m |  |
| 03W38 | PANTHER SPRING | 0.3 km | 2,342 to 2,359 m | 5,401 m |  |
| 03W37 | PANTHER MEADOWS | 0.9 km | 2,275 to 2,358 m | 5,380 m |  |
| 03W39 | PANTHER CAUSEWAY | 0.2 km | 2,342 to 2,345 m | 5,497 m |  |
| 03W01 | SAND FLAT | 1.6 km | 2,072 to 2,289 m | 5,309 m | yes |
| 5705 | WHALEBACK | 2.1 km | 2,249 to 2,283 m | 13,227 m |  |
| 03W05 | BUNNY FLAT | 1.6 km | 2,113 to 2,242 m | 5,571 m | yes |
| 03W32 | INCONSTANCE | 3.0 km | 2,002 to 2,171 m | 6,642 m |  |
| 03W35 | RED FIR RIDGE | 3.3 km | 2,019 to 2,164 m | 6,065 m |  |
| 03W23 | COQUETTE | 2.0 km | 1,901 to 2,089 m | 5,958 m |  |
| 5706 | MILITARY | 18.0 km | 1,415 to 1,993 m | 10,544 m |  |
| 03W19 | BOLAM | 2.8 km | 1,666 to 1,992 m | 6,864 m |  |
| 5709 | SUPRISE LAKE | 3.8 km | 1,787 to 1,957 m | 12,293 m |  |
| 5707 | POMEROY ROAD | 2.2 km | 1,759 to 1,919 m | 14,558 m |  |
| 04W01 | BLACK BUTTE | 3.9 km | 1,376 to 1,910 m | 12,261 m |  |
| 03W33 | WHITNEY FALLS | 0.1 km | 1,895 to 1,907 m | 7,289 m |  |
| 04W07 | JOHN EVERITT VISTA | 0.1 km | 1,846 to 1,859 m | 9,214 m |  |
| 04W53 | COSMIC CONNECTOR | 5.5 km | 1,641 to 1,850 m | 8,743 m |  |
| 04W45 |  BEAR SPRINGS | 15.1 km | 1,114 to 1,850 m | 8,954 m |  |
| 04W54 | PYROCLASM | 1.8 km | 1,594 to 1,764 m | 9,002 m |  |
| 5712 | KENDELL XMAS TREE | 0.1 km | 1,754 to 1,759 m | 14,876 m |  |
| 04W61 | MARMOTS HIDEOUT | 0.6 km | 1,703 to 1,734 m | 12,239 m |  |
| 04W55 | SUPERNATURAL SINGLETRACK | 3.0 km | 1,594 to 1,729 m | 9,376 m |  |
| 04W60 | EVERITT TRAVERSE | 2.0 km | 1,639 to 1,704 m | 12,256 m |  |
| 5732 | MCKENZIE | 27.4 km | 1,476 to 1,699 m | 9,696 m |  |
| 04W58 | HUCKLEBERRY LOOP | 9.4 km | 1,570 to 1,675 m | 10,157 m |  |
| 04W56 |  CRAGS VIEW | 2.0 km | 1,603 to 1,640 m | 10,108 m |  |
| 04W59 | CHIPMUNK | 1.5 km | 1,589 to 1,639 m | 11,502 m |  |
| 04W47 | MUIRS ASCENSION | 7.8 km | 1,199 to 1,639 m | 9,265 m |  |
| 04W46 | STEAM DONKEY | 3.0 km | 1,302 to 1,535 m | 11,015 m |  |
| 04W48 | STRAWBERRY VALLEY | 1.6 km | 1,441 to 1,529 m | 9,941 m |  |
| 04W42 | SISSON'S | 2.6 km | 1,223 to 1,471 m | 9,342 m |  |
| 04W09 | BLACK LAVA | 1.1 km | 1,358 to 1,416 m | 10,106 m |  |
| 04W49 | LEMURIAN DELIRIUM | 2.7 km | 1,199 to 1,412 m | 9,871 m |  |
| 04W52 | MOON DOGGIE | 1.8 km | 1,269 to 1,345 m | 10,465 m |  |
| 04W30 | GATEWAY | 9.6 km | 1,197 to 1,340 m | 10,612 m |  |
| 04W34 | MARLY | 1.5 km | 1,280 to 1,317 m | 11,028 m |  |
| 04W32 | TUNNEL | 0.8 km | 1,239 to 1,297 m | 11,036 m |  |
| 04W36 | STUMP | 1.3 km | 1,249 to 1,285 m | 11,138 m |  |
| 04W39 | PIG FARM | 0.8 km | 1,218 to 1,262 m | 11,663 m |  |
| 04W38 | MY TRAIL | 1.1 km | 1,216 to 1,254 m | 11,430 m |  |
| 04W41 | FOUNDATION | 0.1 km | 1,236 to 1,241 m | 11,385 m |  |
| 04W40 | LOLLIPOP | 0.9 km | 1,198 to 1,223 m | 11,637 m |  |
