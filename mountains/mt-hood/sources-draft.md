# Mount Hood: written sources (draft)

Drafted 2026-12-04 for plan 08 ("Written sources to summarize ... Peter approves"). Nothing here is approved yet: no code may fetch these until Peter approves each row and it is copied into `docs/Data-sources.md`. Every page, terms page and robots.txt below was fetched on 2026-12-04 with the User-Agent `msh-weather (+https://msh-weather.nodecreek.com)`, and each text window was tested with the pipeline's own `scrape.page_text` on the fetched HTML. This is a reading of published terms, not legal advice.

## Ranked

1. **Mt. Hood Climbing Rangers' climbing conditions report** (Forest Service, Mt. Hood National Forest). The one source written for the south side climb. Twice weekly in season, occasional statements otherwise. May we: yes.
2. **Timberline Lodge current conditions.** Updated daily in winter; new snow, base depth at 6,000 ft, road status, what is open, closures. Covers the base itself. May we: unclear, low risk (same footing as the Mount St. Helens Institute).
3. **Mt. Hood National Forest snow report** (sno-park conditions). Weekly in winter, but forest wide and not yet started for the 2026 to 2027 season. Optional; worth it mainly for readers using the sno-parks around Government Camp. May we: yes.
4. **Cliff Mass Weather blog** (already used). Keep it; give the brief a Hood version (below).

### Left out, and why

