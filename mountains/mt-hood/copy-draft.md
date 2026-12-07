# Mount Hood: page copy draft

Drafted 2026-12-07 for the `{"draft": ...}` fields in `mountains/mt-hood.json`. Every source below was read on 2026-12-07. Each question keeps what a source says (checked) apart from the proposal (judgment).

## Proposed values

| Field               | Proposed value      | Reason                                                                                                                                                                                                                                    |
| ------------------- | ------------------- | ----------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| `levels[0].place`   | Summit ridge        | Climbers top out on the summit ridge. The level is already named "Summit", so "Summit" again would repeat it; "Summit ridge" is as short as St. Helens' "Crater rim".                                                                     |
| `levels[1].place`   | Top of Palmer       | The best known stop on the south side route, at 49% of the way from Timberline to the summit (St. Helens' Monitor Ridge is at 49% of the way from Climbers Bivouac).                                                                      |
| `levels[1].elev_ft` | 8540                | Timberline's own figure for the top of the Palmer lift. The Forest Service rounds it to 8,600.                                                                                                                                            |
| `levels[2].place`   | Timberline Lodge    | What climbers and the route guides call the start.                                                                                                                                                                                        |
| `parks[0].name`     | Timberline Sno-Park | Keep it in parks: Oregon's own Sno-Park brochure lists "Timberline" as Mt. Hood Sno-Park A, and the Forest Service lists it in its Sno-Park table with a permit required. "Sno-Park" is added in the style of "Marble Mountain Sno-Park". |

One line for the page, if wanted (question 5): "Above 9,500 ft you need a Mt. Hood Climbing Permit from Recreation.gov. Register at the Climbers Registration area at the Wy'East Day Lodge at Timberline."

## 1. The summit level's place

Checked:

- USGS GNIS, Oregon names file (`DomesticNames_OR_Text.zip` from https://prd-tnm.s3.amazonaws.com/StagedProducts/GeographicNames/DomesticNames/DomesticNames_OR_Text.zip): feature 1143711, name "Mount Hood", class "Summit", 45.3733674, -121.6957784, map Mount Hood South. The file has no separate name for the summit ridge or the top.
- Forest Service, Climbing Mt. Hood, https://www.fs.usda.gov/r06/mthood/permits/climbing-mt-hood: "Most climbers time their climb to reach the summit at sunrise." It names "the Hogsback ridge" but no ridge at the top.
- Mountain Shop (a Portland climbing shop), South Side Routes, https://www.mountainshop.net/climbing-mount-hood-south-side-routes/: "Follow the Hogsback toward the summit rim." and "It's best to begin following the summit ridge to the right as soon as you are able to". It also says "summit rim" for the edge the Hogsback leads to.
- USGS Volcano Hazards Program, Mount Hood, https://www.usgs.gov/volcanoes/mount-hood: "3,426 (m) 11,240 (f)". No name for the summit area.
- Timberline, Ski Area, https://timberlinelodge.com/mountain/ski-area: "Mt. Hood's elevation is 11,245 feet."

Judgment: "Summit ridge". It is the climbers' word (the route ends by walking the summit ridge to the top), and it does not repeat the level name. Runner-up: "Summit". Not found: a Forest Service or Portland Mountain Rescue page naming the top beyond "the summit".

Note, not a proposed change: the config's 11,235 ft (USGS 3DEP at the GNIS point) differs from the USGS volcano page's 11,240 ft and Timberline's 11,245 ft.

## 2. The mid level

Checked:

- Timberline, Ski Area, https://timberlinelodge.com/mountain/ski-area: "The highest operation point is the top of Palmer at 8,540 feet." and "Silcox Hut is at 7,000 feet." The Palmer Snowcat runs "to 8,540 feet" in winter, when the lift does not.
- Forest Service, Climbing Mt. Hood (URL above): campers use the Triangle Moraine area "200 to 800 vertical feet above the top of the Palmer lift (8,600 feet in elevation)"; "On the South Climbing Route, 9,500 feet is roughly at the top of Triangle Moraine." It names Devils Kitchen, the Hogsback, Crater Rock and the Old Chute without elevations.
- Mountain Shop (URL above): "Silcox Warming Hut (7,016 ft.)", "the top of the Palmer Snow Field (8,540 ft.)", and "Head north toward Crater Rock from the lift house."
- USGS GNIS (file above) has Triangle Moraine, Devils Kitchen, Crater Rock and Palmer Glacier as named features, with no elevations. It has no Silcox Hut, Hogsback or Palmer lift.

Where each candidate sits, from Timberline (5,939 ft) to the summit (11,235 ft), the config's heights:

| Place                | Elevation      | Share of the way up | Source of elevation                   |
| -------------------- | -------------- | ------------------- | ------------------------------------- |
| Silcox Hut           | 7,000 ft       | 20%                 | Timberline                            |
| Top of Palmer        | 8,540 ft       | 49%                 | Timberline (Forest Service: 8,600 ft) |
| Triangle Moraine top | about 9,500 ft | 67%                 | Forest Service ("roughly")            |

For comparison, St. Helens' Monitor Ridge (6,000 ft) is 49% of the way from Climbers Bivouac (3,700 ft) to the crater rim (8,363 ft), and 58% from Marble Mountain Sno-Park (2,700 ft). The 45% point on Hood is about 8,320 ft.

Judgment: "Top of Palmer" at 8,540 ft. It is the stop every south side climber knows, the guides use it as the first big landmark, the lift operator publishes its height, and it lands at the same share of the climb as Monitor Ridge. Runner-up: "Triangle Moraine", the usual camp, but no source gives it a single elevation (the Forest Service says its top is roughly 9,500 ft), and it sits higher, at about two thirds of the way.

Not used: the Forest Service page lists UTM points for the route (NAD 27). USGS 3DEP at those points gives the top of Palmer 8,478 ft, but Silcox Hut 6,192 ft, far below every published figure for the hut, so the page's coordinates are not precise enough to measure heights from.

## 3. The base

Checked:

- Forest Service, Climbing Mt. Hood (URL above): "Fill out a climber's registration form at the Climbers Registration area at the Wy'East day lodge, if starting at Timberline."
- Forest Service, Mt. Hood Climbing Conditions Report, issued November 10, 2026, https://www.fs.usda.gov/r06/mthood/conditions/mt-hood-climbing-conditions-report: "The Salmon River Lot at the Timberline ski area is the primary point of access to the upper mountain."
- Mountain Shop (URL above): "From Timberline Lodge (5,924 ft.), head north across the parking lot".
- Timberline, Ski Area (URL above): "Timberline Lodge is located at 6,000 feet."
- Forest Service, Sno-Parks on Mt. Hood, https://www.fs.usda.gov/r06/mthood/recreation/sno-parks-mt-hood: under Ski Areas, "Timberline Lodge (6,000 feet)".
- Forest Service, Timberline Lodge & Ski Area, https://www.fs.usda.gov/r06/mthood/recreation/timberline-lodge-ski-area: no elevation; coordinates 45.3309, -121.7113 (the config's point).

Judgment: "Timberline Lodge". The config's 5,939 ft (USGS 3DEP at the Forest Service's point) agrees with the published 6,000 ft and 5,924 ft; no change proposed. "Salmon River Lot" is the Forest Service's name for the parking climbers use, but it is a lot name few readers know, so it is left off the page.

## 4. Is Timberline an Oregon Sno-Park?

Checked: yes, a designated Oregon Sno-Park, named "Timberline".

- Oregon DMV, Oregon Sno-Parks brochure, Form 735-6642 (10-26), https://www.oregon.gov/odot/forms/dmv/6642.pdf, page 4 (rendered and read): under the heading "Mt. Hood", the first entry is "A. Timberline, 6 miles north of Government Camp. Mt. Hood National Forest." The brochure's introduction is headed "OREGON SNO-PARKS".
- Forest Service, Mt. Hood winter recreation sheet (PDF, last modified 2022), https://www.fs.usda.gov/media/158587, page 2 (rendered and read): a table headed "Sno-Park", "A sno-park permit is required at all areas except those marked *", has the row "Timberline: 6 miles north of Gov. Camp off US 26", elevation 6000', with no asterisk.
- Forest Service, Climbing Mt. Hood (URL above): "Oregon Sno-Park permits are required November 1 through April 30 at all sno-parks," which the page says includes all Timberline parking lots (the Climbing Conditions Report says the same: "all Timberline parking lots and the Tilly Jane Sno-Park").
- Forest Service, Sno-Parks on Mt. Hood (URL above): lists "Timberline Lodge (6,000 feet)" under Ski Areas, not Sno-Parks, but says "Overnight camping is allowed in all sno-parks on Mt. Hood except for Timberline Lodge, Summit rest area, and Government Camp Loop."
- ODOT, Sno-Park Program, https://www.oregon.gov/odot/maintenance/pages/sno-park-program.aspx: does not mention Timberline; points to TripCheck for the list. TripCheck's Sno-Park page (https://www.tripcheck.com/Pages/Sno-Parks) loads its list from a map that could not be read.

Judgment: keep Timberline in `parks`, named "Timberline Sno-Park". Oregon calls it "Timberline" in its Sno-Park list; no source spells out "Timberline Sno-Park", so the suffix is added to match the page's "Marble Mountain Sno-Park". If the exact Oregon wording matters more than matching, use "Timberline".

## 5. Climbing permit and registration

Checked, Forest Service, Climbing Mt. Hood (URL above):

- "The Mt. Hood Climbing Permit is required for all people traveling above 9,500 ft. elevation." Bought on Recreation.gov any time before the climb, with no advance reservation; $20 for 3 days, $50 for a year. "The permit does not cover parking."
- "Fill out a climber's registration form at the Climbers Registration area at the Wy'East day lodge, if starting at Timberline." The Climbing Conditions Report (URL above) says the forms are "highly recommended" and that "Climbers Registration is in the Wy'East Day Lodge at Timberline."

Draft line: "Above 9,500 ft you need a Mt. Hood Climbing Permit from Recreation.gov. Register at the Climbers Registration area at the Wy'East Day Lodge at Timberline."

## Not found

- A Portland Mountain Rescue route description.
- A guide service's own route page (Timberline Mountain Guides' site did not come up; The Mountaineers' route page refused the request).
- An authoritative survey elevation for Silcox Hut, the top of Palmer or Triangle Moraine (GNIS carries no elevations; only Timberline and the Forest Service publish figures).
- Any source using the exact name "Timberline Sno-Park".
