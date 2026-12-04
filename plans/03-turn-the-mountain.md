# 03. Turn the mountain: the header's satellite view in 3D, with routes

**Status:** Done
**Blocked by:** Nothing for stage A. Stage C needs Peter to apply the three.js dependency patch (ADR-0012).
**Lands in:** `mockups/turn-the-mountain/` (stage A), `pipeline/` (the grid recentered on the mountain's center; the satellite step writes one more file), `scripts/` (two one-off builds), `public/terrain/`, the Worker's data route, `src/client/`, `src/lib/`, `SiteHeader.astro`, `docs/Data-sources.md`
**Last touched:** 2026-12-04, done (session 2026-12-04-02). The two should items (a "seen from" label, naming a line on tap) were not built.

## Problem and approach

Peter wants the header's mountain usable: drag to turn it and see it from any side, zoom in a little (never out past the opening view, which itself should sit a bit closer than the still does now), and a switch that draws the climbing routes, the Loowit Trail, the roads (83 and 830) and a few major trails on it. Plan 02 left interactive 3D out "until a still image proves worth it"; Peter's ask is that proof, so this plan replaces plan 02's decision 1 for the header.

What we have: the satellite composite covers a square 19.2 km across around the summit at 10 m a pixel (`GRID_HALF_M`), and the still render keeps only ground within 9 km of the summit (`MSH_SCENE.radius_m`). Peter does not want more ground than that. So the view is a round island of real ground, and the design has to keep the reader looking at the mountain and make the island's edge disappear.

The approach in one line: the browser draws the elevation grid as a mesh with the top-down satellite photo laid on it, circling the mountain's own center, with tight limits on turning, tilting and zoom, the island's edge dissolving into the header's own sky colors, and gestures chosen so a vertical swipe always scrolls the page.

### How each hard part is handled

- **What the camera circles, and where the model is centered.** The mountain's own center, found from its shape rather than picked. Today the photo and elevation grid are centered on the summit (`MSH_SCENE.summit`), which is the high point on the crater's south rim, off to one side, so circling it would swing the mountain side to side as it turns. The cone is close to round, so its center is found by fitting circles: take the elevation contours at several heights on the cone, fit a circle to each by least squares, drop the points that sit far off each fit (the open north side of the crater and the lava flows that stick out), and take the middle of the fitted centers. A test on a made-up cone with a notch cut in one side checks it finds the true center. The center is worked out once by `scripts/msh-terrain.py`, which prints the heights it used and how far the center sits from the summit and the lava dome, and is stored as one named setting, `MOUNTAIN_CENTER` in `satellite_settings.py`. Then everything moves to it: the satellite grid (the same size, shifted, so no new ground), the 9 km circle the still keeps, the 3D view's faded circle and the point the camera circles. How high above the center the camera aims is set by eye in stage A, so the mountain sits centered in the frame. The still keeps its viewpoint and framing; only the ground it keeps shifts with the circle.
- **The edge of the map.** Two ways to hide it, and stage A shows both side by side so Peter can pick by eye. A **blur** smears the ground near the edge so it goes soft, but the ground is still there right up to the edge, and past it there is nothing to smear, so the soft edge still ends against the sky. A **fade** makes the ground gradually see-through near the edge, so it thins out into the header's sky colors and has no edge at all, like a ridge disappearing into haze. The proposal is the fade, possibly with a light blur in the same outer band if it looks better: (1) the ground fades to transparent over the last 1.5 km or so of the 9 km circle, so the header's CSS gradient (the alpenglow sky) shows through where the ground ends, which reads as haze; (2) distant ground takes on a little of the sky's color (aerial perspective), so the fade is not a hard ring; (3) the near edge fades into the page's snow white, as the still's foot already does; (4) the tilt limit keeps the camera low enough that the circle's far rim sits near the horizon, where haze is expected. The numbers (fade width, tilt range) are settled in stage A by eye, then live in `settings.ts`.
- **Swipe to read on a phone.** The canvas gets CSS `touch-action: pan-y`. The browser, not our code, then owns every vertical swipe and scrolls the page at once, with no delay or guessing; only sideways drags reach the script, and they turn the mountain. Pinch zooms the mountain. Tilt on a computer is a mouse drag up or down, within limits (from near level to looking down at about 35 degrees, settled in stage A). On a phone one finger can't tilt, because up and down belongs to the page; stage A tries a two finger up and down drag for tilt, as map apps use, and keeps it only if it never stops the page scrolling on Peter's phone. If it does, phones keep the opening tilt. The same trap on a desktop is the scroll wheel: the wheel always scrolls the page, and only Ctrl or ⌘ with the wheel, or a trackpad pinch (which browsers send as Ctrl and wheel), zooms. Mouse drag turns and tilts. Zoom in, zoom out and "back to the start" buttons cover anyone who doesn't find the gestures; arrow keys turn it when it has focus.
- **Zoom limits.** Never farther than the opening view. The closest zoom is set from the photo's own detail (about one photo pixel per two screen pixels), so zooming never shows mush. Zoom moves the camera toward that point; there is no panning, so the mountain's center stays the center of everything.
- **Lighting.** The photo is drawn as it is, with no added light: it already carries the real sun and shadow of the day it was taken. Seen from the north in December the mountain will look dark, because it is.
- **Weight and fallback.** The still image stays: it is what shows first, and what stays when WebGL is missing, fails, or loses its context. The 3D loads after the page's data has drawn, and replaces the still with a short cross-fade from the same viewpoint. Phones load a smaller photo than wide screens.

## Decisions

1. **What draws it.** three.js (Peter, 2026-12-04; ADR-0012), loaded only when the 3D view starts (a separate script, so the page's first load does not grow), with our own gesture handling in place of its OrbitControls (which takes every touch). Its size in this build is measured and reported in stage C.
2. **The terrain is a fixed file, not part of each refresh.** Proposed: a script (`scripts/msh-terrain.py`, beside `msh-skyline.py`) fetches USGS 3DEP once and writes a heightmap of the same ground as the satellite grid, at about 30 m, to `public/terrain/`. The mountain's shape does not change between refreshes; only the photo does. The satellite step's own DEM fetch stays for the still.
3. **The photo for 3D comes from the refresh.** Proposed: the satellite step also writes the top-down composite it already builds (stage A's `map.png`), cut to the 9 km circle, transparent outside it, as WebP in two widths (about 1024 and 2048 px; sizes measured, not assumed). The Worker serves them like `satellite.webp`.
4. **Routes are a fixed file too.** `scripts/msh-routes.py` builds them once from the Forest Service and Peter's own lines (`scripts/msh-routes-peter.geojson`), clipped to the circle, simplified, with heights from the heightmap, into `public/terrain/routes.json` (beside the heightmap, loaded only when the 3D view starts, rather than bundled from `src/lib/` as first proposed). Rebuilt by hand if a trail moves.
5. **How routes are drawn.** Lines laid on the ground, the same width on screen at any zoom, the color alone (Peter, 2026-12-04: no dark outline), hidden where a ridge is in front of them. Drawing them into the photo instead would make them hair-thin at the opening view and fat up close.
6. **The routes switch.** Off when the page opens (Peter, 2026-12-04), one Routes control in the sky bar (Peter's pick, layout 4) that opens a short list of layers with a color swatch each: climbing routes, Loowit Trail, roads, other trails. Both climbing routes (Worm Flows and Monitor Ridge) show all year (Peter, 2026-12-04), so the season view does not swap them.

## Read first

- `src/components/SiteHeader.astro` and `src/client/satelliteView.ts` (the still view this builds on: ADR-0011, and ADR-0013, under which the still is a plain image shown from the start, so it is already the first paint; the 3D photo loads the same way, with no cache-busting query)
- `pipeline/src/pipeline/satellite_settings.py` (the grid and the circle) and `satellite_composite.py`
- `scripts/msh-skyline.py` (how the 3DEP grid is fetched)
- `docs/Data-sources.md` (rows before any new fetch)
- `src/client/tooltip.ts` and `src/client/menus.ts` (the page's tooltip and menu conventions, to reuse)

## Tasks

**A. A prototype to settle the feel (must)**

- [x] Find the mountain's center by the circle fit, with its test, and show Peter a top-down map with the summit, the lava dome and the fitted center marked. Proved by scripts/test_msh_terrain.py; map in mockups/turn-the-mountain/1-center.html. Center 46.19682, -122.18895: 753 m NE of the summit point, 243 m south of the GNIS "Lava Dome" point.
- [x] Build `mockups/turn-the-mountain/` from stage A's `map.png` and a heightmap from `scripts/msh-terrain.py`: circling the fitted center, the edge fade and the blur side by side, the turn, tilt and zoom limits, and the gestures (two finger tilt on phones included), at phone, iPad and desktop widths. Proved by 17 gesture checks in headless Chrome (touch through CDP), mockups/turn-the-mountain/2-fade-and-blur.html.
- [x] 3 to 5 layouts for where the zoom, reset and routes controls sit, linked from one `index.html` table. Four, pages 3 to 6 of mockups/turn-the-mountain/index.html.
- [x] Peter tries it on his phone (served on the local network), for two things: does a vertical swipe on the mountain scroll the page every time, and does two finger tilt work without getting in the way. Then he picks the framing, fade or blur, and a layout. Done 2026-12-04 on the real page: a vertical swipe always scrolls the page, and two finger tilt helps (kept).

**B. The files (must)**

- [x] `scripts/msh-terrain.py` and its committed heightmap, on the recentered grid; the 3DEP row in `docs/Data-sources.md` notes the new use. Done: `public/terrain/heightmap.u16` and `terrain.json`, 640 x 640 at 30 m around `MOUNTAIN_CENTER`; the script reads the center and grid from `satellite_settings.py` and fails if its own fit lands more than 2 m away (it lands 0.2 m away).
- [x] Recenter the pipeline's satellite grid and the still's 9 km circle on `MOUNTAIN_CENTER`, test first, and show Peter the still before and after (it should barely change). Done, tests first; `mockups/turn-the-mountain/recenter-before.png` and `recenter-after.png`: the same mountain and framing, 14 px shorter (302 to 288 rows) since the circle's near edge moved about 630 m north.
- [x] The satellite step writes the top-down photo in two widths, with tests on a small synthetic grid (the circle cut, the transparency outside it); the publish job uploads them; the Worker serves them (test first). Done: `satellite-map-1920.webp` (271 KB) and `satellite-map-960.webp` (104 KB), listed under `maps` in `satellite.json`; published all four satellite files or none.
- [x] Add the new files to `scripts/fill-local-bucket.mjs` and `e2e/fixtures/`.

**C. The 3D view on the page (must)**

- [x] Peter applies the three.js dependency patch (`/Users/peter/personal/msh-weather-three.patch`, three and @types/three 0.187.0, written outside the repo since `package.json` is a gate file) and runs `npm install`.
- [x] The view in the header: loads after the data, cross-fades from the still, falls back to the still on any failure. The camera limits, the zoom limit from the photo's detail, and the compass words are pure functions in `src/lib/` with unit tests. Done: `src/client/mountain3d*.ts`, `MountainControls.astro`; the logic in `src/lib/mountain3d.ts` and `terrainFiles.ts` with 19 unit tests.
- [x] Browser tests: a sideways drag turns the mountain; a vertical touch swipe on it scrolls the page and does not turn it; the wheel scrolls the page; Ctrl and wheel zooms, and never past the opening view; reset returns to the opening view; with WebGL off, the still shows with its date line and credit. Done in `e2e/page.spec.ts` ("the 3D satellite view", "without WebGL"); the touch swipe runs on the phone width in Chrome, the wheel and mouse tests on iPad and desktop.
- [x] Screenshots at phone, iPad and desktop widths, checked, and the bundle size measured and reported. Checked 2026-12-04. The 3D chunk is 544 KB, 135 KB compressed, loaded only after the page's data has drawn; the page's own script is unchanged in size.

**D. Routes and trails (must, after C)**

- [x] Check the sources and record them in `docs/Data-sources.md` before fetching anything. The Forest Service's trails and roads are public domain (CC0) and recorded. OpenStreetMap is out (Q-0008, Peter: no).
- [x] Check which routes, trails and road stretches fall inside the 9 km circle (table below). Marble Mountain Sno-Park and the Climbers Bivouac are both inside.
- [x] Peter's own GPX line for the Worm Flows above treeline: the Forest Service's Swift Creek Trail 244 stops at about 3,700 ft. It gets a `docs/Data-sources.md` row as Peter's own work. A track copied from an app or another person carries their terms, and many apps' trail lines come from OpenStreetMap.

How much of each Forest Service line lies inside the circle (8,970 m around the fitted center), measured 2026-12-04 against the full line within 40 km:

| Line                                                                                                                                                                      | Inside              | Of         | Drawn now |
| ------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | ------------------- | ---------- | --------- |
| Loowit Trail 216                                                                                                                                                          | 42.1 km             | 100%       | yes       |
| Ptarmigan 216A and Monitor Ridge 216H (reaches the rim, about 8,240 ft)                                                                                                   | 6.6 km              | 100%       | yes       |
| Swift Creek 244 (Worm Flows, to about 3,700 ft)                                                                                                                           | 3.7 km              | 100%       | yes       |
| Ape Canyon 234, Blue Lake 237, Butte Camp 238A, June Lake 216B, Sheep Canyon 240 (Plains of Abraham 216D dropped)                                                         | 2 to 7 km each      | 100%       | yes       |
| Toutle Trail 238 (only Red Rock Pass to Butte Camp, 1.7 km)                                                                                                               | 15.0 km             | 87%        | yes       |
| Road 83                                                                                                                                                                   | 13.6 km             | 74%        | yes       |
| Road 830 to the Climbers Bivouac                                                                                                                                          | 4.6 km              | 100%       | yes       |
| Ski trails at Marble Mountain: Swift Creek ski (SNO-244, not drawn: it lies on Trail 244) with Pika, Silver, Fir and Rock Pit; June Lake ski (SNO-216B)                   | 0.4 to 3.6 km each  | 100%       | no        |
| Sasquatch ski loops (SNO-236, 236A, 236B)                                                                                                                                 | 9.7 km              | 100%       | no        |
| Groomed snowmobile routes: road 8300 (SNO-R8300), road 8100 (SNO-R8100), West Fork (SNO-243), Kalama (SNO-231)                                                            | 5.5 to 11.5 km each | 67 to 100% | no        |
| Kalama 231, Smith Creek 225, Truman 207, Castle Lake 221, Old 8123 Road 226                                                                                               | 6 to 13 km each     | 65 to 100% | no        |
| Pine Creek 216C, Castle Ridge 216G, Windy 216E, Lava Canyon 184, Goat Marsh 231D                                                                                          | 1 to 3 km each      | 100%       | no        |
| Road 8123                                                                                                                                                                 | 10.4 km             | 100%       | yes       |
| Mostly off the map: road 81 (32%), road 99 (9%), road 8312 (27%), Fossil 242 (48%), Cinnamon 204 (34%), Ape Cave 239 (32%), Harry's Ridge 1E (50%), Boundary Trail 1 (4%) |                     |            | no        |

- [x] The routes build script and its checked file, with a test of its shape. Done: `scripts/msh-routes.py` writes `public/terrain/routes.json` (73 KB, 15 routes); `src/lib/mountain3d.test.ts` checks its shape, that every point is inside the circle and on the ground, and that each climbing route ends at its top.
- [x] The routes switch and legend, and the credit line. Browser tests: each layer shows and hides; routes are off when the page opens.

**Should**

- [ ] A small "seen from the south" label that follows the turn, so a reader knows which side they are looking at.
- [ ] Hover or tap on a line names it, through the page's existing tooltip.

## Done when

- [x] On a phone, a vertical swipe on the mountain scrolls the page every time, and a sideways drag turns it (Peter's check on his own phone, plus the browser test).
- [x] The mountain turns all the way round, zooms in to the photo's limit and never out past the opening view, and the edge of the ground never shows as a hard line.
- [x] Routes show and hide by layer, credited.
- [x] The still stays as the fallback, and `npm run verify`, `npx playwright test` and the pipeline checks pass.

## Left out on purpose

- More ground beyond the 9 km circle, and panning away from the mountain's center. People who want the surroundings have Google Earth.
- Tilt on touch screens, if two finger tilt gets in the way of scrolling in stage A.
- Route names written along the lines (the legend and the tooltip name them).
- Turning the still into a short animation or video.
- Snow depth or the satellite's age shown on the 3D surface.

## Log

- 2026-12-04: Written from Peter's ask. Nothing built. An OpenStreetMap query for the trails' names timed out twice, so which source has the climbing routes is unchecked (stage D's first task).
- 2026-12-04: Peter: circle the crater's center, not the summit; three.js (Q-0006 answered, ADR-0012); asked what fade versus blur means and whether there is tilt. Stage A now shows fade and blur side by side, and tries two finger tilt on phones.
- 2026-12-04: Peter: recenter the model too, on the mountain's center found by treating it as a circle, rather than picking the dome. The grid, the still's circle and the 3D view all move to the fitted center.
- 2026-12-04: Stage A built by a background agent. Circle fit over contours 1,500 to 2,250 m (per-height centers within 11 to 79 m of the median); the 9 km circle around it shrinks 30 m to stay on the photo. three.js 0.187.0 prototype with fade, blur and both; four control layouts. Peter's white foreground hills in the still: ground outside the circle in front of the mountain, 31.6% of today's frame; a camera at 11 km (eye 1,200 m, 61 degrees wide) leaves 0.1%, at 9 km (eye 1,500 m, 71 degrees) none (mockups/turn-the-mountain/7-camera-distance.html). Found: desktop zoom is only 1.5x at the photo-detail limit; gray no-clear-pass patches look like clouds from the north. Route sources checked: Forest Service EDW (public domain, CC0) has every trail and road but not Worm Flows above treeline, which only OpenStreetMap has (ODbL, share-alike; Q-0008). Not yet in docs/Data-sources.md.
- 2026-12-04: Peter's look at stage A: blur is the edge; the sky bar (page 4) for the controls, with routes in it; routes should be real in the prototype (Forest Service row added to docs/Data-sources.md; Worm Flows above treeline waits on Q-0008); recenter the photo square on the fitted center (stage B). His white foreground hills were not foreground ground at all: the still is see-through below the near edge of the circle (which runs over hills), and the header put a snow-white block behind it. Fixed by putting the forest's dark there (`--color-ground`), regression test first (e2e, "the satellite view's foot fades evenly"); the camera can stay where it is.
- 2026-12-04: Prototype round two: blur on every layout page; the sky bar carries Routes; all 13 Forest Service routes and roads drawn from `mockups/turn-the-mountain/routes.json` (fetched once by `routes.py`, cut at the circle, heights from the heightmap), climbing route following the season (Swift Creek 244 in winter, Monitor Ridge 216A and 216H in climbing season), credit under the view while routes are on. Gesture checks still pass. Seen: at the opening view the routes are thin bands at the foot and read once tilted; on phones the sky bar covers part of the summit.
- 2026-12-04: Peter answered Q-0008: no OpenStreetMap. He will bring GPX lines of his own where the Forest Service falls short. Measured every Forest Service line near the mountain against the circle (stage D table): only the Worm Flows above about 3,700 ft is missing; the Forest Service also has the ski and snowmobile trails, not drawn yet.
- 2026-12-04: Peter: show every line for now, there are few. Both climbing routes now show all year (the Winter and Climbing switch no longer swaps them), and the prototype draws every Forest Service line in the stage D table that is mostly inside the circle, with a new white "Ski and snowmobile trails" layer (Swift Creek's own ski line left out, since it lies on Trail 244). Peter's GPX lines are on the way.
- 2026-12-04: Peter trimmed the lines: climbing routes, Loowit, Blue Lake, Sheep Canyon, Butte Camp from Red Rock Pass, June Lake, Ape Canyon, and the roads (83, 830, 8123); the ski and snowmobile layer is gone. Lines are the color alone, no dark outline. Monitor Ridge ran past the rim into the crater: a climbing route now ends at its highest point. Red Rock Pass is a trailhead, not a trail: the Toutle Trail's 1.7 km from it to the foot of Butte Camp stands in. Peter's own lines (`peter-routes.geojson`, his GeoJSON): the Worm Flows from about 3,800 ft to about 7,640 ft, where it meets Monitor Ridge, and the West Fork snowmobile trail (in Other trails); recorded in `docs/Data-sources.md`.
- 2026-12-04: Peter: finish plan 03; routes off when the page opens. Stage B done (a background agent): `MOUNTAIN_CENTER` in `satellite_settings.py`, grid, still circle and pass search centered on it, the top-down photo in two widths published and served, the heightmap in `public/terrain/`. Built `scripts/msh-routes.py` and `public/terrain/routes.json`, and the 3D view's logic as pure functions (`src/lib/mountain3d.ts`, `src/lib/terrainFiles.ts`, settings in `MOUNTAIN_3D`). Noticed, not changed: passes whose share rounds to 0.0 still widen the date line's range.
- 2026-12-04: Stage C built after Peter installed three.js: the 3D view in the header, the sky bar (`MountainControls.astro`), routes off at open, color-only lines, the still as fallback. Browser tests for turning, swiping, the wheel, zoom limits, reset, route layers and no WebGL. Left for Peter: the phone test. Not done (should): the "seen from" label and naming a line on tap.
- 2026-12-04: Peter's phone test: a vertical swipe on the mountain always scrolls the page; two finger tilt helps (kept, no switch). The sky bar covered most of the mountain on a phone, so below Tailwind's `sm` width it now sits on the photo's faded foot at the right, in the page's colors, with the caption moved down once the 3D view is ready; a browser test holds it there. Plan done.
- 2026-12-04: Peter said to delete the mockups: `mockups/turn-the-mountain/` is gone (in git history); Peter's lines live in `scripts/msh-routes-peter.geojson`.
