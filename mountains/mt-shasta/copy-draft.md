# Mount Shasta: page copy draft

Drafted 2026-12-07 for the `{"draft": ...}` fields in `mountains/mt-shasta.json`, and for the page's links and route names. Every source below was read on 2026-12-07. Each question keeps what a source says (checked) apart from the proposal (judgment). Heights marked "3DEP" are USGS 3DEP ground heights at a GNIS point (epqs.nationalmap.gov), the way the setup script measures them; they are measurements of the ground at a point, not published heights of a place.

## Proposed values

| Field               | Proposed value  | Reason                                                                                                                                                                                                                                                         |
| ------------------- | --------------- | -------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| `levels[0].place`   | Summit pinnacle | Climbers top out on the summit pinnacle, the crag across the summit plateau from Misery Hill. The level is already named "Summit", so "Summit" again would repeat it. No Forest Service or USGS page names the top itself beyond "the summit"; see question 1. |
| `levels[1].place`   | Helen Lake      | The best known stop on the Avalanche Gulch route and its high camp, at 48% of the way from Bunny Flat to the summit (Hood's Top of Palmer and St. Helens' Monitor Ridge are at 49%). The name GNIS and the Forest Service both use.                            |
| `levels[1].elev_ft` | 10400           | The Forest Service's published figure, "Helen Lake ... at 10,400' elevation". 3DEP at the GNIS point gives 10,443 ft.                                                                                                                                          |
| `levels[2].place`   | Bunny Flat      | What the Forest Service and climbers call the start: "the primary trailhead on Mt. Shasta".                                                                                                                                                                    |
| `parks[0].name`     | Bunny Flat      | Not a sno-park: California's SNO-Park program lists 18 sites, none at Mount Shasta. Keep the base in `parks` under its plain name, as Rainier keeps "Paradise" and Adams "Cold Springs"; the page code needs at least one entry there.                         |

One line for the page, if wanted (question 5): "Above 10,000 ft you need a Mt. Shasta Summit Pass, and everyone entering the Mt. Shasta Wilderness needs a free wilderness permit. Get both at the Bunny Flat trailhead or the Mt. Shasta and McCloud Ranger Stations."

## 1. The summit level's place

Checked:

