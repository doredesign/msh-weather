# Mount Hood: setup report

Written by `scripts/mountain-setup.py` on 2026-12-04, from:

```
python3 -I scripts/mountain-setup.py mt-hood --summit 45.3733674,-121.6957784 --name "Mount Hood" --base timberline:45.3309,-121.7113 --source "Summit: USGS GNIS feature 1143711, Mount Hood (Summit), from the GNIS Oregon names file (checked 2026-12-04). Timberline: the Forest Service's Mt. Hood National Forest page Timberline Lodge & Ski Area, https://www.fs.usda.gov/r06/mthood/recreation/timberline-lodge-ski-area (checked 2026-12-04). Heights: USGS 3DEP at each point."
```

Where the points come from: Summit: USGS GNIS feature 1143711, Mount Hood (Summit), from the GNIS Oregon names file (checked 2026-12-04). Timberline: the Forest Service's Mt. Hood National Forest page Timberline Lodge & Ski Area, https://www.fs.usda.gov/r06/mthood/recreation/timberline-lodge-ski-area (checked 2026-12-04). Heights: USGS 3DEP at each point.

The draft config is `mountains/mt-hood.json`. Every field the script could not decide is a `{"draft": "..."}` object, which the config reader refuses, so the draft cannot run until a person has filled them in (the checklist at the end).

## Checks

