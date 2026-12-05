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
- [ ] timberline: keep Mt Hood Test Site in `stations`; the config has no field yet that says a base's snow is nearest-station (plan 08).
- [ ] The access block (a land manager's status page), if the mountain has one; otherwise leave it out.
- [ ] The written sources to summarize, each with its row in `docs/Data-sources.md`, approved by Peter.
- [ ] The terrain files (`r2/terrain/<id>/`, `r2/ground/<id>/`, uploaded to the R2 bucket, never committed), skyline, viewpoint and routes.
- [ ] Run `python3 -I scripts/mountain-setup.py --check <id>` until it passes.
