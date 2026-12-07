# Mount Rainier: page copy draft

Drafted 2026-12-07 for the `{"draft": ...}` fields in `mountains/mt-rainier.json`, and for the page's links and route list. Every source below was read on 2026-12-07, fetched with the User-Agent `msh-weather (+https://msh-weather.nodecreek.com)`. Each question keeps what a source says (checked) apart from the proposal (judgment). Every PDF quoted here was rendered and looked at, not only read as extracted text.

## Proposed values

| Field               | Proposed value                            | Reason                                                                                                                                                                                                                                                                     |
| ------------------- | ----------------------------------------- | -------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| `levels[0].place`   | Columbia Crest                            | The Park Service's route brief calls it "the true summit of Mount Rainier", and GNIS carries it as an official name about 5 m from the summit point. It does not repeat the level name "Summit".                                                                           |
| `levels[1].place`   | Camp Muir                                 | The high camp on the standard route from Paradise, the place every climber and many day hikers on the Muir Snowfield aim for. It sits at 52% of the way from Paradise to the summit (St. Helens' and Hood's mid levels are at 49%).                                        |
| `levels[1].elev_ft` | 10080                                     | The Park Service's figure in its climbing site bulletin and its Camp Muir news release. USGS 3DEP at GNIS's Camp Muir Saddle gives 10,083 ft. Other Park Service pages say 10,100 ft (a map label) and 10,188 ft (a history page).                                         |
| `levels[2].place`   | Paradise                                  | What the Park Service's climbing page, route brief and Camp Muir bulletin all call the start. The config's 5,425 ft agrees with the Park Service's 5,420 ft.                                                                                                               |
| `parks[0].name`     | Paradise (not a sno-park; caller decides) | Washington State Parks' list of 126 sno-parks has no Paradise. Paradise is a national park visitor area with plowed parking, reached by a road gated at night in winter. If the base stays in the snow section, show it as "Paradise", without "Sno-Park". See question 4. |

One line for the page, if wanted (question 5): "To go onto a glacier or above the high camps (about 10,000 ft), pay the climbing fee on Pay.gov before you come, then register at Paradise: at the climbing self-registration kiosk in winter, at the Wilderness Information Center in summer."

Note, not a proposed change: the config's summit height, 14,406 ft (USGS 3DEP at the GNIS summit point), differs from the 14,410 ft that the Park Service and the USGS volcano page publish. The setup report's checklist asks whether to use a published summit height; 14,410 ft is the one both publish (question 1).

## 1. The summit level's place

Checked:

- USGS GNIS, Washington names file (`DomesticNames_WA_Text.zip` from https://prd-tnm.s3.amazonaws.com/StagedProducts/GeographicNames/DomesticNames/DomesticNames_WA_Text.zip): feature 1517974, "Columbia Crest", class "Ridge", county Pierce, map Mount Rainier West, 46.8528143, -121.7603729, BGN status "Official", "Board Decision" dated 01/01/1933. Feature 1533614, "Mount Rainier", class "Summit", 46.8528267, -121.7604408 (the config's summit point), is about 5 m from it. The file carries no elevations.
- National Park Service, Disappointment Cleaver-Ingraham Glacier route brief (PDF, "Climbing Rangers, 2017"), https://www.nps.gov/mora/planyourvisit/upload/Disappointment-Cleaver-Routebrief-2017_FINAL.pdf, page 20 (rendered and read): "Columbia Crest, the snow dome on the crater rim and the true summit of Mount Rainier, can be reached by traversing directly across the crater rim to its high point on the northwest side." Page 13: the route "ascends to Columbia Crest (14,410 feet)". The brief also says climbers enter the crater at Guide Rock, "approximately 14,150'", and pass Register Rock, where "the summit register is stored".
- National Park Service, Climbing, https://www.nps.gov/mora/planyourvisit/climbing.htm (last updated July 8, 2026): "this 14,410 foot active volcano".
- USGS Volcano Hazards Program, Mount Rainier, https://www.usgs.gov/volcanoes/mount-rainier: "Elevation: 4,392 (m) 14,410 (f)". No name for the top.
- USGS 3DEP (Elevation Point Query Service) at the GNIS Columbia Crest point: 14,401 ft.

Judgment: "Columbia Crest". It is the official name of the top, the Park Service's own route brief uses it for the summit, and climbers say it. Runner-up: "Crater rim" (the brief's word for the ground climbers walk to reach Columbia Crest), but St. Helens already uses it, and on Rainier the crater rim is not the high point itself.

