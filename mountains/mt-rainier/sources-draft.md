# Mount Rainier: written sources (draft)

Drafted 2026-12-07 for plan 08 ("Written sources to summarize ... Peter approves"). Nothing here is approved yet: no code may fetch these until Peter approves each row and it is copied into `docs/Data-sources.md`. Every page, terms page, feed and robots.txt below was fetched on 2026-12-07 with the User-Agent `msh-weather (+https://msh-weather.nodecreek.com)`, and each text was tested with the pipeline's own reading (`scrape.page_text` and the window cut in `sources.py` for pages, `sources.read_source` for the feed) on the fetched bytes. This is a reading of published terms, not legal advice.

Base: Paradise (the `paradise` level in `setup.json`). Route: the Muir Snowfield to Camp Muir, then the Disappointment Cleaver.

## Ranked

1. **Mount Rainier climbing rangers' blog** (National Park Service climbing rangers, on Blogger). The one source written for the climb from Paradise: route updates for the Disappointment Cleaver and the Muir Snowfield, weekly or more from late April to early September, a few posts the rest of the year. May we: yes.
2. **Mount Rainier National Park road status.** Whether the road from Longmire to Paradise is open, the winter gate schedule and the tire chain rule. Updated when road status changes (a few times a season). May we: yes.
3. **Cliff Mass Weather blog** (already used). Keep it; give the brief a Rainier version (below).

### Left out, and why

| Candidate                                                         | Why not                                                                                                                                                                                                                                                                                                                                                                              |
| ----------------------------------------------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------ |
| NWAC avalanche and mountain weather forecasts, Paradise telemetry | Link only, never fetched or summarized (ADR-0002). The same NWAC terms cover Rainier.                                                                                                                                                                                                                                                                                                |
| The daily Longmire gate status (park alerts)                      | Fetched 2026-12-07: the road status page says "Check Alerts at the top of this website for ... daily status of the Longmire gate in winter", but the alerts are not in the served HTML of the road status, conditions or home pages (loaded by script). The NPS Data API's alerts endpoint answered `API_KEY_MISSING`: it needs a registered key, so I stopped there, per the rules. |
| NPS "Climbing" page (`/mora/planyourvisit/climbing.htm`)          | Fetched 2026-12-07: fixed text on permits, fees and registration; no conditions. It points readers to the climbing blog "For recent route conditions updates".                                                                                                                                                                                                                       |
| NPS "Alerts & Conditions" and "Weather" pages                     | Fetched 2026-12-07: the conditions page holds park wide notices (fires, the Grove of the Patriarchs closure, drones); the weather page is fixed text (last updated September 3, 2024) with the forecast loaded by script. Nothing for Paradise that the road status page does not say better.                                                                                        |
| RMI Expeditions blog (guided team dispatches)                     | Checked 2026-12-07: robots.txt allows everything; no terms of use found, only "© 2026 Rainier Mountaineering, Inc. All rights reserved." on the home page, and the privacy policy says nothing on reuse. Written about guided teams' days, in season only; the rangers' blog covers the same route for independent climbers. Not checked further.                                    |
| Cascade Climbers, SummitPost, Mountaineers trip reports           | Not checked again: the Mount Hood draft (2026-12-04) found Cascade Climbers' and SummitPost's robots.txt block ClaudeBot and anthropic-ai; trip reports are irregular member posts.                                                                                                                                                                                                  |
| Disappointment Cleaver route brief (NPS PDF)                      | A fixed route description (2017), not a conditions report. Worth a plain link, not a summary.                                                                                                                                                                                                                                                                                        |

## Draft rows for docs/Data-sources.md

