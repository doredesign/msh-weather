# Mount Adams: written sources (draft)

Drafted 2026-12-07 for plan 08 ("Written sources to summarize ... Peter approves"). Nothing here is approved yet: no code may fetch these until Peter approves each row and it is copied into `docs/Data-sources.md`. Every page, terms page and robots.txt below was fetched on 2026-12-07 with the User-Agent `msh-weather (+https://msh-weather.nodecreek.com)`, and each text window was tested with the pipeline's own `scrape.page_text` and the window cut in `sources.py` on the fetched HTML. This is a reading of published terms, not legal advice.

Base: Cold Springs, the South Climb trailhead (the `coldsprings` level in `setup.json`). Route: the South Climb (Trail 183) to Lunch Counter and the summit.

## Ranked

1. **Mt. Adams Climbing Conditions Report** (Forest Service, Gifford Pinchot National Forest, Mt. Adams Ranger District). The one source written for the South Climb: route, snowpack, the road to the trailhead, water. Updated a few times a year, months apart. May we: yes.
2. **Cliff Mass Weather blog** (already used). Keep it; Adams sits in the same region as St. Helens, so the brief changes only the mountain's name (below).

Only one new source. I found no other written source for the South Climb that is updated and that we may use.

### Left out, and why

| Candidate                                        | Why not                                                                                                                                                                                                                                                                                                                                                                                                                                                |
| ------------------------------------------------ | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------ |
| NWAC avalanche and mountain weather forecasts    | Link only, never fetched or summarized (ADR-0002). The Forest Service report links them ("NW Avalanche Report", "Washington Mountain Weather Forecast") without quoting them.                                                                                                                                                                                                                                                                          |
| South Climb Trailhead page (Forest Service)      | Fetched 2026-12-07: fixed text (directions, fees, passes, office hours; "Last updated November 23, 2026"). No conditions note. See "Notes for the config work" on its status badge.                                                                                                                                                                                                                                                                    |
| Mt. Adams Summit page (Forest Service)           | Fetched 2026-12-07: fixed safety and permit text; it links "the latest Mt. Adams Climbing Report (PDF)" and repeats a May 19, 2026 route line. The climbing conditions report above is the current one.                                                                                                                                                                                                                                                |
| Pineside and Atkisson sno-parks (WA State Parks) | Fetched 2026-12-07: both are near Trout Lake (Pineside 2,800 ft by County Road 17 and Forest Road 82, about 6 miles south of Cold Springs; Atkisson 2,760 ft on Forest Road 24, southwest of Trout Lake). Neither is on the trailhead's own directions (Forest Roads 80 and 8040). Whether winter climbers start from Pineside I did not check. They would only matter if Adams gets a winter base. The WA State Parks row already covers their terms. |
| WTA trip reports                                 | robots.txt (checked 2026-12-07) names no AI agent but asks `Crawl-delay: 60`. Terms unread. Irregular hiker posts, not a conditions report. Not checked further.                                                                                                                                                                                                                                                                                       |
| Cascade Climbers, SummitPost                     | Not checked again: the Mount Hood draft (2026-12-04) found their robots.txt block ClaudeBot and anthropic-ai.                                                                                                                                                                                                                                                                                                                                          |

## Draft rows for docs/Data-sources.md

| Source                               | How we use it                                                          | May we? | What it requires                                                                                                                                                                                                                                                                                                                                                                                                                | Evidence                                                                                                                                                                                                                                                     |
| ------------------------------------ | ---------------------------------------------------------------------- | ------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------ |
| Mt. Adams Climbing Conditions Report | Fetch, summarize the report in our own words with a link (Mount Adams) | Yes     | Forest Service disclaimer: "Information presented on the Forest Service website is considered public information and may be distributed or copied. Use of appropriate byline/photo/image credits is requested." Credit the Mt. Adams Ranger District, USDA Forest Service. robots.txt does not block `/r06/`. The report links NWAC but does not reproduce its forecast; only the Forest Service's own text is sent (ADR-0002). | [climbing conditions report](https://www.fs.usda.gov/r06/giffordpinchot/about-area/mt-adams-climbing-conditions-report), [disclaimers](https://www.fs.usda.gov/about-agency/disclaimers-important-notices), [robots.txt](https://www.fs.usda.gov/robots.txt) |

Cliff Mass's row needs no change: the same feed, the same terms. Only its use note gains "Mount Adams".

For "How the pipeline reads the written sources", a draft line:

- **Mt. Adams Climbing Conditions Report:** only the report, from "South Climb Route Update" to the first of "Search and Rescue" or "Last updated", is sent to Claude. It links NWAC but does not quote it; if a later report quotes NWAC's forecast, that report is not sent (ADR-0002).

## Each source in detail

Facts checked are marked **Checked**; my judgment is marked **Judgment**.

### 1. Mt. Adams Climbing Conditions Report