- Every point lies in UTM zone 10 (the satellite grid's zone).
- Every point is inside NWS coverage (api.weather.gov `/points` answered for each).
- Forecast office: **PQR** (the summit's; its forecast discussion is the one to quote).

## Points

| Point      | Lat, lon                 | Elevation | From                                 | USGS 3DEP there | NWS grid   | Office | State (nearest town) |
| ---------- | ------------------------ | --------- | ------------------------------------ | --------------- | ---------- | ------ | -------------------- |
| summit     | 45.3733674, -121.6957784 | 11,235 ft | USGS 3DEP ground height at the point | 11,235 ft       | PQR/143,91 | PQR    | OR (Government Camp) |
| timberline | 45.3309, -121.7113       | 5,939 ft  | USGS 3DEP ground height at the point | 5,939 ft        | PQR/142,89 | PQR    | OR (Government Camp) |

## NWS grid cells

Each base's and station's NWS forecast comes from one grid cell, chosen here once and kept in the config, never looked up by a refresh (ADR-0021). A cell's forecast is for its own ground height, so where the cell a place sits in stands more than 300 ft above or below it, the neighbor closest to its height is chosen instead. The summit keeps its own cell: the pipeline moves the forecast's temperature up to each level.

- timberline: its own cell PQR/142,89 stands at 6,339 ft, 400 ft above it, more than 300 ft off. Chosen instead: the neighbor closest to its height, PQR/143,89, at 6,086 ft, 147 ft above it.
- Mt Hood Test Site: its own cell PQR/142,88 stands at 4,843 ft, 537 ft below it, more than 300 ft off. Chosen instead: the neighbor closest to its height, PQR/143,88, at 5,056 ft, 324 ft below it.
- Red Hill: its own cell PQR/144,95 stands at 4,236 ft, 174 ft below it; kept.
- Fifteenmile: its own cell PQR/148,89 stands at 5,404 ft, 566 ft below it, more than 300 ft off. Chosen instead: the neighbor closest to its height, PQR/148,88, at 5,699 ft, 271 ft below it.
- Mud Ridge: its own cell PQR/141,85 stands at 3,448 ft, 622 ft below it, more than 300 ft off. Chosen instead: the neighbor closest to its height, PQR/140,86, at 4,052 ft, 18 ft below it.
- Blazed Alder: its own cell PQR/138,94 stands at 3,215 ft, 445 ft below it, more than 300 ft off. Chosen instead: the neighbor closest to its height, PQR/139,94, at 3,599 ft, 61 ft below it.
- Clear Lake: its own cell PDT/33,95 stands at 3,773 ft, 37 ft below it; kept.
- South Fork Bull Run: its own cell PQR/133,96 stands at 2,628 ft, 62 ft below it; kept.
- Greenpoint: its own cell PQR/145,102 stands at 3,287 ft, 33 ft below it; kept.
- North Fork: its own cell PQR/135,101 stands at 3,156 ft, 86 ft above it; kept.
- Clackamas Lake: its own cell PQR/139,78 stands at 3,399 ft, 1 ft below it; kept.

## NOMADS boxes

- GFS: north 45.75, south 45.0, west -122.0, east -121.25: the 0.25 degree grid lines with at least one cell beyond every point.
- HRRR: north 45.45, south 45.25, west -121.8, east -121.6: at least 2 of HRRR's 3 km cells beyond every point (the pipeline reads the 4 nearest grid points), rounded outward to 0.05 degrees.

## SNOTEL candidates

Active stations within 40 km (25 mi) of the summit, nearest first, from NRCS AWDB station metadata. The draft lists them all; keep the ones the page uses. NOHRSC id: the AWDB shefId, kept only when NOAA NOHRSC's Northwest snow depth file of 2026-12-03 carries it (the pipeline's fallback when AWDB fails).

| #   | Station             | Triplet      | From summit       | Bearing   | Elevation | Record since | Seasons | NOHRSC id |
| --- | ------------------- | ------------ | ----------------- | --------- | --------- | ------------ | ------- | --------- |
| 1   | Mt Hood Test Site   | 651:OR:SNTL  | 6.0 km (3.7 mi)   | 195 (SSW) | 5,380 ft  | 1979-10-01   | 47      | MTHO3     |
| 2   | Red Hill            | 712:OR:SNTL  | 10.1 km (6.3 mi)  | 356 (N)   | 4,410 ft  | 1978-10-01   | 48      | REDO3     |
| 3   | Fifteenmile         | 1314:OR:SNTL | 13.2 km (8.2 mi)  | 100 (E)   | 5,970 ft  | 2022-09-21   | 4       | FFMO3     |
| 4   | Mud Ridge           | 655:OR:SNTL  | 13.7 km (8.5 mi)  | 194 (SSW) | 4,070 ft  | 1978-10-01   | 48      | MUDO3     |
| 5   | Blazed Alder        | 351:OR:SNTL  | 13.9 km (8.7 mi)  | 296 (WNW) | 3,660 ft  | 1979-10-01   | 47      | BLAO3     |
| 6   | Clear Lake          | 401:OR:SNTL  | 20.6 km (12.8 mi) | 179 (S)   | 3,810 ft  | 1979-10-01   | 47      | CLKO3     |
| 7   | South Fork Bull Run | 925:OR:SNTL  | 27.4 km (17.0 mi) | 287 (WNW) | 2,690 ft  | 1997-09-18   | 29      | SFBO3     |
| 8   | Greenpoint          | 504:OR:SNTL  | 27.7 km (17.2 mi) | 359 (N)   | 3,320 ft  | 1978-10-01   | 48      | GRPO3     |
| 9   | North Fork          | 666:OR:SNTL  | 31.0 km (19.3 mi) | 310 (NW)  | 3,070 ft  | 1978-10-01   | 48      | NFRO3     |
| 10  | Clackamas Lake      | 398:OR:SNTL  | 31.1 km (19.3 mi) | 189 (S)   | 3,400 ft  | 1979-10-01   | 47      | CLLO3     |

## Snow at each base

Q-0013 (Peter, 2026-12-04). A base is **measured** when a station is at it (here: within 1 mile and 500 ft), **fitted** when past depth readings exist, **nearest-station** when a station is within 10 miles, within 1,000 ft of the base (500 ft for a Washington or Oregon base below 4,000 ft) and on the same side of the mountain (bearings from the summit within 60 degrees), preferring the smallest height gap; otherwise **none**.

### timberline

5,939 ft, 194 degrees (SSW) from the summit; height gap allowed 1,000 ft.

**nearest-station**: Mt Hood Test Site (651:OR:SNTL), 0.7 mi away, 559 ft below the base, 1 degree round the mountain from it.

Stations within 15 miles of the base:

| Station                         | Distance | Height         | Round the mountain | Passes the nearest-station rule                    |
| ------------------------------- | -------- | -------------- | ------------------ | -------------------------------------------------- |
| Mt Hood Test Site (651:OR:SNTL) | 0.7 mi   | 559 ft below   | 1 degree           | yes                                                |
| Mud Ridge (655:OR:SNTL)         | 5.5 mi   | 1,869 ft below | 1 degree           | no: height gap too big                             |
| Fifteenmile (1314:OR:SNTL)      | 8.9 mi   | 31 ft above    | 94 degrees         | no: other side of the mountain                     |
| Red Hill (712:OR:SNTL)          | 9.2 mi   | 1,529 ft below | 162 degrees        | no: height gap too big, other side of the mountain |
| Blazed Alder (351:OR:SNTL)      | 9.7 mi   | 2,279 ft below | 102 degrees        | no: height gap too big, other side of the mountain |
| Clear Lake (401:OR:SNTL)        | 9.9 mi   | 2,129 ft below | 15 degrees         | no: height gap too big                             |

## Still to pick

- [ ] The summit's height: 11,235 ft is USGS 3DEP's ground at the summit point; use the published summit height if there is one (pass it as the third number of --summit).
- [ ] Each level's place name (`levels[].place`), in a climber's words.
- [ ] The mid level's height (`levels[1].elev_ft`) and the place it stands for.
- [ ] Which SNOTEL stations the page shows: trim `stations` to them, and give each a short key.
- [ ] timberline: keep Mt Hood Test Site in `stations` under the key `mt-hood-test-site`, which its `snow` block names.
- [ ] Which bases are sno-parks (`parks`), and each one's name.
- [ ] The access block (a land manager's status page), if the mountain has one; otherwise leave it out.
- [ ] The written sources to summarize (`notes`), each with its row in `docs/Data-sources.md`, approved by Peter.
- [ ] The ground: look over the skyline (`mountains/<id>/skyline.json`) and the viewpoint; pick the climbing routes and trails in `mountains/<id>/setup.json` from the trail candidates, and the mid level's place as a skyline mark; run `--ground <id>` again; upload `r2/` with `npx tsx src/scripts/ground/uploadGround.ts` (Peter runs it).
- [ ] Run `python3 -I scripts/mountain-setup.py --check <id>` until it passes.

## Ground

- Contour heights for the center fit: 2,000, 2,200, 2,400, 2,600, 2,800, 3,000 m (0.59 to 0.88 of the summit's 11,235 ft).
- Where the ground around the summit stops falling: 10,000 m; the farthest base is 4,881 m from the summit. The rule's radius: **10,000 m**.
- Median ground on rings round the summit: 1 km 2,747 m, 2 km 2,319 m, 3 km 2,058 m, 4 km 1,846 m, 5 km 1,650 m, 6 km 1,498 m, 7 km 1,379 m, 8 km 1,258 m, 9 km 1,165 m, 10 km 1,098 m, 11 km 1,133 m, 12 km 1,176 m, 13 km 1,121 m, 14 km 1,119 m, 15 km 1,100 m, 16 km 1,060 m
- The rule's grid: 10,800 m each way; heightmap cells of 40 m.
- The rule's view: 45.1602, -121.7737, eye 1,100 m (ground there 1,008 m), 16 degrees either side of the summit.
- The config's: radius 10,000 m, grid 10,800 m each way (the same as the rules); viewpoint 45.1602, -121.7737 (0 m from the rule's), eye 1,100 m. The config's are used.

How well the contours fit circles (rms: how far the kept points lie from their circle; dropped: points too far off, such as canyons, ridges and an open crater side):

| Height  | Circle radius | rms   | Kept | Dropped | Its center from the overall |
| ------- | ------------- | ----- | ---- | ------- | --------------------------- |
| 2,000 m | 3,247 m       | 346 m | 720  | 0       | 249 m                       |
| 2,200 m | 2,485 m       | 279 m | 720  | 0       | 112 m                       |
| 2,400 m | 1,876 m       | 190 m | 720  | 0       | 55 m                        |
| 2,600 m | 1,383 m       | 99 m  | 720  | 0       | 52 m                        |
| 2,800 m | 958 m         | 103 m | 720  | 0       | 134 m                       |
| 3,000 m | 639 m         | 89 m  | 720  | 0       | 169 m                       |

Fitted center: 45.370846, -121.696958, 295 m at 198 degrees from the summit point; the heights' centers lie 52 to 249 m from it. The grid is centered on 45.370848, -121.696955, 0.3 m from the fit (allowed 2 m).

Routes drawn that a person must confirm:

- Mountaineer Trail 798 (south side route, Timberline Lodge to Silcox Hut) (798, climbing): Likely the start of the south side climbing route; the route above Silcox Hut has no Forest Service line
- Timberline Trail 600 (600, loowit): The trail round the mountain, drawn in the layer the site names loowit after St. Helens' Loowit Trail

## Trail candidates

Every named Forest Service trail with a piece inside the 3D view's circle, highest first (EDW, public domain). Pick the climbing routes, the trail round the mountain and the trails worth drawing into `setup.json`.

| Number       | Name                           | Inside the circle | Ground           | Nearest the center | Drawn |
| ------------ | ------------------------------ | ----------------- | ---------------- | ------------------ | ----- |
| 600B         | COOPER SPUR                    | 2.9 km            | 2,026 to 2,585 m | 1,815 m            |       |
| 600          | TIMBERLINE                     | 45.9 km           | 1,014 to 2,237 m | 2,778 m            | yes   |
| 600D         | BARRETT SPUR                   | 1.9 km            | 1,776 to 2,229 m | 2,994 m            |       |
| 798          | MOUNTAINEER                    | 4.2 km            | 1,792 to 2,118 m | 3,051 m            | yes   |
| 600X         | ELIOT GLACIER                  | 1.7 km            | 1,787 to 2,083 m | 3,258 m            |       |
| 600A         | TILLY JANE                     | 2.4 km            | 1,748 to 2,029 m | 3,636 m            |       |
| 600M         | MCNEIL POINT                   | 1.4 km            | 1,747 to 1,929 m | 3,600 m            |       |
| 778          | PARADISE PARK                  | 7.4 km            | 1,128 to 1,893 m | 3,875 m            |       |
| 2000         | PCT: MT HOOD                   | 33.2 km           | 847 to 1,857 m   | 4,151 m            |       |
| 600T5        | TIMBERLINE LODGE T5            | 0.2 km            | 1,817 to 1,851 m | 4,357 m            |       |
| 600T4        | TIMBERLINE LODGE T4            | 0.2 km            | 1,816 to 1,843 m | 4,365 m            |       |
| 600T3        | TIMBERLINE LODGE T3            | 0.1 km            | 1,817 to 1,829 m | 4,436 m            |       |
| 600C         | DOLLAR LAKE                    | 0.3 km            | 1,770 to 1,826 m | 4,526 m            |       |
| 771          | YOCUM RIDGE                    | 6.1 km            | 1,173 to 1,825 m | 3,491 m            |       |
| 600T1B       | TIMBERLINE LODGE T1B           | 0.1 km            | 1,817 to 1,818 m | 4,514 m            |       |
| 600T1        | TIMBERLINE LODGE T1            | 0.2 km            | 1,810 to 1,817 m | 4,530 m            |       |
| 600T2        | TIMBERLINE LODGE T2            | 0.2 km            | 1,795 to 1,812 m | 4,500 m            |       |
| SNO-661      | GLADE NORDIC                   | 4.2 km            | 1,222 to 1,809 m | 4,592 m            |       |
| SNO-642      | WAGON ROAD NORDIC              | 3.5 km            | 1,333 to 1,783 m | 5,105 m            |       |
| 600H         | EDEN PARK                      | 2.6 km            | 1,615 to 1,776 m | 4,294 m            |       |
| 757          | PARADISE PARK LOOP             | 3.8 km            | 1,523 to 1,770 m | 4,194 m            |       |
| 667          | UMBRELLA FALLS                 | 5.0 km            | 1,390 to 1,761 m | 4,769 m            |       |
| 630          | PINNACLE RIDGE                 | 4.8 km            | 1,138 to 1,757 m | 4,719 m            |       |
| 643A         | POLALLIE RIDGE                 | 4.3 km            | 1,284 to 1,748 m | 4,977 m            |       |
| SNO-643      | TILLY JANE NORDIC              | 4.2 km            | 1,167 to 1,747 m | 4,950 m            |       |
| 643          | TILLY JANE SKI                 | 4.3 km            | 1,167 to 1,747 m | 4,950 m            |       |
| 779          | HIDDEN LAKE                    | 6.2 km            | 1,004 to 1,742 m | 4,602 m            |       |
| SNO-2645     | WEST LEG NORDIC                | 8.2 km            | 1,217 to 1,734 m | 4,995 m            |       |
| 647          | BLUEGRASS RIDGE                | 9.6 km            | 1,103 to 1,733 m | 6,669 m            |       |
| SNO-2645A    | WESTLEG NORDIC BYPASS          | 3.8 km            | 1,440 to 1,731 m | 5,027 m            |       |
| 626          | VISTA RIDGE                    | 3.9 km            | 1,374 to 1,725 m | 5,024 m            |       |
| 652          | GNARL RIDGE                    | 1.5 km            | 1,608 to 1,722 m | 5,427 m            |       |
| 646          | NEWTON CREEK                   | 2.8 km            | 1,407 to 1,710 m | 4,402 m            |       |
| 625          | MAZAMA                         | 5.8 km            | 1,031 to 1,709 m | 4,458 m            |       |
| 647C         | ELK MOUNTAIN VISTA             | 0.3 km            | 1,687 to 1,708 m | 7,787 m            |       |
| 652A         | GNARL RIDGE CUT OFF            | 0.9 km            | 1,571 to 1,687 m | 5,778 m            |       |
| 647B         | ELK MEADOWS BLUEGRASS TIE      | 0.5 km            | 1,553 to 1,683 m | 7,232 m            |       |
| SNO-660      | ALPINE NORDIC                  | 3.4 km            | 1,239 to 1,679 m | 5,274 m            |       |
| 631          | ELK COVE                       | 7.3 km            | 996 to 1,666 m   | 4,342 m            |       |
| 645          | ELK MEADOWS                    | 12.0 km           | 1,091 to 1,608 m | 6,490 m            |       |
| 667C         | SAHALIE FALLS                  | 3.2 km            | 1,359 to 1,581 m | 5,841 m            |       |
| 645A         | ELK MEADOWS PERIMETER          | 1.0 km            | 1,535 to 1,580 m | 6,586 m            |       |
| 644          | LAMBERSON SPUR                 | 2.6 km            | 1,161 to 1,570 m | 7,196 m            |       |
| 775          | ZIGZAG MOUNTAIN                | 5.7 km            | 1,373 to 1,549 m | 5,616 m            |       |
| SNO-684      | BENNETT PASS                   | 2.9 km            | 1,432 to 1,484 m | 8,097 m            |       |
| SNO-661A     | ALPINE GLADE CONNECTOR         | 0.5 km            | 1,429 to 1,482 m | 6,493 m            |       |
| 772A         | BURNT LAKE SOUTH               | 0.8 km            | 1,304 to 1,453 m | 9,454 m            |       |
| SNO-663      | YELLOWJACKET NORDIC            | 4.9 km            | 1,277 to 1,450 m | 6,429 m            |       |
| SNO-662      | UPPER WHITE RIVER NORDIC       | 1.6 km            | 1,307 to 1,426 m | 6,295 m            |       |
| SNO-682A     | POCKET CREEK TIE NORDIC        | 1.5 km            | 1,305 to 1,423 m | 7,837 m            |       |
| SNO-663B     | EAST LEG TIE NORDIC            | 1.9 km            | 1,313 to 1,402 m | 7,074 m            |       |
| 772          | BURNT LAKE NORTH               | 6.7 km            | 807 to 1,394 m   | 7,245 m            |       |
| SNO-677      | BOY SCOUT RIDGE CUTOFF         | 0.1 km            | 1,340 to 1,348 m | 8,126 m            |       |
| 627          | MCGEE CREEK                    | 2.5 km            | 1,056 to 1,341 m | 6,699 m            |       |
| SNO-681      | TEACUP NORDIC                  | 2.1 km            | 1,296 to 1,337 m | 7,844 m            |       |
| SNO-682      | POCKET CREEK NORDIC            | 2.0 km            | 1,156 to 1,326 m | 8,725 m            |       |
| SNO-660B     | ALPINE LOOP NORDIC             | 0.3 km            | 1,309 to 1,324 m | 7,514 m            |       |
| 754          | CAMP CREEK LOOP                | 1.8 km            | 1,243 to 1,317 m | 7,439 m            |       |
| SNO-754      | CAMP CREEK LOOP NORDIC         | 1.8 km            | 1,243 to 1,317 m | 7,439 m            |       |
| SNO-679A     | MEADOWS CREEK NORDIC           | 2.6 km            | 1,203 to 1,315 m | 8,153 m            |       |
| SNO-670      | TEACUP TIE NORDIC              | 0.1 km            | 1,298 to 1,302 m | 8,321 m            |       |
| SNO-777      | SNOWBUNNY NORDIC               | 3.0 km            | 1,168 to 1,300 m | 8,112 m            |       |
| 785          | TOP SPUR                       | 0.7 km            | 1,196 to 1,299 m | 7,489 m            |       |
| SNO-4800     | 4800 ROAD SNOW                 | 3.5 km            | 1,173 to 1,290 m | 7,642 m            |       |
| SNO-2600.228 | WHITE AWAY                     | 1.4 km            | 1,186 to 1,271 m | 8,294 m            |       |
| 485          | GRAVE TRAIL                    | 1.6 km            | 1,128 to 1,269 m | 9,689 m            |       |
| 670          | BARLOW RIDGE                   | 0.6 km            | 1,206 to 1,267 m | 9,828 m            |       |
| SNO-755B     | SKIWAY NORDIC                  | 1.2 km            | 1,159 to 1,263 m | 7,894 m            |       |
| 755          | CROSSTOWN                      | 4.3 km            | 1,105 to 1,249 m | 7,928 m            |       |
| SNO-755      | CROSSTOWN (SNOW)               | 4.3 km            | 1,105 to 1,249 m | 7,928 m            |       |
| SNO-675      | MEADOWS CREEK CONNECTOR NORDIC | 0.2 km            | 1,245 to 1,248 m | 9,215 m            |       |
| 755B         | SKIWAY                         | 1.0 km            | 1,160 to 1,240 m | 8,066 m            |       |
| SNO-691      | SUMMIT                         | 3.0 km            | 1,128 to 1,219 m | 8,629 m            |       |
| 691          | SUMMIT                         | 3.2 km            | 1,129 to 1,219 m | 8,629 m            |       |
| 601A         | BARLOW                         | 1.1 km            | 1,150 to 1,210 m | 8,611 m            |       |
| SNO-601A     | BARLOW NORDIC                  | 1.1 km            | 1,149 to 1,210 m | 8,611 m            |       |
| SNO-691A     | HEMLOCK NORDIC                 | 1.1 km            | 1,150 to 1,206 m | 8,495 m            |       |
| SNO-679      | MEADOWS CREEK TIE NORDIC       | 0.7 km            | 1,188 to 1,206 m | 9,871 m            |       |
| 669          | BARLOW CREEK                   | 0.1 km            | 1,205 to 1,206 m | 9,966 m            |       |
| 755A         | WALLY'S TIE                    | 0.4 km            | 1,197 to 1,203 m | 8,385 m            |       |
| SNO-755A     | WALLY'S TIE NORDIC             | 0.4 km            | 1,197 to 1,203 m | 8,385 m            |       |
| SNO-753      | MAGGIE'S NORDIC                | 0.7 km            | 1,138 to 1,166 m | 8,970 m            |       |
| 753          | MAGGIE'S                       | 0.7 km            | 1,138 to 1,166 m | 8,970 m            |       |
| SNO-2656A    | TRILLIUM WINTER ACCESS HILL    | 0.4 km            | 1,142 to 1,165 m | 9,654 m            |       |
| SNO-691B     | LAKE ROAD NORDIC               | 1.2 km            | 1,128 to 1,160 m | 9,629 m            |       |
| SNO-689      | RED TOP MEADOWS NORDIC         | 0.2 km            | 1,141 to 1,151 m | 9,901 m            |       |
| SNO-2656D    | TRILLIUM-BARLOW NORDIC         | 1.1 km            | 1,117 to 1,150 m | 9,005 m            |       |
| SNO-752      | LUCY'S NORDIC                  | 0.3 km            | 1,141 to 1,149 m | 9,152 m            |       |
| 752          | LUCY'S                         | 0.3 km            | 1,141 to 1,149 m | 9,152 m            |       |
| SNO-692A     | ENID LAKE NORDIC               | 0.7 km            | 1,085 to 1,129 m | 9,208 m            |       |
| 664          | MIRROR LAKE                    | 0.3 km            | 1,096 to 1,112 m | 9,838 m            |       |
| SNO-664      | MIRROR LAKE SNOWSHOE           | 0.3 km            | 1,094 to 1,112 m | 9,838 m            |       |
| SNO-692B     | GLACIER VIEW NORDIC            | 1.4 km            | 1,055 to 1,111 m | 9,579 m            |       |
| SNO-692      | KURTS KONNECTION NORDIC        | 0.5 km            | 1,086 to 1,111 m | 9,823 m            |       |
| 650          | EAST FORK                      | 6.1 km            | 986 to 1,111 m   | 9,381 m            |       |
| 795          | PIONEER BRIDLE                 | 1.9 km            | 990 to 1,108 m   | 9,477 m            |       |
| SNO-795      | PIONEER BRIDLE NORDIC          | 1.9 km            | 990 to 1,108 m   | 9,477 m            |       |
| 650B         | TAMANAWAS TIE                  | 0.6 km            | 1,029 to 1,094 m | 9,398 m            |       |
| 650A         | TAMANAWAS FALLS                | 1.0 km            | 968 to 1,062 m   | 9,085 m            |       |
| 797          | RAMONA FALLS                   | 2.8 km            | 863 to 1,056 m   | 6,346 m            |       |
| 795C         | LITTLE ZIGZAG FALLS            | 0.8 km            | 957 to 1,025 m   | 9,576 m            |       |
| 770          | SANDY RIVER                    | 1.3 km            | 786 to 847 m     | 8,988 m            |       |