| Candidate                                                                                               | Why not                                                                                                                                                                                                                                                                                                          |
| ------------------------------------------------------------------------------------------------------- | ---------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| NWAC Mt. Hood avalanche and mountain weather forecasts                                                  | Link only, never fetched or summarized (ADR-0002). Same terms on Hood.                                                                                                                                                                                                                                           |
| SummitPost "Mount Hood Current Conditions Page"                                                         | robots.txt (checked 2026-12-04) has `User-agent: ClaudeBot` and `User-agent: anthropic-ai` with `Disallow: /`, plus most other AI agents. Also user written, irregular.                                                                                                                                          |
| Cascade Climbers trip reports                                                                           | robots.txt (checked 2026-12-04) disallows `ClaudeBot`, `anthropic-ai` and `Claude-Web`, and declares `Content-Signal: search=yes,ai-train=no,use=reference`.                                                                                                                                                     |
| Mountain Shop "Climbing Mount Hood: Current Conditions"                                                 | Fetched 2026-12-04: a fixed list of links (to the rangers' report, NWAC, NOAA), no conditions text of its own.                                                                                                                                                                                                   |
| Portland Mountain Rescue (pmru.org)                                                                     | Fetched 2026-12-04: safety pages and a copyright line, no conditions notes. Its updates are on Instagram, which a simple fetch cannot read.                                                                                                                                                                      |
| Timberline Mountain Guides                                                                              | Fetched the home page 2026-12-04: no conditions page or blog linked.                                                                                                                                                                                                                                             |
| ODOT TripCheck (US 26, Timberline Road)                                                                 | Its data API needs a registered account and subscription key (TripCheck API page and ODOT API portal, per search results 2026-12-04; not signed up, per the rules). Its road pages are a JavaScript map, and tripcheck.com/robots.txt returned 404. Terms unread. Timberline's page already carries a road line. |
| Mountaineers trip reports, Mountain-Forecast climbing notes, OnTheSnow and other ski report aggregators | Not checked further: trip reports are irregular member posts, and the aggregators repackage Timberline's own report. Terms unread.                                                                                                                                                                               |

## Draft rows for docs/Data-sources.md

| Source                                               | How we use it                                                                                    | May we?           | What it requires                                                                                                                                                                                                                                                                                                                                                                                                                                                                | Evidence                                                                                                                                                                                                                                            |
| ---------------------------------------------------- | ------------------------------------------------------------------------------------------------ | ----------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | --------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| Mt. Hood Climbing Rangers climbing conditions report | Fetch, summarize the report in our own words with a link (Mount Hood)                            | Yes               | Forest Service disclaimer: "Information presented on the Forest Service website is considered public information and may be distributed or copied. Use of appropriate byline/photo/image credits is requested." Credit the Mt. Hood Climbing Rangers, USDA Forest Service. robots.txt does not block `/r06/`. The report names NWAC and points readers to it but, in the four versions read, does not reproduce NWAC's forecast; only the rangers' own text is sent (ADR-0002). | [climbing conditions report](https://www.fs.usda.gov/r06/mthood/conditions/mt-hood-climbing-conditions-report), [disclaimers](https://www.fs.usda.gov/about-agency/disclaimers-important-notices), [robots.txt](https://www.fs.usda.gov/robots.txt) |
| Timberline Lodge current conditions                  | Fetch, summarize snow, road and operating status in our own words with a link (Mount Hood)       | Unclear, low risk | No terms of use found (the footer links Privacy Policy and Accessibility only; `/terms-of-use/` and similar return 404); only "Copyright 2026 Timberline Lodge". robots.txt allows everything with `Crawl-delay: 10`. A short summary in our own words with a link and date; numbers it gives are attributed to Timberline, never shown as ours. Asking them would settle it.                                                                                                   | [current conditions](https://www.timberlinelodge.com/conditions), [privacy policy](https://www.timberlinelodge.com/privacy-policy/), [robots.txt](https://www.timberlinelodge.com/robots.txt)                                                       |
| Mt. Hood National Forest snow report                 | Fetch, summarize the latest sno-park conditions update in our own words with a link (Mount Hood) | Yes               | The same Forest Service disclaimer as the climbing report: public information, credits requested. Credit USDA Forest Service, Mt. Hood National Forest. robots.txt does not block `/r06/`.                                                                                                                                                                                                                                                                                      | [snow report](https://www.fs.usda.gov/r06/mthood/conditions/snow-report), [disclaimers](https://www.fs.usda.gov/about-agency/disclaimers-important-notices), [robots.txt](https://www.fs.usda.gov/robots.txt)                                       |

Cliff Mass's row needs no change: the same feed, the same terms. Only its use note gains "(Mount St. Helens and Mount Hood)".

For "How the pipeline reads the written sources", draft lines:

- **Mt. Hood Climbing Rangers:** only the report, from "Issued" to the first of "Remember: You are responsible" or "REQUIRED MT. HOOD CLIMBING PERMIT", is sent to Claude. The report points to NWAC but does not quote it; if a later report quotes NWAC's forecast, that report is not sent (ADR-0002).
- **Timberline Lodge:** only the conditions block, from "Current Conditions On the Mountain" to "Getting Here", is sent to Claude. The block's temperature and wind change every few hours, so its text changes on almost every run and Claude is called twice a day for it.
- **Mt. Hood National Forest snow report:** only the latest update, from "CONDITIONS UPDATE" to "Current Snow Conditions", is sent to Claude.

## Each source in detail

Facts checked are marked **Checked**; my judgment is marked **Judgment**.

### 1. Mt. Hood Climbing Rangers climbing conditions report

- URL: `https://www.fs.usda.gov/r06/mthood/conditions/mt-hood-climbing-conditions-report`
- **Checked 2026-12-04, terms:** fs.usda.gov's "Disclaimers and Important Notices" page: "Information presented on the Forest Service website is considered public information and may be distributed or copied. Use of appropriate byline/photo/image credits is requested."
- **Checked 2026-12-04, robots.txt:** `User-agent: *` disallows only admin, login, search, contact, `/node` and similar paths; no AI agent is named; `/r06/` is not blocked.
- **Checked 2026-12-04, fetch:** plain HTML, HTTP 200, no login, no JavaScript needed. `page_text` gives about 7,000 characters: the forest's alert list first, then the report. The report opens "Issued Tuesday, November 10, 2026, by the Mt. Hood Climbing Rangers." and runs through headed sections (AVALANCHES, GLACIAL FEATURES, LONG, SLIDING FALLS, WEATHER, ICEFALL AND ROCKFALL, WEATHER NOTES, SNOW AND ROUTE CONDITIONS), then fixed text on permits, registration, WAG bags, passes and parking.
- **Checked, how often:** the live page is a "Late Fall Climbing Statement" issued 2026-11-10 and says "Regular climbing condition reports ended in July for the 2026 season. We will provide periodic updates this fall and winter and resume regular climbing condition reports in the spring of 2027." Internet Archive copies show reports issued 2026-03-31, 2026-04-14 and 2026-05-05, the last saying "Climbing reports will be issued Tuesday and Friday mornings through early summer." The forest's conditions page says twice weekly "from about early April through early July".
- **Checked, text window:** start `Issued` (occurs once), ends `Remember: You are responsible` and `REQUIRED MT. HOOD CLIMBING PERMIT`. Tested on the live page and the three archived spring reports: windows of 4,670 to 5,239 characters, all under the 6,000 character cap, each holding the summary paragraph through SNOW AND ROUTE CONDITIONS. The phrase `PURCHASE A MT. HOOD CLIMBING PERMIT, REQUIRED FOR ALL TRAVEL` near the top does not match the end marker. Ending at `CLIMB PLANNING INFORMATION` instead was tried and rejected: the 2026-05-05 report ran 6,557 characters to it and would be cut by the cap.
- **Checked, NWAC:** in the four versions read, the report tells readers to check NWAC's forecasts and names them, but does not reproduce NWAC's forecast text.
- **Judgment:** the best Hood source by far, written for exactly this reader. Out of season it goes months without a new report, so the note will often carry an old date; the page already shows each note's date.

Draft config entry:

```
key: hood_climbing_rangers
source: Mt. Hood Climbing Rangers
who: USDA Forest Service, Mt. Hood National Forest
fetch_url / link_prefix: https://www.fs.usda.gov/r06/mthood/conditions/mt-hood-climbing-conditions-report
kind: page
list: the timberline base's notes
max_chars: 700
window: start "Issued", ends ("Remember: You are responsible", "REQUIRED MT. HOOD CLIMBING PERMIT")
```

Draft brief:

> The page is the Mt. Hood Climbing Rangers' climbing conditions report, from the Forest Service. In two to four sentences cover what matters to someone climbing or skiing the south side from Timberline: snow and route conditions on the south side and in the crater, the main hazards the rangers name this week (avalanches, icefall and rockfall, crevasses, long sliding falls), and the weather they expect. If it says regular reports have ended for the season, say so and give what it says about current conditions. Do not repeat any avalanche danger rating. `date` is the date the report was issued.

### 2. Timberline Lodge current conditions

- URL: `https://www.timberlinelodge.com/conditions` (redirects to `https://timberlinelodge.com/conditions/`)
- **Checked 2026-12-04, terms:** no terms of use found. The footer links Accessibility, Manage Your Cookies and the privacy policy, and says only "Copyright 2026 Timberline Lodge". `/terms-of-use/`, `/terms/`, `/terms-and-conditions/` and the `/page/` versions return 404. The privacy policy says nothing on reuse. A web search found the ski area's "Rules of Use" (rules for people on the mountain, not for the website) and no website terms. Terms: none published, as far as I could find.
- **Checked 2026-12-04, robots.txt:** `User-agent: *` and `Crawl-delay: 10`, no `Disallow` (one is commented out). No AI agent named.
- **Checked 2026-12-04, fetch:** plain HTML, HTTP 200, no login; the numbers are in the served HTML, not loaded by script. `page_text` gives about 3,000 characters, starting at "Current Conditions On the Mountain". The block reads: "Weather Updated December 4, 4:09pm", lodge temperature 27, wind 14 NW, snow since 5am 0", 24 hours 1", 72 hours 0", "Base Depth at 6,000'" 9", season total 28"; then "Latest Updates" (this weekend: a terrain park only opening on Bruno's, Dec. 5 and 6, no beginner or regular terrain, "respect closed areas"); then "Road Conditions: Winter driving conditions, chains or traction tires required."
- **Checked, how often:** "Updated December 4, 4:09pm" on the day of the check. The date carries no year.
- **Checked, text window:** start `Current Conditions On the Mountain`, ends `Getting Here` and `Weather Forecasts and Telemetry`: 1,214 characters, from the weather block to the road line.
- **Judgment:** the only daily written source at the base, and it holds the road line climbers want. Two things to weigh. First, it states numbers (base depth, new snow) that sit beside the page's own SNOTEL depth for Timberline; the brief attributes them to Timberline so they are never read as the page's measurement, as the MSHI note does today. Second, its weather line changes every few hours, so the text hash changes almost every run and Claude is called for it twice a day; small cost, but it is the only source that will. Much of the "Latest Updates" text is ski area marketing (tickets, retail); the brief leaves that out.

Draft config entry:

```
key: timberline_conditions
source: Timberline Lodge
who: null
fetch_url / link_prefix: https://www.timberlinelodge.com/conditions
kind: page
list: the timberline base's notes
max_chars: 400
window: start "Current Conditions On the Mountain", ends ("Getting Here", "Weather Forecasts and Telemetry")
```

Draft brief:

> The page is Timberline Lodge's current conditions report. In one or two sentences give, as Timberline's own report, its new snow and base depth figures, whether the ski area is open and how much, the road conditions it states, and any closures or rules for uphill travel. Leave out prices, tickets, shops, food and events. Do not copy its wording. `date` is the date after "Updated", in this year unless that would be after today, then last year.

### 3. Mt. Hood National Forest snow report

- URL: `https://www.fs.usda.gov/r06/mthood/conditions/snow-report`
- **Checked 2026-12-04, terms and robots.txt:** the same as source 1 (same site).
- **Checked 2026-12-04, fetch:** plain HTML, HTTP 200, no login. `page_text` gives about 4,650 characters. It opens "Snow Report", then "CONDITIONS UPDATE: MARCH 20, 2026 This is the final snow conditions update for the 2025-2026 winter season." and a few paragraphs on snow at sno-parks and roads; then fixed text (sno-park permits, a list of TripCheck cameras, ski area links, a winter gear list).
- **Checked, how often:** the page says "We strive to provide conditions updates on a regular basis, generally Friday each week during the winter months." The forest's conditions page says staff "share sno-park conditions in the Mt. Hood Snow Report weekly during winter season months." On 2026-12-04 the latest update was still 2026-03-20 (page "Last updated October 20, 2026"), so this season's updates have not started.
- **Checked, text window:** start `CONDITIONS UPDATE` (occurs once), ends `Current Snow Conditions` and `Do you have your Sno-Park Permit`: 1,190 characters on the live page.
- **Judgment:** useful for sno-park skiers and snowshoers around Government Camp, weaker for climbers, and forest wide rather than about Timberline. Recommend it last of the three new ones; drop it if Peter wants Hood's notes kept to the climb.

Draft config entry:

```
key: hood_snow_report
source: Mt. Hood National Forest snow report
who: USDA Forest Service
fetch_url / link_prefix: https://www.fs.usda.gov/r06/mthood/conditions/snow-report
kind: page
list: the timberline base's notes
max_chars: 400
window: start "CONDITIONS UPDATE", ends ("Current Snow Conditions", "Do you have your Sno-Park Permit")
```

Draft brief:

> The page is the Mt. Hood National Forest snow report, the Forest Service's update on sno-park and forest road conditions around Mount Hood. In one or two sentences give the latest update's facts on snow at the sno-parks and on roads and any closures. If it says it is the final update of a season, say so. Do not copy its wording. `date` is the date of the conditions update.

### 4. Cliff Mass Weather blog (existing source)

- **Checked 2026-12-04:** nothing new to check; its row and robots.txt reading (2026-12-03) stand.
- **Judgment:** keep it for Hood. Cliff Mass writes mostly about Washington and Puget Sound, so on Hood most posts will take the "Broader context" prefix, which is honest. The brief should name the mountain and its region instead of Mount St. Helens. One template filled from the mountain's config:

```
BLOG_PREFIX_BROADER = "Broader context, not a {mountain_short} forecast:"
```

> The text is the latest post on Cliff Mass's weather blog. In one sentence say what it is about. Begin with exactly "Local:" if it is about {mountain} or {region}, otherwise with exactly "Broader context, not a {mountain_short} forecast:". `date` is the post date.

For Mount Hood: mountain "Mount Hood", mountain_short "Mt Hood", region "the north Oregon Cascades". For Mount St. Helens these give back today's wording exactly ("Mount St. Helens", "Mt St Helens", "the south Washington Cascades"), so its golden tests should not change. Hood's prefixes become config values rather than the two constants in `settings.py`.

## Notes for the config work

- `SUMMARY_RULES` in `settings.py` begins "short notes for a free public web page about snow and weather on Mount St. Helens"; it needs the mountain's name from the config too.
- All three new sources fit `kind: page` and the existing `TextWindow`; none needs new fetch code.
- Fetch spacing: Timberline asks `Crawl-delay: 10`. One fetch per run is far inside that.