- URL: `https://www.fs.usda.gov/r06/giffordpinchot/about-area/mt-adams-climbing-conditions-report`
- **Checked 2026-12-07, terms:** fs.usda.gov's "Disclaimers and Important Notices" page: "Information presented on the Forest Service website is considered public information and may be distributed or copied. Use of appropriate byline/photo/image credits is requested." The existing row for the Gifford Pinchot pages ("Federal work") stands on the same footing.
- **Checked 2026-12-07, robots.txt:** `User-agent: *` disallows admin, login, search, contact, `/node` and similar paths; agents named are Googlebot, Bingbot, Slurp, DuckDuckBot and SiteimproveBot, no AI agent; `/r06/` is not blocked.
- **Checked 2026-12-07, fetch:** plain HTML, HTTP 200, no login, no script needed. `page_text` gives 5,302 characters: a short menu, then "Mt. Adams Climbing Conditions Report South Climb Route Update: 11/9/2026", then sections on climbing passes (May 1 to September 30), human waste bags, "South Climb Trailhead Access: As of November 9, 2026 the road to the South Climb trailhead above Morrison Creek Campground is closed for the winter", links to forecasts, then Snowpack ("fresh snow, which has been accumulating around 5200 ft"), Route Finding (the summer route by Crescent Ridge; "the winter route via Suksdorf Ridge may become the preferable option"), Glissading, Road Conditions, Water, and a Search and Rescue safety alert. "Last updated November 17, 2026".
- **Checked, how often:** Internet Archive copies of 2025-07-14, 2026-04-09 and 2026-04-11 all show "Route Update: 6/24/25" (the 2026 copies with "Last updated December 29, 2025"); the live page shows "Route Update: 11/9/2026". So the route update changed at most a few times in 17 months, with page edits between. The archive does not show how many updates were posted in the 2026 summer season.
- **Checked, text window:** start `South Climb Route Update` (occurs once), ends `Search and Rescue` and `Last updated`. Windows: 4,113 characters live, 4,146 on the 2025-07-14 copy, 4,003 on the 2026-04-11 copy, all under the 6,000 character cap, each from the update date through Water.
- **Checked, NWAC:** the report links "NW Avalanche Report" and "Washington Mountain Weather Forecast for Mt Adams" by name only; no NWAC forecast text is on the page.
- **Judgment:** the only Adams source written for the climb, and plain enough to summarize well. Its weakness is age: a note may be months old, which the page shows by its date. About half the window is fixed text on passes and waste bags; the brief mentions passes only when their season applies.

Draft config entry:

```
key: adams_climbing_report
source: Mt. Adams Climbing Conditions Report
who: USDA Forest Service, Mt. Adams Ranger District
fetch_url / link_prefix: https://www.fs.usda.gov/r06/giffordpinchot/about-area/mt-adams-climbing-conditions-report
kind: page
list: the coldsprings base's notes
max_chars: 700
window: start "South Climb Route Update", ends ("Search and Rescue", "Last updated")
```

Draft brief:

> The page is the Forest Service's Mt. Adams climbing conditions report. In two to four sentences cover what matters to someone climbing the South Climb from Cold Springs: whether the road to the South Climb trailhead is open and how far, snow on the route and where it starts, the route it recommends (Crescent Ridge or Suksdorf Ridge) and its hazards, and water. Mention the climbing pass only if the report's date falls between May 1 and September 30. Do not repeat any avalanche danger rating. Do not copy its wording. `date` is the route update date.

### 2. Cliff Mass Weather blog (existing source)

- **Checked 2026-12-07:** nothing new to check; its row and robots.txt reading (2026-12-03) stand.
- **Checked 2026-12-07:** of his latest 100 posts (2026-05-25 to 2026-12-05), "Adams" and "St. Helens" appear in none, "Rainier" in 4. Most Adams notes will be "Broader context", as most St. Helens notes are.
- **Judgment:** keep it for Adams, as for St. Helens: it is the one regional forecaster's voice the page has. Adams is in the south Washington Cascades with St. Helens, so the same region decides "Local:". Fill the Mount Hood draft's template with: mountain "Mount Adams", mountain_short "Mt Adams", region "the south Washington Cascades".

> The text is the latest post on Cliff Mass's weather blog. In one sentence say what it is about. Begin with exactly "Local:" if it is about Mount Adams or the south Washington Cascades, otherwise with exactly "Broader context, not a Mt Adams forecast:". `date` is the post date.

## Notes for the config work

- The report fits `kind: page` and the existing `TextWindow`; no new fetch code.
- **The trailhead's status badge is not a winter access signal.** The South Climb Trailhead page (`https://www.fs.usda.gov/r06/giffordpinchot/recreation/trailhead-south-climb`) has the same `status__heading` badge that `fetch_access` reads for Climbers Bivouac; on 2026-12-07 it said "Site Open", while the climbing report said the road above Morrison Creek has been closed for the winter since November 9, 2026. The page has no "quick-snapshot" conditions note for `fetch_access` to find a closing date in. If Adams gets an `access` entry, it would show the base as open all winter. Recommend no `access` entry for Adams; the climbing report's note carries the road.
- Cold Springs has no SNOTEL station (plan 08), so the report's "Snowpack" line is the only written word on snow near the base. The brief attributes it to the Forest Service and asks for no number of its own.

## Calls made in this draft

- Recommended no second new source for Adams rather than add the trailhead page or a sno-park far from the route.
- Recommended no `access` entry for Adams (reason above); the other choice is to add one and accept "open" in winter.
- Ended the window before the Search and Rescue alert (a standing notice about response times, not conditions).