- USGS GNIS, California names file (`DomesticNames_CA_Text.zip` from https://prd-tnm.s3.amazonaws.com/StagedProducts/GeographicNames/DomesticNames/DomesticNames_CA_Text.zip): feature 266054, name "Mount Shasta", class "Summit", 41.40917, -122.1948451, the config's point. Just below it: feature 1657869, "Misery Hill", class "Summit", 41.4053134, -122.1979221 (3DEP 13,803 ft, about 0.3 miles south of the summit point), and feature 265254, "Red Banks", class "Ridge". The file has no name for the summit plateau, the pinnacle or the top, and no elevations.
- Forest Service, Mt. Shasta Wilderness & Climbing, https://www.fs.usda.gov/r05/shasta-trinity/recreation/mt-shasta-wilderness-climbing (last updated October 1, 2026): "Unlike Mt. Whitney, there is no trail to the summit of Mt. Shasta. All climbing is done on cross-country routes." It says "the summit" and "the top" and names no feature at the top.
- Forest Service, feature story "From forest floor to mountaintop: an inspiring ascent", https://www.fs.usda.gov/about-agency/features/forest-floor-mountaintop-inspiring-ascent: "steep ridges up to a 14,179-foot summit" and "just before the top, they crossed the Summit Plateau where all routes and fellow adventurous climbers come together." So the Forest Service's own name for the flat below the top is the Summit Plateau, not the top.
- Forest Service, feature story "Guardians of the volcano", https://www.fs.usda.gov/about-agency/features/guardians-volcano: a 1946 photo caption, "Climbers on the summit plateau, pointing at the summit in the background."
- USGS Volcano Hazards Program, Mount Shasta, https://www.usgs.gov/volcanoes/mount-shasta: "4,317 (m) 14,163 (f)". The science page, https://www.usgs.gov/volcanoes/mount-shasta/science: "highest (14,162 ft)". No name for the summit area. The California Volcano Observatory's article "How tall are you really?", https://www.usgs.gov/observatories/calvo/news/how-tall-are-you-really-establishing-mount-shastas-summit-elevation-20th (April 16, 2024): "even more sophisticated satellite elevation mapping has established Shasta's height at 14,163 feet". No name for the top.
- San Francisco Chronicle (a newspaper, not an authority on names), Tom Stienstra, "Shasta's epic climb, legends and mysteries", July 15, 2017, https://preview-prod.w.sfchronicle.com/sports/article/Shasta-s-epic-climb-legends-and-mysteries-11290429.php: "As you emerge on top of Misery Hill, revealed ahead across a near-flat, sun-cupped glacier field, is the pinnacle crag, the Shasta Summit." and "The summit is a lava plug dome crag."

Judgment: "Summit pinnacle". It is the climbers' word for the crag at the top, and it does not repeat the level name. The Forest Service's "Summit Plateau" names the flat climbers cross before the top, so it would put the level's place a few hundred feet below the level's height. Runner-up: "Summit plateau" (the Forest Service's term, and the one Adams uses), if Peter prefers a name an authoritative source prints over the exact spot. Not found: a Forest Service, USGS or Mount Shasta Avalanche Center page I could read that names the top beyond "the summit" (the avalanche center's pages were only opened to see that they load).

Note, not a proposed change: the config's 14,159 ft (USGS 3DEP at the GNIS point) differs from the USGS volcano page's 14,163 ft, the USGS science page's 14,162 ft, and the Forest Service's two figures, 14,179 ft ("rises 14,179 feet" on the Mt. Shasta Wilderness page and in its feature story) and "Elevation 14162" in the same Wilderness page's Getting There box.

## 2. The mid level

Checked:

- Forest Service, Mt. Shasta Wilderness & Climbing (URL above): "There are two principal camping locations on the Avalanche Gulch Route. One is the Sierra Club Foundation property at Horse Camp (7900' elevation) ... Another popular camping area is Helen Lake, a (usually) dry or snow filled tarn at 10,400' elevation." and "The advantage of camping at Helen Lake is that you are ready to accomplish the steepest part of the climb fresh from a night's rest."
- Forest Service handout, "So you want to climb Mt. Shasta" (revised 7-2015), https://www.fs.usda.gov/media/134400, page 2 (rendered and read): the same two sentences, "Horse Camp (7900' elevation)" and "Helen Lake, a (usually) dry or snow filled tarn at 10,400' elevation."
- USGS GNIS (file above): feature 261235, "Helen Lake", class "Lake", Siskiyou County, 41.3887835, -122.2101472; 3DEP there 10,443 ft. (The "Lake Helen" entries in the file are other lakes, in Shasta and Mono counties.) GNIS has no Horse Camp. Red Banks (feature 265254, 41.4014746, -122.1988726) has 3DEP 13,251 ft at its point; no Forest Service page read gives the Red Banks a height.
- San Francisco Chronicle (URL above), for comparison only: "Horse Camp (at 7,800 feet, the tree line)", "Lake Helen (a flat depression on the left, elevation 10,440 feet)", "Red Bank (12,500)", "Misery Hill, 13,750 feet".

Where each candidate sits, from Bunny Flat (6,981 ft) to the summit (14,159 ft), the config's heights:

| Place       | Elevation       | Share of the way up | Source of elevation                                      |
| ----------- | --------------- | ------------------- | -------------------------------------------------------- |
| Horse Camp  | 7,900 ft        | 13%                 | Forest Service                                           |
| Helen Lake  | 10,400 ft       | 48%                 | Forest Service (3DEP at the GNIS point: 10,443 ft, 48%)  |
| Red Banks   | about 13,250 ft | 87%                 | 3DEP at the GNIS point of the ridge; no published figure |
| Misery Hill | about 13,800 ft | 95%                 | 3DEP at the GNIS point; no published figure              |

For comparison, Hood's Top of Palmer is 49% of the way from Timberline, and St. Helens' Monitor Ridge 49% of the way from Climbers Bivouac. The 49% point on Shasta is about 10,500 ft.

Judgment: "Helen Lake" at 10,400 ft. It is the high camp every Avalanche Gulch climber knows, the Forest Service names it and publishes its height, GNIS carries the name, and it lands at the same share of the climb as the other mountains' mid levels. Runner-up: "Horse Camp" at 7,900 ft, the better known name, but only 13% of the way up, so the level would sit just above the base. For the height, the runner-up is 10,443 ft (3DEP at the GNIS point); the Forest Service's own round figure is chosen as Hood's was the lift operator's published one.

## 3. The base

Checked:

- Forest Service, Bunny Flat, https://www.fs.usda.gov/r05/shasta-trinity/recreation/trails/bunny-flat (last updated October 1, 2026): "In 12 miles you will come to a parking area with a restroom on the left. This is Bunny Flat. The trail to Horse Camp begins on the right side of the restroom." No elevation and no coordinates.
- Forest Service handout, "Access to the Mt. Shasta Wilderness" (revised 4-10), https://www.fs.usda.gov/media/134728, page 1 (rendered and read): "Bunny Flat (6900 feet)" under "Trailheads from the Everitt Memorial Highway", and "The trail to Horse Camp and Avalanche Gulch begins on the right side of the restroom." The Mt. Shasta Wilderness & Climbing page (URL above) repeats "Bunny Flat (6900 feet)."
- Forest Service, Mt. Shasta Wilderness, https://www.fs.usda.gov/r05/shasta-trinity/recreation/mt-shasta-wilderness (last updated October 1, 2026): Bunny Flat "is also heavily used by hikers and climbers since it is the primary trailhead on Mt. Shasta", and "In 12 miles, you will arrive at Bunny Flat Trailhead."
- USGS GNIS (file above): feature 257698, "Bunny Flat", class "Flat", 41.3551534, -122.2330647, the config's point; 3DEP there 6,981 ft.
- San Francisco Chronicle (URL above), for comparison only: "6,950-foot Bunny Flat".
- NWS point forecast at the base (question 6) describes its grid cell as "5 Miles ENE Mt Shasta CA, 41.36°N 122.22°W (Elev. 7644 ft)", the cell the setup report moved away from for being 663 ft above the base. That is the cell's height, not the base's.

Judgment: "Bunny Flat". The config's 6,981 ft is 81 ft above the Forest Service's 6,900 ft, which is a round figure in a 2010 handout; it is close to the Chronicle's 6,950 ft. No change proposed: as on Hood, the config keeps the 3DEP height at the GNIS point. "Bunny Flat Trailhead" is the Forest Service's fuller name, but readers know it as Bunny Flat, and the page's other bases are named without "Trailhead".

## 4. Is Bunny Flat a sno-park?

Checked: no. It is not a California SNO-Park.

- California State Parks, OHMVR Division, SNO-Parks, https://ohv.parks.ca.gov/?page_id=30701: "California's 18 SNO-PARKs, cleared parking areas for vehicles ... The SNO-Park sites are located on U.S. Forest Service lands." Its list: Blackwood Canyon, Donner Summit, Yuba Pass, Echo Lake, Taylor Creek, Carson Pass, Hope Valley, Iron Mountain, Meiss Meadows, Lake Alpine, Round Valley, Spicer, Highway 108, Coyote, Eastwood, Huntington Lake, Tamarack, Rock Creek. No Bunny Flat, no Mount Shasta site.
- California State Parks, "California SNO-PARK Sites" brochure, https://ohv.parks.ca.gov/pages/1233/files/2025-SNO-PARK_Brochure-WebVersion.pdf (one page, rendered and read): the same 18 numbered sites, each with GPS, from Yuba Pass in the north to Rock Creek; the map covers the Sierra Nevada only.
- California State Parks, Winter Recreation, https://ohv.parks.ca.gov/?page_id=1233: "Permits are required at all SNO-Park locations!" It names no Shasta site.
- Forest Service: neither the Bunny Flat page, the Wilderness pages nor the current conditions page uses the word sno-park. The Bunny Flat page: "Road may be closed during stormy periods, but is usually plowed during the snowy months. Chains may be required."
- In this repo, `src/lib/pageMountain.ts` throws "has no sno-park" when a mountain's `parks` list is empty, and `mountains/mt-rainier.json` and `mountains/mt-adams.json` keep bases that are not sno-parks in `parks` under plain names ("Paradise", "Cold Springs").

Judgment: keep Bunny Flat in `parks`, named "Bunny Flat", with no "Sno-Park" suffix. Dropping it from `parks`, as the draft field offers, would leave the page with no base for its snow section and needs a code change. Runner-up: "Bunny Flat Trailhead", the Forest Service's fuller name. No California Sno-Park link exists for it (question 6).

## 5. Summit pass and wilderness permit

Checked, Forest Service:

- Mt. Shasta Wilderness (URL above): "Wilderness permits, available free of charge, are required for entry into the wilderness area year round, and there are currently no quotas ... Permits are free and can be issued at the Mt. Shasta and McCloud Ranger Stations and all trailheads that are open." and "If you climb above 10,000 feet on Mt. Shasta you will need a Summit Pass": "Standard Mt. Shasta Summit Pass: $25 per person. Valid up to 3 days from the date of purchase." and "Mt. Shasta Annual Summit Pass: $30 per year, is valid for the calendar year". "People under 16 years of age are not required to purchase a Summit Pass."
- Mt. Shasta Wilderness & Climbing (URL above): "Summit Passes, which are required if you climb above 10,000 feet, are also available at these locations and through participating vendors." Its table shows the Standard Summit Pass sold at the ranger stations, participating vendors and on site fee tubes.
- Bunny Flat (URL above): "If hiking into the Mount Shasta Wilderness, a free Wilderness Permit is required and can be self-issued at the Bunny Flat trailhead self-issue permit station."
- Current Conditions, https://www.fs.usda.gov/r05/shasta-trinity/conditions (last updated December 3, 2026), Climbing: "You can self-issue permits and passes at the trailheads that are open and stocked. The Wilderness Permits are free of charge and provide critical information. Summit Passes are $25.00 per person and are self-issued using a fee envelope system. You will need correct cash or a personal check, so plan ahead."

Draft line: "Above 10,000 ft you need a Mt. Shasta Summit Pass, and everyone entering the Mt. Shasta Wilderness needs a free wilderness permit. Get both at the Bunny Flat trailhead or the Mt. Shasta and McCloud Ranger Stations."

## 6. Links for "Other sources worth checking"

Each URL was fetched on 2026-12-07 and answered HTTP 200 with the page described. "Base" means the link's `park` is `bunnyflat`; "Whole mountain" means `park: null`. The Mount Shasta Avalanche Center's pages were only loaded to see that they answer and to read their page titles; nothing else on them was read.

| Title for the page                                | URL                                                                                 | For            | Checked                                                                                                                                                                                                                                               |
| ------------------------------------------------- | ----------------------------------------------------------------------------------- | -------------- | ----------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| Mount Shasta Avalanche Center: avalanche forecast | https://www.shastaavalanche.org/forecasts/avalanche/mount-shasta                    | Whole mountain | 200; page title "Mount Shasta - Avalanche Forecast \| MSAC"                                                                                                                                                                                           |
| Mount Shasta Avalanche Center: climbing forecast  | https://www.shastaavalanche.org/forecasts/climbing-forecast                         | Whole mountain | 200; page title "Climbing Forecast \| Mount Shasta Avalanche Center". The Forest Service's own link, https://www.shastaavalanche.org/climbing-advisory, redirects here                                                                                |
| NWS Mount Shasta recreational forecast            | https://forecast.weather.gov/product.php?site=MFR&issuedby=MFR&product=REC          | Whole mountain | 200; "Forecast for Mount Shasta Recreational Area, National Weather Service Medford, OR", issued 211 AM PST Mon Dec 7 2026, with temperatures and wind at 6000, 10000 and 14000 feet and a snow level forecast. The URL always shows the latest issue |
| NWS point forecast: Bunny Flat                    | https://forecast.weather.gov/MapClick.php?lat=41.3552&lon=-122.2331                 | Base           | 200; "Point Forecast: 5 Miles ENE Mt Shasta CA, 41.36°N 122.22°W (Elev. 7644 ft)"                                                                                                                                                                     |
| NWS Medford forecast discussion                   | https://forecast.weather.gov/product.php?site=MFR&issuedby=MFR&product=AFD          | Whole mountain | 200; "Area Forecast Discussion, National Weather Service Medford OR", 953 AM PST Mon Dec 7 2026                                                                                                                                                       |
| Forest Service: Mt. Shasta recreation report      | https://www.fs.usda.gov/r05/shasta-trinity/conditions                               | Base           | 200; page title "Current Conditions"; "Mt. Shasta Recreation Report, Updated 11/16/2026", with "Everitt Memorial Highway: (A10): Closed at Bunny Flat."                                                                                               |
| Forest Service: Bunny Flat                        | https://www.fs.usda.gov/r05/shasta-trinity/recreation/trails/bunny-flat             | Base           | 200; page title "Bunny Flat"                                                                                                                                                                                                                          |
| Forest Service: Climbing Mt. Shasta               | https://www.fs.usda.gov/r05/shasta-trinity/recreation/mt-shasta-wilderness-climbing | Whole mountain | 200; page title "Mt. Shasta Wilderness & Climbing", with the summit pass, permits, routes and camps                                                                                                                                                   |

Not listed:

- A California Sno-Park page for Bunny Flat: there is none (question 4).
- `https://www.fs.usda.gov/r05/shasta-trinity/recreation/mt-shasta-wilderness-area` serves the same "Mt. Shasta Wilderness & Climbing" page as the URL above, under its own canonical address. The Mt. Shasta Wilderness page links the `mt-shasta-wilderness-climbing` address, so that one is used.
- The Forest Service conditions page links the recreational forecast at `http://www.wrh.noaa.gov/mfr/TextProduct.php?wfo=mfr&pil=REC&sid=MFR&version=0`, which answered 403; the forecast.weather.gov address above is the working one.
- Hood's and St. Helens' general links (NOAA interactive snow map, Mountain-Forecast) were not checked for this draft; Cliff Mass is left out for Shasta (`sources-draft.md`).

## 7. Route names for the 3D view

Checked:

- Forest Service, Bunny Flat (URL above): "1-mile trail climbs northwest from Bunny Flat Trailhead and joins Sand Flat Trail." Trail Number "03W05", Trail Type "Standard/Terra Trail".
- Forest Service, Sand Flat, https://www.fs.usda.gov/r05/shasta-trinity/recreation/trails/sand-flat: "2-mile trail climbs from Sand Flat Trailhead to Horse Camp." Trail Number "03W01". "The trail joins the Bunny Flat Trail approximately 1/4 mile before the Mount Shasta Wilderness boundary." and "Venturing beyond the end of the developed trail will require careful planning, specialized equipment, a summit pass and mountaineering expertise."
- Forest Service, Mt. Shasta Wilderness & Climbing (URL above): "From the Sand Flat or Bunny Flat Trailheads, follow the trail to Horse Camp (1.5 miles or 1.7 miles, respectively, one way)." and "From Horse Camp, the Olberman Causeway extends another half mile up the gulch." The handout (media/134728) calls the Sand Flat trail "the original Horse Camp trail".
- Forest Service, Mt. Shasta Wilderness (URL above): "No trails lead up Mount Shasta, but trails provide access to the Wilderness and the foot of the mountain. The Avalanche Gulch Route (six miles) is considered the easiest". The climbing page: "There are only a few short trails within the Mt. Shasta Wilderness... and none climb to the top of the mountain."
- Forest Service EDW trails service (the setup script's source), queried for 03W05 and 03W01: "BUNNY FLAT", TERRA, 1.026 GIS miles; "SAND FLAT", TERRA, 1.077 GIS miles in all. Both mapped lines end at about 41.3672, -122.2334, 3DEP about 7,520 ft, roughly 0.8 miles in a straight line north of Bunny Flat. So the mapped trails stop short of Horse Camp (7,900 ft by the Forest Service); the last stretch to Horse Camp is not in the service.
- Round the mountain: no Forest Service trail goes round Mount Shasta. None of the Forest Service pages read mentions one, and the setup report's candidates have none: the longest pieces inside the circle are snow trails (EDW type SNOW: 5732 MCKENZIE, 5706 MILITARY, 5705 WHALEBACK) low on the flanks, 1,415 to 2,283 m, and none closes round the mountain.

Judgment, for `routes` in `setup.json` and the page's `route_layers`:

- Climbing layer: draw 03W05 BUNNY FLAT, named "Bunny Flat Trail", as the start of the climb. Note for the layer: "Avalanche Gulch, from Bunny Flat by Horse Camp and Helen Lake". Above the trail the route is cross-country, so it would need its own line (`own_lines`) to reach Helen Lake and the summit; the Forest Service publishes no line for it.
- Sand Flat Trail (03W01) belongs in "Other trails", since climbers start at Bunny Flat and the Forest Service calls Sand Flat "an alternative to Bunny Flat".
- No round the mountain layer for Shasta.

Runner-up: name the climbing layer's trail "Horse Camp Trail", the Forest Service's own words in the handouts ("the trail to Horse Camp"), but the trail's numbered name is Bunny Flat, and the mapped line does not reach Horse Camp.

## Not found

- A Forest Service or USGS name for the top of the mountain beyond "the summit" or "the top". "Summit pinnacle" is from climbers' usage and a newspaper ("the pinnacle crag"), not an authoritative source.
- A published height for the Red Banks or Misery Hill from the Forest Service or USGS; GNIS carries no elevations.
- Horse Camp in GNIS, and a Forest Service trail page or EDW line for the stretch from the Sand Flat junction to Horse Camp.
- A California SNO-Park anywhere near Mount Shasta.
- Whether the Summit Pass is sold online (the Forest Service pages read name the ranger stations, open trailheads and participating vendors; Recreation.gov was not checked).
- A stable address for the avalanche center's "General Conditions & Climbing Information" post (its address carries a date, per `sources-draft.md`); the climbing forecast list is linked instead.

## Calls made

- Summit place: "Summit pinnacle". The other option: "Summit plateau", the Forest Service's term for the flat just below the top.
- Mid level: "Helen Lake". The other option: "Horse Camp" (13% of the way up).
- Mid height: 10,400 ft, the Forest Service's figure. The other option: 10,443 ft, 3DEP at the GNIS point.
- Base place: "Bunny Flat". The other option: "Bunny Flat Trailhead".
- Base height: no change to 6,981 ft. The other option: the Forest Service's 6,900 ft.
- Park name: keep Bunny Flat in `parks` as "Bunny Flat", without "Sno-Park". The other option: drop it from `parks`, which needs a code change.
- Permit line: the pass and permit together, with where to get them and no prices. The other option: add "$25, cash or check at the trailhead".
- Links: the climbing forecast list rather than a single climbing post; the recreation report and the point forecast marked as the base's, the rest whole mountain. The other option: mark the recreation report whole mountain, since it covers every Mount Shasta trailhead.
- Links: the `mt-shasta-wilderness-climbing` address for the climbing page. The other option: the duplicate `mt-shasta-wilderness-area` address.
- Routes: "Bunny Flat Trail" (03W05) as the climbing layer's trail, Sand Flat (03W01) under other trails, no round the mountain layer. The other option: name it "Horse Camp Trail".

## In the config (2026-12-07)

What went into `mountains/mt-shasta.json` from this draft, and the calls made there.

- Places as proposed above: Summit pinnacle, Helen Lake at 10,400 ft, Bunny Flat.
- `parks`: Bunny Flat kept, named "Bunny Flat" (not a California SNO-Park), kind `none`: the page's base section carries its forecast, the recreation report's note and its links.
- Stations: none. No SNOTEL station is within 40 km; the Mount Shasta Avalanche Center's stations are link only (Q-0021).
- No Cliff Mass note (sources-draft.md), and `page.nwac_weather_line` is null: NWAC does not cover Shasta.
- `page.coarse_model_ft`: null, as Hood's: how low the coarse models smooth this mountain has not been looked up.
- `page.route_layers`: empty. No routes are drawn yet: picking them in `setup.json` means running the ground step again. Proposed for then: Bunny Flat Trail 03W05 in the climbing layer (its line stops short of Horse Camp); no Forest Service trail goes round the mountain.
- `page.aim_height_m`: 2500, the starting value the session that owns the 3D view gave (St. Helens 1,450, Hood 2,300); it tunes these by eye later.