| Source                                  | How we use it                                                                            | May we? | What it requires                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                      | Evidence                                                                                                                                                                                                                                                                                                                     |
| --------------------------------------- | ---------------------------------------------------------------------------------------- | ------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | ---------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| Mount Rainier climbing rangers' blog    | Title, date and link of the latest post, plus a summary in our own words (Mount Rainier) | Yes     | Written by the park's climbing rangers ("This blog is maintained by the Climbing Rangers"), so a federal work under the NPS disclaimer: "material created by the National Park Service and presented on this website, unless otherwise indicated, is generally considered in the public domain"; "a citation or acknowledgement of the National Park Service as the source is appreciated." Even read as an ordinary copyrighted blog (like Cliff Mass), a short summary in our own words with a link is the same use. Ordinary feed use; robots.txt allows `/feeds`. Credit the Mount Rainier climbing rangers, National Park Service. In the 60 posts read, the rangers point to NWAC but do not reproduce its forecast (ADR-0002). | [blog](https://mountrainierclimbing.blogspot.com/), [NPS climbing page linking it](https://www.nps.gov/mora/planyourvisit/climbing.htm), [NPS disclaimer](https://www.nps.gov/aboutus/disclaimer.htm), [Google terms](https://policies.google.com/terms), [robots.txt](https://mountrainierclimbing.blogspot.com/robots.txt) |
| Mount Rainier National Park road status | Fetch, summarize the road to Paradise in our own words with a link (Mount Rainier)       | Yes     | The same NPS disclaimer: public domain, acknowledgement of the NPS appreciated. Credit National Park Service, Mount Rainier National Park. robots.txt disallows only `/ns/`, `/search/` and `loader.cfm`; no AI agent named.                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                          | [road status](https://www.nps.gov/mora/planyourvisit/road-status.htm), [NPS disclaimer](https://www.nps.gov/aboutus/disclaimer.htm), [robots.txt](https://www.nps.gov/robots.txt)                                                                                                                                            |

Cliff Mass's row needs no change: the same feed, the same terms. Only its use note gains "Mount Rainier".

For "How the pipeline reads the written sources", draft lines:

- **Mount Rainier climbing rangers' blog:** the same Blogger feed form as Cliff Mass (`/feeds/posts/default?alt=json&max-results=1`). Only the latest post's title, date and link are kept as they are; its text goes to Claude for the note and is not stored. The posts point to NWAC but do not quote it; a post that quotes NWAC's forecast is not sent (ADR-0002).
- **Mount Rainier road status:** only the report, from "Road Status - Updated" to "Mowich Lake Road", is sent to Claude.

## Each source in detail

Facts checked are marked **Checked**; my judgment is marked **Judgment**.

### 1. Mount Rainier climbing rangers' blog

- Feed: `https://mountrainierclimbing.blogspot.com/feeds/posts/default?alt=json&max-results=1`; link prefix `https://mountrainierclimbing.blogspot.com/`
- **Checked 2026-12-07, who writes it:** the feed's subtitle: "This blog is maintained by the Climbing Rangers for use by recreational non-guided climbers and skiers. Use these reports as a baseline but plan for changing conditions." Posts are signed by named rangers or "Lead Climbing Ranger". The park's own climbing page (nps.gov) says "For recent route conditions updates check out the Mount Rainier Climbing Blog" and links it.
- **Checked 2026-12-07, terms:** the blog has no terms page of its own. The NPS disclaimer: "Copyright law does not protect 'any work of the U.S. Government' where 'a work prepared by an officer or employee of the U.S. Government as part of that person's official duties' ... Thus, material created by the National Park Service and presented on this website, unless otherwise indicated, is generally considered in the public domain." That sentence speaks of nps.gov; the blog is on Blogger, so applying it here is a **Judgment** (rangers writing as part of their duties). Either way the use is the one already approved for Cliff Mass's Blogger feed.
- **Checked 2026-12-07, robots.txt:** `User-agent: *` disallows only `/search` and `/share-widget`; `Allow: /`. No AI agent named. The same file as Cliff Mass's blog.
- **Checked 2026-12-07, fetch:** the JSON feed answers HTTP 200, no login, no script needed. `sources.read_source` (kind `blog_feed`) reads it as it does Cliff Mass: title "Transition to winter wilderness at Mount Rainier", posted 2026-09-08, 2,669 characters of text, link under the prefix.
- **Checked, how often:** 25 posts in 2026 (April 1, May 6, June 7, July 3, August 5, September 2, January 1), 36 in 2025, all between April and September. Nothing has been posted since 2026-09-08, so in winter the note will carry an old date for months.
- **Checked, what the latest post is about:** the latest post is often not the Paradise side. Of 2026's 25 posts, by title and labels, 14 were about the Disappointment Cleaver, the Muir Snowfield or the Ingraham Direct; 9 about the Emmons-Winthrop and Liberty Ridge side, or aerial photos of many routes; 2 general (self-registration, the move to winter).
- **Checked, NWAC:** of the 60 latest posts read, three name NWAC (asking for avalanche reports to be sent to it, pointing to its observations, and saying when its daily forecasts end); none reproduces NWAC's forecast text.
- **Judgment:** the best Rainier source by far. I chose the blog's main feed over its "Disappointment Cleaver" label feed (`/feeds/posts/default/-/Disappointment%20Cleaver`, which works and returned the 2026-08-26 route update): the label feed would miss the general posts that matter most outside summer (the September "Transition to winter wilderness" post, about the DC and Camp Muir, is labeled only "Conditions"). The brief instead tells Claude to say so when a post is about another side.

Draft config entry:

```
key: rainier_climbing_rangers
source: Mount Rainier climbing rangers
who: National Park Service, Mount Rainier National Park
fetch_url: https://mountrainierclimbing.blogspot.com/feeds/posts/default?alt=json&max-results=1
link_prefix: https://mountrainierclimbing.blogspot.com/
kind: blog_feed
list: the paradise base's notes
max_chars: 700
window: null
```

Draft brief:

> The text is the latest post on the Mount Rainier climbing rangers' blog, from the National Park Service. In two to four sentences cover what matters to someone climbing or skiing from Paradise by the Muir Snowfield and the Disappointment Cleaver: conditions on the Muir Snowfield and at Camp Muir, the state of the route above (crevasses, ladders and fixed lines, icefall and rockfall), and any permit, registration or shelter changes it announces. If the post is about another route or another side of the mountain, say which in the first sentence and do not present it as conditions on the Paradise side. Do not repeat any avalanche danger rating. Do not copy its wording. `date` is the post date.

### 2. Mount Rainier National Park road status

- URL: `https://www.nps.gov/mora/planyourvisit/road-status.htm`
- **Checked 2026-12-07, terms:** the NPS disclaimer quoted above: "material created by the National Park Service and presented on this website, unless otherwise indicated, is generally considered in the public domain. It may be distributed or copied as permitted by applicable law. When material produced by the National Park Service ... are used, reproduced, or copied, a citation or acknowledgement of the National Park Service as the source is appreciated."
- **Checked 2026-12-07, robots.txt:** `User-agent: *` disallows `/ns/`, `/search/`, `/loader.cfm` and `/*loader.cfm*`; `bingbot` gets `Crawl-delay: 5`. No AI agent named; `/mora/` is not blocked.
- **Checked 2026-12-07, fetch:** plain HTML, HTTP 200, no login. The road table is in the served HTML (the map beside it is not, and is not needed). `page_text` gives 6,187 characters. The report opens "Road Status - Updated November 18, 2026 This report is updated when road status changes", gives the November 1 to May 1 tire chain rule for all vehicles, then a table: "Nisqually Entrance to Longmire OPEN", "Longmire to Paradise OPEN - Check Alerts for the current daily status of the Longmire gate ... Regular nightly closures of the gate at Longmire to Paradise are in effect for the winter season", the typical gate times (opens 9:00 am, uphill closes 3:00 pm, downhill 4:00 pm), then the other park roads, mostly closed for the season.
- **Checked, how often:** "This report is updated when road status changes." Internet Archive copies: "Updated January 12, 2026" (copies of 2026-02-09 and 2026-03-13), "Updated July 6, 2026" (2026-07-10), "Updated November 18, 2026" (live).
- **Checked, text window:** start `Road Status - Updated` (occurs once), ends `Mowich Lake Road` and `Paradise Valley Road`. Windows: 2,945 characters on the live page, 3,184 (2026-02-09 copy) and 2,450 (2026-07-10 copy), all under the 6,000 character cap, each holding the update date, the chain rule and the Paradise road line. The window includes the Carbon River, SR 123 and SR 410 lines, which come before Paradise in the table; the brief leaves them out.
- **Judgment:** worth having because the Paradise road is the base's access and its winter gate rules catch people out; but it changes rarely and does not carry the day's gate status, which is the fact a winter reader wants. The brief says so and points to the park's alerts by name rather than guessing.

Draft config entry:

```
key: rainier_road_status
source: Mount Rainier National Park road status
who: National Park Service
fetch_url / link_prefix: https://www.nps.gov/mora/planyourvisit/road-status.htm
kind: page
list: the paradise base's notes
max_chars: 400
window: start "Road Status - Updated", ends ("Mowich Lake Road", "Paradise Valley Road")
```

Draft brief:

> The page is Mount Rainier National Park's road status report. In one or two sentences give whether the road from Longmire to Paradise is open, any gate schedule or nightly closure it states, and any rule on tire chains. Leave out the other park roads. If it says the day's gate status is posted elsewhere, say the park posts it in its alerts. Do not copy its wording. `date` is the date after "Updated".

### 3. Cliff Mass Weather blog (existing source)

- **Checked 2026-12-07:** nothing new to check; its row and robots.txt reading (2026-12-03) stand.
- **Checked 2026-12-07:** of his latest 100 posts (2026-05-25 to 2026-12-05), read through the same feed, "Rainier" appears in 4; "St. Helens", "Hood" and "Adams" in none.
- **Judgment:** keep it for Rainier. Cliff Mass writes mostly about Washington, Seattle and Puget Sound, and Rainier is the mountain he names most, so somewhat more posts may take the "Local:" prefix here than for St. Helens. Fill the Mount Hood draft's template with: mountain "Mount Rainier", mountain_short "Mt Rainier", region "the central Washington Cascades".

> The text is the latest post on Cliff Mass's weather blog. In one sentence say what it is about. Begin with exactly "Local:" if it is about Mount Rainier or the central Washington Cascades, otherwise with exactly "Broader context, not a Mt Rainier forecast:". `date` is the post date.

## Notes for the config work

- Both new sources fit the existing kinds: the blog is `blog_feed` (the same reader as Cliff Mass; `notes.py` already prefixes a feed note with "Latest post:" and its title, whatever list it is in), the road report is `page` with a `TextWindow`. No new fetch code.
- A `blog_feed` source in a base's list, not the forecasters' list, has not been done before; the code takes any `note_for`, but the page's rendering of a feed note under a base is worth a look in the browser.
- Paradise has its own SNOTEL station (#679, plan 08), so no written source is needed for snow depth at the base.

## Calls made in this draft

- Recommended the main feed, not the "Disappointment Cleaver" label feed, for the rangers' blog (reason above). The other choice is one line in the config.
- Rated the blog "Yes" rather than "Yes, as for Cliff Mass": either reading of its copyright gives the same use.
- Left the daily Longmire gate status out rather than ask for an NPS API key (a key is an account: Peter's call, if wanted).