## 2. The mid level

Checked:

- National Park Service, Climbing Mount Rainier site bulletin (PDF, modified June 2023), https://www.nps.gov/mora/planyourvisit/upload/Climbing-2023_508.pdf, page 1 (rendered and read): "High camps on the standard routes are Camp Muir on the south side and Camp Schurman on the east side." and "Camp Muir (10,080') facilities include a ranger station, solar toilet, and the Muir Public Shelter".
- National Park Service, news release of January 9, 2013, https://www.nps.gov/mora/learn/news/descision-to-rehabilitate-camp-muir.htm: "Camp Muir is located on a narrow east-west ridge, or "cleaver", at 10,080 feet on the Gibraltar route".
- National Park Service, Camp Muir site bulletin (PDF, dated 1/18), https://www.nps.gov/mora/planyourvisit/upload/Camp-Muir-Route-with-Get-Your-Bearings-map-Jan18.pdf, page 1 (rendered and read): the map labels "Camp Muir 10100ft 3078m", "Pebble Creek 7200ft", "Panorama Point 6800ft" and "Paradise 5420ft". The text: "Follow the Skyline Trail 2.3 miles (3.7 km) upward to Pebble Creek. ... Here the trail ends and the Muir Snowfield begins. The next 2.2 miles (3.5 km) is an unmarked route involving an ascent of 2,900 ft (884 m) up the snowfield." Elevation gain "4,680 feet". The label 10,100 ft appears only in the map image, not in the PDF's text.
- National Park Service, Historic Camp Muir Area, https://www.nps.gov/mora/learn/historyculture/historic-camp-muir-area.htm (last updated December 12, 2023): "The Camp Muir Area is located just below the Cowlitz Cleaver at 10,188 feet".
- Disappointment Cleaver route brief (URL above), page 13 (rendered and read): "The first section of the route follows the Skyline Trail (2.5 miles) to Pebble Creek and the base of the Muir Snowfield at 7,200 feet." Later pages give "Cathedral Gap (10,800 feet)", the Ingraham Glacier "at 11,200'" where "the route enters the Ingraham Flats Camp", and the top of the cleaver at "(12,300')".
- USGS GNIS (file above): no feature named "Camp Muir". It has 2680192 "Camp Muir Saddle", class "Gap", 46.8354477, -121.732893, and 1533593 "Muir Snowfield", class "Glacier". USGS 3DEP at the Camp Muir Saddle point: 10,083 ft.

Where each candidate sits, from Paradise (5,425 ft) to the summit (14,406 ft), the config's heights:

| Place                         | Elevation | Share of the way up | Source of elevation                                                                                      |
| ----------------------------- | --------- | ------------------- | -------------------------------------------------------------------------------------------------------- |
| Pebble Creek (snowfield foot) | 7,200 ft  | 20%                 | Park Service route brief and Camp Muir bulletin                                                          |
| Camp Muir                     | 10,080 ft | 52%                 | Park Service climbing bulletin and news release (map: 10,100 ft, also 52%; history page: 10,188 ft, 53%) |
| Cathedral Gap                 | 10,800 ft | 60%                 | Park Service route brief                                                                                 |
| Ingraham Flats                | 11,200 ft | 64%                 | Park Service route brief                                                                                 |
| Top of Disappointment Cleaver | 12,300 ft | 77%                 | Park Service route brief                                                                                 |

For comparison, Hood's top of Palmer is at 49% of the way from Timberline, and St. Helens' Monitor Ridge at 49% of the way from Climbers Bivouac. The 49% point on Rainier is about 9,826 ft, on the upper Muir Snowfield, which has no named stop.

Judgment: "Camp Muir" at 10,080 ft. It is the stop everyone on the south side knows, the Park Service names it as the standard route's high camp, it lands near the same share of the climb as the other mountains' mid levels, and 10,080 ft is the figure the Park Service uses most and the one USGS 3DEP agrees with at GNIS's Camp Muir Saddle. Runner-up for the height: 10,100 ft, the Park Service's map label. Runner-up for the place: "Muir Snowfield", which is lower and closer to 49%, but it is a 2,900 ft slope, not a stop, so no one height stands for it.

