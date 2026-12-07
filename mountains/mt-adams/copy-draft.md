# Mount Adams: page copy draft

Drafted 2026-12-07 for the `{"draft": ...}` fields in `mountains/mt-adams.json`, plus the page's links and route names. Every source below was read on 2026-12-07, fetched with the User-Agent `msh-weather (+https://msh-weather.nodecreek.com)`. Each question keeps what a source says (checked) apart from the proposal (judgment). The written sources to summarize are in `sources-draft.md` and are not repeated here.

## Proposed values

| Field               | Proposed value                  | Reason                                                                                                                                                                                                                                                           |
| ------------------- | ------------------------------- | ---------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| `levels[0].place`   | True summit                     | The Forest Service's own words for the top of the South Climb: climbers go "to the false summit 'Pikers Peak' and the true summit above". It tells the reader the top is not Pikers Peak, which is the top most people see from below. As short as "Crater rim". |
| `levels[1].place`   | Lunch Counter                   | The best known stop on the South Climb and its usual camp, named on every Forest Service climbing page. At 51% of the way from Cold Springs to the summit (St. Helens' Monitor Ridge and Hood's Top of Palmer are both at 49%).                                  |
| `levels[1].elev_ft` | 9000                            | The Forest Service's figure: "a large flat area know as the 'Lunch Counter' (approximately 9000 feet elevation)". It is the only published figure found, and it comes from the forest's 2008 to 2009 Mount Adams climbing page (archived); see question 2.       |
| `levels[2].place`   | Cold Springs                    | What climbers call the start; the Forest Service names the trailhead "South Climb Trailhead also known as Cold Springs Camp". Matches the config key `coldsprings`.                                                                                              |
| `parks[0]`          | Drop `coldsprings` from `parks` | Not a sno-park: Washington State Parks' list of 126 sno-parks has no Cold Springs. It is a summer trailhead at the end of Forest Road 8040, whose last miles close for the winter, and no SNOTEL station gives it a snow number (`snow: none`). See question 4.  |

One line for the page, if wanted (question 5): "From May 1 to September 30, anyone 16 or older going above 7,000 ft needs a Mt. Adams Climbing Pass, sold online only at Recreation.gov. The rest of the year, a free Wilderness Permit from the trailhead is all you need."

Route names for the 3D view (question 7): climbing route "South Climb Trail", note "Cold Springs to below Lunch Counter"; round the mountain "Round the Mountain Trail", note "South side only, from the Pacific Crest Trail to Bird Creek Meadows".

## 1. The summit level's place

Checked:

- USGS GNIS, Washington names file (`DomesticNames_WA_Text.zip` from https://prd-tnm.s3.amazonaws.com/StagedProducts/GeographicNames/DomesticNames/DomesticNames_WA_Text.zip): feature 1515726, "Mount Adams", class "Summit", 46.2024372, -121.4907742, map Mount Adams East. Feature 1528608, "Pikers Peak", class "Summit", 46.1950677, -121.4869461, BGN board decision 1974. The file has no name for a summit plateau, dome or ridge at the top.
- Forest Service, Trail #183 South Climb, https://www.fs.usda.gov/r06/giffordpinchot/recreation/trails/trail-183-south-climb (last updated December 23, 2025): "Mountain climbers continuing beyond the trail's end head up the snow field to 'Lunch Counter', a relatively flat portion of Suksdorf Ridge, then upwards to the false summit 'Pikers Peak' and the true summit above."
- Forest Service, Mt. Adams Summit, https://www.fs.usda.gov/r06/giffordpinchot/recreation/mt-adams-summit (last updated November 17, 2026): "At an elevation of 12,276 feet, Mt. Adams is the second highest peak in Washington". It calls the top only "the summit".
- Forest Service, Mount Adams climbing page of 2008 to 2009, archived by the UNT End of Term web archive, https://webarchive.library.unt.edu/eot2008/20090116014615/http://www.fs.fed.us/gpnf/recreation/mount-adams: "to the false summit also known as Pikers Peak (11,700 feet elevation). Cross the intervening divide to the true summit, some 600 feet higher." For the north side route it says "Ascend icefall to summit dome and then south to the True Summit."
- USGS Volcano Hazards Program, Mount Adams, https://www.usgs.gov/volcanoes/mount-adams: "Elevation: 3,742 (m) 12,277 (f)". No name for the summit area.

Judgment: "True summit". It is the current Forest Service wording, and on Adams it carries information a reader needs: the obvious top seen from the South Climb is Pikers Peak, the false summit, about 600 ft lower. Runner-up: "Summit dome" (the Forest Service's older word, but about the north side route). Not used: "Summit plateau", which climbers say but no source checked here uses.

Note, not a proposed change: the config's 12,276 ft (USGS 3DEP at the GNIS point) matches the Forest Service's 12,276 ft; the USGS volcano page says 12,277 ft.

## 2. The mid level

Checked:

- Forest Service, Trail #183 South Climb (URL above): the trail climbs Crescent Ridge beside Crescent Glacier "until it reaches a large snow field leading to 'Lunch Counter.' The trail ends at about 8500' elevation in the snowfield." Lunch Counter is "a relatively flat portion of Suksdorf Ridge". No elevation for Lunch Counter.
- Forest Service, archived Mount Adams climbing page (URL above): "toward a large flat area know as the 'Lunch Counter' (approximately 9000 feet elevation)", Pikers Peak "(11,700 feet elevation)", and "Lunch Counter, the relatively flat area above Crescent Glacier is the most highly used camping area."
- Forest Service, Mt. Adams Summit (URL above): "Lunch counter, and any area above tree-line, is not a safe place to be in a thunderstorm".
- Forest Service, Mt. Adams Climbing Report, South Climb Route Update 9/20/2026 (PDF), https://www.fs.usda.gov/media/273951, page 2 (rendered and read): "creeks and flowing water are consistent in the Morrison Creek drainage as well as select spots on Lunch Counter in the afternoon sun."
- USGS GNIS (file above): no "Lunch Counter" anywhere in Washington. Suksdorf Ridge is feature 1526677 (BGN board decision 1956), but its point (46.1900593, -121.4860364) is high on the ridge: USGS 3DEP there is 10,985 ft, so it cannot stand in for Lunch Counter. USGS 3DEP at the Pikers Peak point is 11,632 ft.

Where each candidate sits, from Cold Springs (5,560 ft) to the summit (12,276 ft), the config's heights:

| Place            | Elevation      | Share of the way up | Source of elevation                                      |
| ---------------- | -------------- | ------------------- | -------------------------------------------------------- |
| End of Trail 183 | about 8,500 ft | 44%                 | Forest Service, Trail #183 page                          |
| Lunch Counter    | about 9,000 ft | 51%                 | Forest Service, archived climbing page ("approximately") |
| Pikers Peak      | 11,700 ft      | 91%                 | Forest Service, archived page (USGS 3DEP: 11,632 ft)     |

For comparison, St. Helens' Monitor Ridge (6,000 ft) is 49% of the way from Climbers Bivouac (3,700 ft) to the crater rim (8,363 ft), and Hood's Top of Palmer (8,540 ft) is 49% of the way from Timberline (5,939 ft) to the summit (11,235 ft). The 49% point on Adams is about 8,850 ft.

Judgment: "Lunch Counter" at 9,000 ft. It is the stop and camp every South Climb climber knows, the Forest Service names it on its trail, summit and conditions pages, and it lands within two points of the other two mountains' mid levels. Runner-up: "Pikers Peak" at 11,700 ft, which has a GNIS name and a published height, but at 91% of the way up it is a summit level, not a mid level. The weak point: the only published elevation for Lunch Counter is the Forest Service's own "approximately 9000 feet" on a page from 2008 to 2009; the current pages give none. GNIS has no point for it, so no 3DEP height can be taken.

## 3. The base

Checked:

- Forest Service, South Climb Trailhead, https://www.fs.usda.gov/r06/giffordpinchot/recreation/trailhead-south-climb (last updated November 23, 2026): page title "South Climb Trailhead"; directions end "continue driving north past Morrison Creek Campground to South Climb Trailhead located in the old Cold Springs Camp area." Latitude 46.135752, longitude -121.497575 (the config's point). No elevation given.
- Forest Service, Trail #183 South Climb (URL above): "South Climb Trailhead also known as Cold Springs Camp"; "required at South Climb Trailhead/Cold Springs"; FR 8040 runs "to its termination at the South Climb and Coldsprings Trailheads." It also says the climb is "about 6,700 vertical feet".
- Forest Service, Trail #9 Round-the-Mountain, https://www.fs.usda.gov/r06/giffordpinchot/recreation/trails/trail-9-round-mountain (last updated May 11, 2026): "A valid Recreation Pass is required at Cold Springs Campground/South Climb Trailhead."
- Forest Service, Mt. Adams Climbing Conditions Report (South Climb Route Update 11/9/2026): uses only "South Climb Trailhead".
- USGS GNIS (file above): feature 1517936, "Cold Springs", class "Spring", 46.1356119, -121.4925918, about 390 m east of the trailhead point.

Judgment: "Cold Springs". It is the name climbers use, the Forest Service gives it as the trailhead's other name, and it is the config's key. Runner-up: "South Climb Trailhead", the Forest Service's page title, which a reader following the Forest Service link will see.

Elevation: the Forest Service publishes no trailhead elevation. Its "about 6,700 vertical feet" from a 12,276 ft summit implies about 5,580 ft, which agrees with the config's 5,560 ft (USGS 3DEP at the Forest Service's point). No change proposed.

## 4. Is Cold Springs a sno-park?

Checked: no.

- Washington State Parks, Find Sno-Parks, https://parks.wa.gov/find-sno-parks (pages 0 to 5): "Displaying 30 of 126 results alphabetically (A-Z)"; the 126 sno-park pages listed include no Cold Springs, South Climb or Morrison Creek. The nearest named ones are Pineside Sno-Park ("5 miles north of Trout Lake", "Elevation: 2,800 feet", https://parks.wa.gov/find-sno-parks/pineside-sno-park) and Snow King Sno-Park ("6 miles northeast of Trout Lake", "Elevation: 3,225 feet", https://parks.wa.gov/find-sno-parks/snow-king-sno-park). "Cold Creek Sno-Park" is a different place, "32 miles west of Naches".
- Forest Service, South Climb Trailhead (URL above): "Seasons of Use: late Spring through Fall". The page's status badge said "Site Open" on 2026-12-07, which is not a winter access signal (see `sources-draft.md`).
- Forest Service, Mt. Adams Climbing Conditions Report, https://www.fs.usda.gov/r06/giffordpinchot/about-area/mt-adams-climbing-conditions-report (last updated November 17, 2026), and its PDF, https://www.fs.usda.gov/media/277258, pages 1 and 2 (rendered and read): "As of November 9, 2026 the road to the South Climb trailhead above Morrison Creek Campground is closed for the winter. Services to the trailhead along with road will resume in the spring/permit season." and "The road is open to Morrison Creek and four Wheel Drive is recommended."
- Forest Service, archived climbing page (URL above): "The three-mile section of the road beyond Morrison Creek Campground is extremely rough and narrow."
- `setup-report.md`: no SNOTEL station passes the nearest-station rule for Cold Springs (Surprise Lakes is 13.0 mi away and 1,280 ft lower; Potato Hill 14.8 mi, 1,080 ft lower and on the other side of the mountain), so `snow` is `none`.

Judgment: drop `coldsprings` from `parks` and keep it only as the base level. It is a summer trailhead at the end of Forest Road 8040, reached by car only from late spring to fall; in winter the road is closed about three miles below it, at Morrison Creek Campground. Washington does not call it a sno-park, and with no snow number a sno-park card for it would be empty. Runner-up: keep a `parks` entry named "Cold Springs (South Climb Trailhead)" with `snow: none`, if the page needs a base in its snow section to hang the base's links on.

Consequence for the caller to check: a link's `park` must name a key in `parks` (`checkPage` in `src/lib/mountainConfigPage.ts`), so with no park the base's links (question 6) take `"park": null`. I did not check whether the page renders well with an empty `parks` list.

## 5. Climbing pass and registration

Checked:

- Forest Service, Mt. Adams Summit (URL above): "A Mt. Adams Climbing Pass is required from May 1st to September 30th for anyone age 16 and older traveling above 7000ft elevation on Mt. Adams, even if not attempting the summit. During the off-season, October - April, only a self-issued Wilderness Permit is required to climb above 7000'." Passes are "available online at https://www.recreation.gov/activitypass/mt-%20adams-climb"; the pass must be carried and shown in the windshield.
- Forest Service, Trail #183 South Climb (URL above): "Climbing Passes are available online only." "Wilderness Permits are free and self-issued at the trailhead."
- Forest Service, Mt. Adams Climbing Report PDF of 11/9/2026 (URL above), page 1 (rendered and read): "From May 1 until September 30, passes are required." "Free, self-issued, wilderness permits are available at the South Climb Trailhead."
- Forest Service, Mt. Adams Climbing Safety, https://www.fs.usda.gov/r06/giffordpinchot/recreation/mt-adams-climbing-safety (last updated March 7, 2025): "A climbing register is located at the Mt. Adams Ranger Station. For your safety, please remember to sign-in at the Register before your outing." The ranger district office's hours on the trailhead page: Monday, Wednesday and Friday only.
- Name: "Cascade Volcano Pass" is the old name. The archived 2008 to 2009 page says "Purchase of a Cascades Volcano Pass is required if you are climbing above 7,000 feet elevation in Mt.Adams Wilderness, between June 1 and September 30", sold at ranger stations. No current Forest Service page uses that name; all say "Mt. Adams Climbing Pass", May 1 to September 30, online only.

Draft line: "From May 1 to September 30, anyone 16 or older going above 7,000 ft needs a Mt. Adams Climbing Pass, sold online only at Recreation.gov. The rest of the year, a free Wilderness Permit from the trailhead is all you need."

Registration is left out of the line: the only current mention is on the safety page, and the ranger station that holds the register is open three days a week. If wanted, add: "Sign the climbing register at the Mt. Adams Ranger Station in Trout Lake."

## 6. Links for "Other sources worth checking"

Each URL fetched on 2026-12-07 and answered HTTP 200.

| Title the page shows                            | URL                                                                                       | About          | Checked                                                                                                                            |
| ----------------------------------------------- | ----------------------------------------------------------------------------------------- | -------------- | ---------------------------------------------------------------------------------------------------------------------------------- |
| Mt. Adams Ranger District: climbing conditions  | https://www.fs.usda.gov/r06/giffordpinchot/about-area/mt-adams-climbing-conditions-report | Whole mountain | Page title "Mt. Adams Climbing Conditions Report"; "South Climb Route Update: 11/9/2026".                                          |
| Forest Service: climbing Mt. Adams and the pass | https://www.fs.usda.gov/r06/giffordpinchot/recreation/mt-adams-summit                     | Whole mountain | Page title "Mt. Adams Summit"; carries the routes, safety tips and the Mt. Adams Climbing Pass rules.                              |
| NWAC avalanche forecast, West Slopes South      | https://nwac.us/forecasts/avalanche/west-slopes-south                                     | Whole mountain | Page title "West Slopes South - Avalanche Forecast \| NWAC".                                                                       |
| NWAC mountain weather forecast                  | https://nwac.us/mountain-weather-forecast/                                                | Whole mountain | Redirects to https://nwac.us/weather/forecast, title "Mountain Weather \| Northwest Avalanche Center".                             |
| Forest Service: South Climb Trailhead           | https://www.fs.usda.gov/r06/giffordpinchot/recreation/trailhead-south-climb               | Base           | Page title "South Climb Trailhead"; directions, fees, passes.                                                                      |
| NWS point forecast: Cold Springs                | https://forecast.weather.gov/MapClick.php?lat=46.1283&lon=-121.4759                       | Base           | Shows "9 Miles NNE Trout Lake WA, 46.13°N 121.48°W (Elev. 5328 ft)": the grid cell PDT/49,137 the config uses for Cold Springs.    |
| NWS Pendleton forecast discussion               | https://forecast.weather.gov/product.php?site=PDT&issuedby=PDT&product=AFD                | Whole mountain | "Area Forecast Discussion", "National Weather Service Pendleton OR" (FXUS66 KPDT). PDT is the summit's office (`setup-report.md`). |

Which NWAC zone, and why: West Slopes South. NWAC's forecast zone polygons from the national avalanche center API (https://api.avalanche.org/v2/public/products/map-layer/NWAC, fetched 2026-12-07) were tested against the summit point, the Cold Springs point and a point near Lunch Counter; all three fall inside "West Slopes South" (link `https://nwac.us/forecasts/avalanche/west-slopes-south`) and none inside East Slopes South. The Forest Service's own Mt. Adams Summit page links the same zone under its old address (`http://www.nwac.us/avalanche-forecast/current/cascade-west-south/`).

Which address form: the direct zone address above, the form Hood's config uses. The form St. Helens' config uses, `https://nwac.us/avalanche-forecast/#/west-slopes-south`, now redirects to `https://nwac.us/forecasts/avalanche`, the all-zones page, on 2026-12-07. Not a change proposed here, but St. Helens' link may no longer open on its zone.

Which NWS point for Cold Springs: the point the brief gave, `https://forecast.weather.gov/MapClick.php?lat=46.1358&lon=-121.4976`, loads but shows "10 Miles N Trout Lake WA, 46.12°N 121.51°W (Elev. 4567 ft)", the grid cell PDT/48,137 that `setup-report.md` set aside because it stands 993 ft below the trailhead. The point proposed above (the center of cell PDT/49,137, from https://api.weather.gov/gridpoints/PDT/49,137/forecast) shows the 5,328 ft cell the page's own forecast for Cold Springs comes from, so the link and the page agree.

For `page.nwac_weather_line`: NWAC's mountain weather page has no line for Mount Adams. Under West Slopes South it lists Crystal Mountain, Paradise, White Pass and Mt St Helens; under East Slopes South, Tieton River (Darland Mt). The nearest lines to Adams are Mt St Helens and White Pass.

Not proposed: the Forest Service's own "NOAA point forecast (Elev. 9829)", https://forecast.weather.gov/MapClick.php?lat=46.18327717744471&lon=-121.48441314697266, which loads and shows "13 Miles N Trout Lake WA ... (Elev. 9829 ft)", a cell near Lunch Counter. The page already forecasts its levels itself. The climbing report's "Mountain Weather Forecast for Mt Adams" link goes to mountain-forecast.com, a commercial site, not NWAC.

## 7. Route names for the 3D view

Checked:

- Forest Service, Trail #183 South Climb (URL above): page title "Trail #183 South Climb"; body "South Climb Trail #183". It "provides access to the South Climb route up to the summit of Mt. Adams within Mt. Adams Wilderness." It starts on an old road bed through the 2012 Cascade Creek Fire burn, meets Round the Mountain Trail #9 near timberline, crosses the Morrison Creek drainage, climbs Crescent Ridge beside Crescent Glacier, and "ends at about 8500' elevation in the snowfield. Beyond this point it is considered to be a primitive, alpine climbing route that varies with conditions." The Mt. Adams Summit page adds: "There are no maintained, or marked, trails to the summit."
- `setup-report.md`, trail candidates (Forest Service EDW): 183 SOUTH CLIMB, 5.2 km inside the circle, ground 1,693 to 2,527 m (5,554 to 8,291 ft). So the drawn line ends below Lunch Counter, as the Forest Service says.
- Forest Service, Trail #9 Round-the-Mountain (URL above): "The 8.3 mile Round the Mountain Trail ... follows a generally rolling grade around the base of Mt. Adams. ... This trail connects the Pacific Crest Trail #2000 on the west side of Mt Adams with Yakama Indian Reservation Tract D area on the eastern flank of Mt Adams." From the PCT near Horseshoe Meadows it heads southeast at around 6,000 ft, past Looking Glass Lake Trail #9A, Shorthorn Trail #16 and South Climb Trail #183, then "enters the Yakama Indian Reservation at the junction with Snipes Mountain Trail #11. The Forest Service maintains the trail to the reservation boundary." It "enters Bird Creek Meadows" and "ends on Road 8290.285 in the reservation."
- Forest Service, Wilderness: Mt. Adams, https://www.fs.usda.gov/r06/giffordpinchot/recreation/wilderness-mt-adams (last updated September 30, 2025): "The eastern half of Mt. Adams lies within the Yakama Nation Indian Reservation ... The portion of the mountain on Yakama Nation lands is largely closed to recreation. Permits are required to use the section of the Round-the-Mountain trail in the Yakama Indian Reservation also known as the Tract D Recreation Area."
- Forest Service, Mt. Adams Summit (URL above), campfire rule: the closed area runs above Round-The-Mountain Trail #9 west to the Pacific Crest Trail #2000, above the PCT north to Highline Trail #114, and above Trail #114 north and east to the forest boundary. That is the Forest Service's own outline of the trails that ring its half of the mountain. Highline Trail #114's own page did not load (HTTP 404 at https://www.fs.usda.gov/r06/giffordpinchot/recreation/trails/trail-114-highline).

Judgment:

- Climbing route: name "South Climb Trail", note "Cold Springs to below Lunch Counter". The note says where the drawn line stops, since the trail ends at about 8,500 ft and the route above it is unmarked. Runner-up: "South Climb", note "Trail 183, from Cold Springs".
- Round the mountain: name "Round the Mountain Trail", note "South side only, from the Pacific Crest Trail to Bird Creek Meadows". No trail goes all the way round Adams: Trail 9 covers the south side only, and the east side is Yakama Nation land, largely closed. Runner-up: draw Trail 9 with the PCT (west side) and Highline Trail #114 (north side) as one layer, named "Trails round the mountain", note "Forest Service side; the east side is Yakama Nation land". That shows more of a ring but joins three trails under one name the Forest Service does not use.

## Not found

- A current Forest Service elevation for Lunch Counter; the only one is on the archived 2008 to 2009 page. GNIS has no Lunch Counter.
- A Forest Service elevation for the South Climb Trailhead.
- Any source naming the top of Adams a "summit plateau".
- A Forest Service page for Highline Trail #114 (the address tried returned 404).
- Any source using "Cascade Volcano Pass" for the current pass.
- A trail all the way round Mount Adams on any Forest Service page.
- The current price of the Mt. Adams Climbing Pass (the Forest Service pages send readers to Recreation.gov; not fetched, not needed for the line).

## Calls made

- Summit place "True summit"; the alternative was "Summit dome" (older Forest Service wording) or "Summit plateau" (climbers' word, no source found).
- Mid level Lunch Counter at 9,000 ft from the archived Forest Service page; the alternative was Pikers Peak at 11,700 ft, or Lunch Counter with the height taken as the trail's end, 8,500 ft.
- Base place "Cold Springs"; the alternative was "South Climb Trailhead".
- Recommended dropping `coldsprings` from `parks`; the alternative was keeping it as "Cold Springs (South Climb Trailhead)" with `snow: none`.
- Pass line names only the climbing pass and the wilderness permit and leaves the register out; the alternative was adding the ranger station register sentence.
- NWAC link in the direct zone form `https://nwac.us/forecasts/avalanche/west-slopes-south`; the alternative was St. Helens' `#/west-slopes-south` form, which now lands on the all-zones page.
- NWS point forecast for Cold Springs at lat 46.1283, lon -121.4759 (the 5,328 ft cell the page uses); the alternative was the brief's lat 46.1358, lon -121.4976, which shows the 4,567 ft cell.
- Link titles follow Hood's pattern ("Mt. Adams Ranger District: climbing conditions", "NWS point forecast: Cold Springs", "NWS Pendleton forecast discussion"); the alternative was "Forest Service: Mt. Adams climbing conditions".
- Did not propose the Forest Service's upper mountain NOAA point (9,829 ft) as a link; the alternative was adding it as "NWS point forecast: near Lunch Counter".
- Round the mountain layer is Trail 9 alone, noted as south side only; the alternative was joining Trail 9, the PCT and Highline Trail #114 into one layer.

## In the config (2026-12-07)

What went into `mountains/mt-adams.json` from this draft, and the calls made there.

- Places as proposed above: True summit, Lunch Counter at 9,000 ft, Cold Springs.
- `parks`: Cold Springs kept, against this draft's proposal, named "Cold Springs" (not a sno-park). Its kind is `none`, which the page shows as no number; keeping it gives the page its base section, where the base's own NWS forecast, the climbing report's note and the trailhead links show, as Mount Shasta's Bunny Flat does. Dropping it would leave the refresh with no main base (forecast.json's main base forecast, which the sanity check asks for) and the page code needs at least one entry.
- Stations, by the rule of keeping those within 15 km of the summit: none. The nearest, Potato Hill, is 16.5 km away on the north side; Cold Springs' kind is `none`, so no station is kept for it either. The other choice was to keep Potato Hill as the one station shown.
- `page.coarse_model_ft`: null, as Hood's: how low the coarse models smooth this mountain has not been looked up.
- `page.route_layers`: empty. No routes are drawn yet: picking them in `setup.json` means running the ground step again. Proposed for then: "South Climb Trail" (Trail 183, Cold Springs to below Lunch Counter) in the climbing layer, and "Round the Mountain Trail" (Trail 9, the south side only) in the round the mountain layer.
- `page.aim_height_m`: 1900, the starting value the session that owns the 3D view gave (St. Helens 1,450, Hood 2,300); it tunes these by eye later.
- `page.nwac_weather_line`: "Their mountain weather forecast covers Mount Adams in its West Slopes South zone, with snow levels and ridge winds." NWAC's mountain weather forecast, https://nwac.us/mountain-weather-forecast/ (read 2026-12-07): its snow level, temperature and ridgeline wind tables have one row per zone ("Olympics", "West Slopes North", "West Slopes Central", "West Slopes South", "Stevens Pass", "Snoqualmie Pass", "East Slopes North", "East Slopes Central", "East Slopes South", "Mt Hood"), and its precipitation table has rows for stations, among them "Paradise", "White Pass" and "Mt St Helens". It has no row named for Mount Adams; the zone shapes put Adams in West Slopes South (question 6). The other choice was null, since no row names the mountain.