## 3. The base

Checked:

- Disappointment Cleaver route brief (URL above), page 13 (rendered and read): "The Disappointment Cleaver Route begins at the Paradise Ranger Station (5,420 feet)".
- Camp Muir site bulletin (URL above), page 1 (rendered and read): "The trailhead is located on the uphill side of the upper parking lot at Paradise." Map label "Paradise 5420ft".
- National Park Service, Climbing (URL above): "There is access to over twenty different climbing routes and ski descents via four main trailheads to approach the mountain: Paradise, Westside Road, White River, and Mowich Lake."
- National Park Service, Paradise, https://www.nps.gov/mora/planyourvisit/paradise.htm (last updated September 21, 2026): "Paradise is located at an elevation of 5,400 feet". "The park's main visitor center, the Henry M. Jackson Memorial Visitor Center, is located in the upper parking area." "The Paradise Wilderness Information Center, where visitors can obtain climbing permits ... is located in the Guide House across from the Paradise Inn." "During the winter, climbers can self-register at the Paradise Ranger Station." The page gives no coordinates.
- National Park Service, Skyline Trail, https://www.nps.gov/mora/planyourvisit/skyline-trail.htm (last updated November 23, 2026): "The Paradise Meadows and Skyline Trailhead is located near the entrance to the Jackson Visitor Center at Paradise".
- USGS GNIS (file above): feature 1533605, "Paradise", class "Populated Place", 46.78622, -121.7353718 (the config's base point).

Judgment: "Paradise". Every Park Service climbing source names the start as Paradise; the visitor center, the inn and the information center are all buildings at Paradise, and naming one of them would point readers at a building rather than the place they park. The config's 5,425 ft (USGS 3DEP at the GNIS point) agrees with the Park Service's 5,420 ft (route brief and map) and 5,400 ft (Paradise page); no change proposed. Runner-up: "Jackson Visitor Center", which is where the Skyline trailhead is but not what climbers say.

## 4. Is Paradise a sno-park?

Checked: no. Paradise is not on Washington's sno-park list.

- Washington State Parks, Find Sno-Parks, https://parks.wa.gov/find-sno-parks (pages 0 to 6 read): the "Select a sno-park" list names 126 sno-parks, from "1 Road Sno-Park" to "Yellow Jacket Sno-Park". None is Paradise, and the word "Paradise" does not appear on any of the pages. The list does include "Marble Mountain Sno-Park", "Lone Butte Sno-Park", "Skate Creek Sno-Park" and "Silver Springs Campground Sno-Park".
- National Park Service, Winter Recreation, https://www.nps.gov/mora/planyourvisit/winter-recreation.htm (last updated November 23, 2026): the only sno-park it names is outside the park, on the north side: "Visitors must park in the Silver Springs Campground SNO-park ... All vehicles must have the State SNO-park pass".
- National Park Service, Paradise (URL above): "Paradise is also the primary winter-use area in the park, receiving on average 640 inches (53.6 feet/16.2 meters) of snow a year." "The road between Longmire and Paradise is plowed, but closes at night during the winter."
- National Park Service, Paradise Winter Recreation 2025-26 site bulletin (PDF, dated 12/9/2025), https://www.nps.gov/mora/planyourvisit/upload/25-26-Paradise-Winter-Recreation-w-newmap_508.pdf, page 1 (rendered and read): the map shows "Upper Parking Lot, Day use parking", "Lower Lot, Overnight Parking, By backcountry permit only", and a "Climbing self-registration kiosk" by the upper lot.
- National Park Service, Road Status, https://www.nps.gov/mora/planyourvisit/road-status.htm ("Updated November 18, 2026"): Longmire to Paradise "OPEN - Check Alerts for the current daily status of the Longmire gate"; "Regular nightly closures of the gate at Longmire to Paradise are in effect for the winter season." "All vehicles are required to carry tire chains when traveling in the park during the winter season: November 1 - May 1."
- National Park Service, Fees & Passes, https://www.nps.gov/mora/planyourvisit/fees.htm: "All visitors must have one of these entrance passes". Parking at Paradise is covered by the park's entrance pass, not a state sno-park permit.
- The snow there (setup report, `mountains/mt-rainier/setup-report.md`, from NRCS station metadata, not checked again here): Paradise SNOTEL (679:WA:SNTL) is 0.6 mi from the base point and 275 ft below it, at 5,150 ft, so the base's snow is **measured**, not estimated.

Judgment: Paradise is a national park visitor area with plowed day parking, gated at night in winter, entered with a park pass. It is not a sno-park, so it must not be called one. Whether it belongs in the page's snow section is the caller's call, since that section is built around sno-parks. If it stays, name it "Paradise" (no suffix), since it has the best snow measurement of any base so far (a SNOTEL station at the base) and it is where climbers and snowshoers park. Runner-up: drop it from `parks` and show the Paradise SNOTEL depth only in the stations list.

## 5. Climbing permit and registration

Checked, National Park Service, Climbing (URL above):

- "You must have a permit to be on a glacier or above normal climbing high camps (~10,000 feet)."
- Winter self-registration (the page gives September 15 to May 21): "Each person in your party must pay $82. The registration fee may be paid per party member online at Pay.gov ... You must pay before you come to the park." Then "fill out a registration card when you arrive to the park. These are obtained at a self-issuing kiosk inside the awning of the Paradise Old Station, which is the small A-framed building at the edge of the parking lot across from the large Jackson Visitor Center. In the winter, your self-registration also suffices as your Wilderness Permit."
- Summer walk-up registration (the page gives May 22 to September 30): "there is NO self-registration. You must come to a wilderness information station to register for your climb." The $82 is still paid on Pay.gov first.
- Wilderness permit, May 1 to September 15: "A wilderness permit is $12 per person per night", and it is needed even for a single push.

Also checked: the Paradise page (URL above) calls the winter self-registration spot the "Paradise Ranger Station"; the winter bulletin's map calls it the "Climbing self-registration kiosk". The 2023 climbing bulletin (URL above) gives an older fee, "$65 per person, per calendar year", and "Primary registration locations are the Paradise Climbing Information Center".

Draft line: "To go onto a glacier or above the high camps (about 10,000 ft), pay the climbing fee on Pay.gov before you come, then register at Paradise: at the climbing self-registration kiosk in winter, at the Wilderness Information Center in summer."

## 6. Links for "Other sources worth checking"

Each URL was fetched on 2026-12-07 and answered HTTP 200 with no redirect. "Park" says whether the link is about the base (`paradise`, the `parks[0].key`) or the whole mountain (`null`). If Paradise is dropped from `parks` (question 4), the three `paradise` links become `null`.

| Title                                                  | URL                                                                                            | Park     | What it is                                                                                                                                                  |
| ------------------------------------------------------ | ---------------------------------------------------------------------------------------------- | -------- | ----------------------------------------------------------------------------------------------------------------------------------------------------------- |
| Park Service: Climbing Mount Rainier                   | https://www.nps.gov/mora/planyourvisit/climbing.htm                                            | null     | Permits, fees, registration, route briefs. Page title "Climbing".                                                                                           |
| Mount Rainier climbing rangers' blog                   | https://mountrainierclimbing.blogspot.com/                                                     | null     | Page title "Mount Rainier Climbing"; "This blog is maintained by the Climbing Rangers". The climbing page links it "For recent route conditions updates".   |
| Park Service: road status                              | https://www.nps.gov/mora/planyourvisit/road-status.htm                                         | paradise | Page title "Road Status". Covers every park road; the line that matters here is Longmire to Paradise and its winter gate.                                   |
| NWAC avalanche forecast, West Slopes South             | https://nwac.us/forecasts/avalanche/west-slopes-south                                          | null     | Page title "West Slopes South - Avalanche Forecast \| NWAC". See the zone note below.                                                                       |
| NWAC mountain weather forecast                         | https://nwac.us/weather/forecast                                                               | null     | Page title "Mountain Weather \| Northwest Avalanche Center". The siblings' `https://nwac.us/mountain-weather-forecast/` redirects here.                     |
| NWS point forecast: Paradise                           | https://forecast.weather.gov/MapClick.php?lat=46.7862&lon=-121.7354                            | paradise | The page says "Point Forecast: Paradise WA, 46.79°N 121.73°W (Elev. 5151 ft)". Its "Current conditions" box is for Ashford (ASHW1, 1,421 ft), not Paradise. |
| NWS Seattle forecast discussion                        | https://forecast.weather.gov/product.php?site=SEW&issuedby=SEW&product=AFD                     | null     | "Area Forecast Discussion, Issued by NWS Seattle/Tacoma, WA". SEW is the summit's office (setup report).                                                    |
| Park Service: Disappointment Cleaver route brief (PDF) | https://www.nps.gov/mora/planyourvisit/upload/Disappointment-Cleaver-Routebrief-2017_FINAL.pdf | null     | 24 pages, "Climbing Rangers, 2017". The climbing page links it as "Disappointment Cleaver-Ingraham Direct".                                                 |
| Park Service: Paradise                                 | https://www.nps.gov/mora/planyourvisit/paradise.htm                                            | paradise | Page title "Paradise". Services, winter use, trails.                                                                                                        |

Optional, not asked for: "Park Service: Camp Muir route map (PDF)", https://www.nps.gov/mora/planyourvisit/upload/Camp-Muir-Route-with-Get-Your-Bearings-map-Jan18.pdf (200, no redirect), `null`. It is the Park Service's own guide to the Muir Snowfield, with compass bearings; the Paradise Visitor Guide says "If you are heading to Camp Muir, make sure to download the Camp Muir with Bearings Map site bulletin."

The NWAC zone: Paradise, Camp Muir Saddle and the summit all fall inside NWAC's "West Slopes South" zone. Checked against the zone shapes NWAC publishes through the avalanche.org public map layer (https://api.avalanche.org/v2/public/products/map-layer/NWAC, no key needed), whose ten zones each carry a `link` of the form `https://nwac.us/forecasts/avalanche/<zone>`. The zone page's data also lists NWAC's Paradise and Camp Muir weather stations. The St. Helens form, `https://nwac.us/avalanche-forecast/#/west-slopes-south`, answers 200 but redirects to the general forecasts page, `https://nwac.us/forecasts/avalanche`; whether that page then opens the zone from the `#/west-slopes-south` part could not be checked without running its script. Hood's form (`/forecasts/avalanche/<zone>`) opens the zone's own page directly, so it is used here.

## 7. Route names for the 3D view

Checked:

- The standard climbing route: the route brief (URL above), cover and page 2 (rendered and read): "Disappointment Cleaver-Ingraham Glacier", and "The Disappointment Cleaver-Ingraham Glacier Direct (DC) route is the most popular summit route on Mount Rainier." The climbing page links the brief as "Disappointment Cleaver-Ingraham Direct". The climbing rangers' blog (post of September 8, 2026) says "the standard Disappointment Cleaver Route".
- The way from Paradise to Camp Muir: the Camp Muir bulletin (URL above) titles the route "Camp Muir": "Follow the Skyline Trail 2.3 miles (3.7 km) upward to Pebble Creek. ... Here the trail ends and the Muir Snowfield begins." It calls the snowfield part "an unmarked route". The route brief says the route "follows the Skyline Trail (2.5 miles) to Pebble Creek and the base of the Muir Snowfield". The Skyline Trail page (URL above) calls the trail "Skyline Trail", a 5.5 mile loop from Paradise.
- The trail round the mountain: National Park Service, The Wonderland Trail, https://www.nps.gov/mora/planyourvisit/the-wonderland-trail.htm: "The Wonderland Trail is about 93 miles (150 km) long and encircles Mount Rainier."
- USGS GNIS (file above) has "Muir Snowfield" (Glacier) and "Disappointment Cleaver" (Ridge, feature 1533559) but no entry for the Skyline Trail or the Wonderland Trail.

Judgment, in the shape of Hood's `route_layers`:

| Layer      | Name             | Note                                                    |
| ---------- | ---------------- | ------------------------------------------------------- |
| climbing   | Climbing route   | Skyline Trail and Muir Snowfield, Paradise to Camp Muir |
| wonderland | Wonderland Trail | Round the mountain                                      |

The climbing note names only the part below Camp Muir, as Hood's names only Timberline to Silcox Hut, since the line data will at most hold the trail and the snowfield (no line data was fetched here). If a line above Camp Muir is ever drawn, the note becomes "Skyline Trail, Muir Snowfield and Disappointment Cleaver, Paradise to the summit". Runner-up for the climbing note: "Disappointment Cleaver route, Paradise to the summit".

## Not found

- A Park Service web page for Camp Muir or the Muir Snowfield on its own: `https://www.nps.gov/mora/planyourvisit/camp-muir.htm` answers 200 but serves "NPS - Page In-Progress"; `muir-snowfield.htm` answers 404. The Camp Muir site bulletin is the nearest.
- One Park Service elevation for Camp Muir: its pages give 10,080, 10,100 and 10,188 ft.
- A GNIS feature named "Camp Muir" (only "Camp Muir Saddle", a gap), and GNIS entries for the Skyline Trail and the Wonderland Trail.
- Any Washington sno-park at Paradise, or any source calling Paradise a sno-park.
- NWAC's own wording of what the West Slopes South zone covers: nwac.us loads its zone descriptions by script, so the zone was found from its published shape instead.
- The Longmire gate's daily status: the road status page sends readers to the park's alerts, which are loaded by script and were not read.

## Calls made

- Summit place "Columbia Crest", over "Crater rim".
- Mid level "Camp Muir" at 10,080 ft, over 10,100 ft (the Park Service map label) and over "Muir Snowfield" as the place.
- Base place "Paradise", over "Jackson Visitor Center".
- Paradise in `parks`: left to the caller as asked; if kept, named "Paradise" with no "Sno-Park" suffix, over dropping it from `parks`.
- The permit line leaves out the dollar amount (the climbing page says $82 now; the 2023 bulletin says $65), so the page does not go stale when the fee changes; the alternative was to give "$82 per person".
- The permit line says "the climbing self-registration kiosk", the winter map's words, over "Paradise Old Station" (climbing page) or "Paradise Ranger Station" (Paradise page), which disagree.
- NWAC avalanche link in Hood's direct form, `/forecasts/avalanche/west-slopes-south`, over St. Helens' `#/west-slopes-south` form. St. Helens may want the same change.
- NWAC weather link `https://nwac.us/weather/forecast`, where the siblings' `https://nwac.us/mountain-weather-forecast/` now lands, over keeping the redirecting form for sameness.
- Road status link marked `paradise`, since the line readers need is the road to Paradise, over `null` (the page covers every park road).
- Camp Muir route map added as an optional link, over leaving it out.
- Route layer key named `wonderland`, after the trail, as St. Helens' `loowit` is named after its trail; the alternative was a generic `loop`.

## In the config (2026-12-07)

What went into `mountains/mt-rainier.json` from this draft, and the calls made there.

- Places as proposed above: Columbia Crest, Camp Muir at 10,080 ft, Paradise.
- `parks`: Paradise kept, named "Paradise". It is not a sno-park (Washington State Parks' list does not have it), but its kind is `measured`: the Paradise SNOTEL station (679, key `paradise-snotel`, renamed from `paradise` because the point has that key) is 0.6 mi away, so the page's snow section has a real depth to show there, and the base's reports and links hang on it. The other choice was to drop it, which would leave the page with no base section.
- Stations, by the rule of keeping those within 15 km of the summit: only Paradise (7.9 km). Dropped: Mowich (16.8 km), Cayuse Pass (17.3 km) and nine more, 21.9 to 38.8 km.
- `page.coarse_model_ft`: null, as Hood's: how low the coarse models smooth this mountain has not been looked up.
- `page.route_layers`: empty. Rainier's routes need the National Park Service's trail data, which is out for now (Q-0022). The names for when it comes: "Climbing route" (Skyline Trail and the Muir Snowfield, Paradise to Camp Muir) and "Wonderland Trail" (round the mountain).
- `page.aim_height_m`: 3000, the starting value the session that owns the 3D view gave (St. Helens 1,450, Hood 2,300); it tunes these by eye later.
- `page.nwac_weather_line`: "Their mountain weather forecast has a line for Paradise, with rain and snow amounts, and gives snow levels and ridge winds for the West Slopes South." NWAC's mountain weather forecast, https://nwac.us/mountain-weather-forecast/ (read 2026-12-07): its snow level, temperature and ridgeline wind tables have one row per zone ("Olympics", "West Slopes North", "West Slopes Central", "West Slopes South", "Stevens Pass", "Snoqualmie Pass", "East Slopes North", "East Slopes Central", "East Slopes South", "Mt Hood"), and its precipitation table has rows for stations, among them "Paradise", "White Pass" and "Mt St Helens". Paradise falls in the West Slopes South zone (above).
