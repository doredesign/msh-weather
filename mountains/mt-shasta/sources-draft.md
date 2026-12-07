# Mount Shasta: written sources (draft)

Drafted 2026-12-07 for plan 08 ("Written sources to summarize ... Peter approves"). Nothing here is approved yet: no code may fetch these until Peter approves each row and it is copied into `docs/Data-sources.md`. Every page, terms page and robots.txt below was fetched on 2026-12-07 with the User-Agent `msh-weather (+https://msh-weather.nodecreek.com)`, and each text window was tested with the pipeline's own `scrape.page_text` and the window cut in `sources.py` on the fetched HTML. This is a reading of published terms, not legal advice.

Base: Bunny Flat (the `bunnyflat` level in `setup.json`). Route: Avalanche Gulch, by Horse Camp, Helen Lake and the Red Banks.

## Ranked

1. **Shasta-Trinity National Forest, Mt. Shasta Recreation Report** (Forest Service, on the forest's current conditions page). Whether the Everitt Memorial Highway is open to Bunny Flat, which trailheads are open, closures. Updated every few weeks to months. May we: yes.
2. **Mount Shasta Avalanche Center** (avalanche forecast, and its "General Conditions & Climbing Information" posts, written by the Forest Service's forecasters who are also the mountain's climbing rangers). Link only. Its terms of use forbid scraping and copying and license the site for personal, non-commercial use only (quoted below). This is the best source for the climb; using it needs MSAC's written permission.
3. **Cliff Mass Weather blog:** not for Shasta (below).

So Shasta gets one summarized note, at the base, and none in the forecasters' list.

### Left out, and why

| Candidate                                                                                | Why not                                                                                                                                                                                                                                                                                                                                                                                                  |
| ---------------------------------------------------------------------------------------- | -------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| Mount Shasta Avalanche Center: avalanche forecast, climbing posts, observations          | Link only. Terms of use (last updated October 29, 2026) forbid "data mining, robots, or similar data gathering or extraction methods designed to scrape or extract data from our Services" and copying "all or portions of our Services, except as expressly permitted by us", and grant a license only "for your own personal, non-commercial use". The same footing as NWAC (ADR-0002). Details below. |
| Cliff Mass Weather blog                                                                  | Checked 2026-12-07: of his last 100 posts (2026-05-25 to 2026-12-05), 1 mentions Shasta; 17 mention California, 31 Oregon. Nearly every note would be "Broader context, not a Mt Shasta forecast", which tells a Shasta reader little.                                                                                                                                                                   |
| NWS Medford "Forecast for Mount Shasta Recreational Area" (product REC, api.weather.gov) | Checked 2026-12-07: issued daily, public domain, already covered by the api.weather.gov row. Left out of the notes because it is a numeric forecast (temperatures and wind at 6,000, 10,000 and 14,000 ft, snow levels): a Claude summary would restate forecast numbers, which the page's rule keeps to formulas over fetched data. A plain link to it would be fine.                                   |
| Mt. Shasta Wilderness page (Forest Service)                                              | Fetched 2026-12-07: fixed text on permits, the Summit Pass, rules and directions. For conditions it says "please visit the Mount Shasta Avalanche Center".                                                                                                                                                                                                                                               |
| Shasta Mountain Guides, SWS Mountain Guides                                              | Checked 2026-12-07: robots.txt on both allows all but WordPress admin paths; neither home page links a conditions page, and SWS's posts sitemap lists none. Terms unread. Not checked further.                                                                                                                                                                                                           |
| Mt. Shasta Ski Park snow report                                                          | Not checked: the ski area is on the mountain's south flank, not at Bunny Flat, and is not on the climbers' road.                                                                                                                                                                                                                                                                                         |
| SummitPost, Mountaineers trip reports                                                    | Not checked again: the Mount Hood draft (2026-12-04) found SummitPost's robots.txt blocks ClaudeBot and anthropic-ai; trip reports are irregular.                                                                                                                                                                                                                                                        |

## Draft rows for docs/Data-sources.md

| Source                                                                                        | How we use it                                                                              | May we?       | What it requires                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                            | Evidence                                                                                                                                                                                                         |
| --------------------------------------------------------------------------------------------- | ------------------------------------------------------------------------------------------ | ------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | ---------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| Shasta-Trinity National Forest, Mt. Shasta Recreation Report                                  | Fetch, summarize the road and trailhead status in our own words with a link (Mount Shasta) | Yes           | Forest Service disclaimer: "Information presented on the Forest Service website is considered public information and may be distributed or copied. Use of appropriate byline/photo/image credits is requested." Credit USDA Forest Service, Shasta-Trinity National Forest. robots.txt does not block `/r05/`.                                                                                                                                                                                                                                                                              | [current conditions](https://www.fs.usda.gov/r05/shasta-trinity/conditions), [disclaimers](https://www.fs.usda.gov/about-agency/disclaimers-important-notices), [robots.txt](https://www.fs.usda.gov/robots.txt) |
| **Mount Shasta Avalanche Center** (forecasts, climbing posts, observations, weather stations) | **Link only.** Never fetched or summarized, unless MSAC gives written permission           | No, link only | Terms of use: no "data mining, robots, or similar data gathering or extraction methods designed to scrape or extract data from our Services"; no copying or displaying "all or portions of our Services, except as expressly permitted by us"; the license is "for your own personal, non-commercial use"; "Any use of the Services other than as specifically authorized herein, without our prior written permission, is strictly prohibited." robots.txt allows everything; the terms decide. Run by the Forest Service with the Friends of the Mt Shasta Avalanche Center, a nonprofit. | [terms of use](https://www.shastaavalanche.org/termsofuse), [about us](https://www.shastaavalanche.org/about/about-us), [robots.txt](https://www.shastaavalanche.org/robots.txt)                                 |

For "How the pipeline reads the written sources", a draft line:

- **Shasta-Trinity Mt. Shasta Recreation Report:** only the report, from "Mt. Shasta Recreation Report" to the first of "Developed Camping" or "Climbing For the full report", is sent to Claude. The rest of the page (the whole forest's other districts, about 36,000 characters) is not.

And under "Changes from the old page" or ADR-0002's consequences: the Mount Shasta Avalanche Center is linked, not fetched or summarized, on the same terms as NWAC.

## Each source in detail

Facts checked are marked **Checked**; my judgment is marked **Judgment**.

### 1. Shasta-Trinity National Forest, Mt. Shasta Recreation Report

- URL: `https://www.fs.usda.gov/r05/shasta-trinity/conditions`
- **Checked 2026-12-07, terms:** the fs.usda.gov disclaimer, quoted in the row.
- **Checked 2026-12-07, robots.txt:** `User-agent: *` disallows admin, login, search, contact, `/node` and similar paths; agents named are Googlebot, Bingbot, Slurp, DuckDuckBot and SiteimproveBot, no AI agent; `/r05/` is not blocked.
- **Checked 2026-12-07, fetch:** plain HTML, HTTP 200, no login, no script needed. `page_text` gives 38,033 characters for the whole forest ("Last updated December 3, 2026"). The Mount Shasta part reads "Mt. Shasta Recreation Report Updated 11/16/2026", then ANNOUNCEMENTS (campgrounds closed for winter; "Road closure gates are in place on Everitt Memorial Hwy and McCloud River Loop Road"), Road Conditions ("Everitt Memorial Highway: (A10): Closed at Bunny Flat", and nine other roads), a debris flow warning, then "Hiking Mount Shasta Wilderness Trailheads Bunny Flat: OPEN. Sand Flat: Open. Old Ski Bowl: Closed. Clear Creek: Closed. Brewer Creek: Closed. North Gate: Closed", other trailheads, then campgrounds and a Climbing section that points to shastaavalanche.org and gives permit prices.
- **Checked, how often:** Internet Archive copies of 2026-01-14 and 2026-04-08 both show "Recreation Report Updated 12/30/2025"; the live page shows 11/16/2026. So the report can go months without an update, including the spring climbing season. The archive's 2025 copies are of an older page layout and do not contain the report.
- **Checked, text window:** start `Mt. Shasta Recreation Report` (occurs once), ends `Developed Camping` and `Climbing For the full report`. Windows: 2,239 characters live, 1,783 on both 2026 copies, all under the 6,000 character cap, each from the update date through the trailheads.
- **Judgment:** the one source we may use that says whether a reader can drive to Bunny Flat, which is what matters at the base. It says nothing about the climb itself; that is MSAC's, and link only. The report is forest staff's, not the climbing rangers'; the brief keeps to roads and trailheads and asks for no snow or route claims.

Draft config entry:

```
key: shasta_recreation_report
source: Shasta-Trinity National Forest
who: USDA Forest Service, Mt. Shasta Ranger District
fetch_url / link_prefix: https://www.fs.usda.gov/r05/shasta-trinity/conditions
kind: page
list: the bunnyflat base's notes
max_chars: 400
window: start "Mt. Shasta Recreation Report", ends ("Developed Camping", "Climbing For the full report")
```

Draft brief:

> The page is the Shasta-Trinity National Forest's Mt. Shasta recreation report. In one or two sentences give whether the Everitt Memorial Highway is open to Bunny Flat and where it is closed, whether the Bunny Flat trailhead and the other Mount Shasta Wilderness trailheads are open, and any closure or warning it names for the south side of the mountain. Leave out campgrounds, Christmas tree and mushroom permits, and roads elsewhere in the forest. Do not copy its wording. `date` is the date after "Updated".

The `who` above names the Mt. Shasta Ranger District as a guess at the author: the page does not say which district writes the report. Use "USDA Forest Service" alone if Peter prefers only what the page states.

### 2. Mount Shasta Avalanche Center (link only)

- URLs: home `https://www.shastaavalanche.org/`, avalanche forecast `https://www.shastaavalanche.org/forecasts/avalanche/mount-shasta`, climbing forecast list `https://www.shastaavalanche.org/forecasts/climbing-forecast`.
- **Checked 2026-12-07, who runs it:** its About Us page: "The Mt Shasta Avalanche Center operates as a private-public partnership between the US Forest Service and a 501(c)(3) not for profit organization known as the Friends of the Mt Shasta Avalanche Center." The Shasta/McCloud Ranger District "houses and runs the avalanche forecasting operations"; "Forecasters also function as climbing rangers on Mt Shasta". The Forest Service's own pages send readers there for climbing conditions.
- **Checked 2026-12-07, terms:** "MSAC Terms of Use, Last Updated: October 29th, 2026". Section 4 (Prohibited Conduct): "You will not: ... Copy, reproduce, distribute, publicly perform, or publicly display all or portions of our Services, except as expressly permitted by us or our licensors; ... Use any data mining, robots, or similar data gathering or extraction methods designed to scrape or extract data from our Services; Develop or use any applications that interact with our Services without our prior written consent". Section 5 (Ownership; Limited License): "you are hereby granted a limited, nonexclusive, nontransferable, non-sublicensable, revocable license to access and use our Services for your own personal, non-commercial use ... Any use of the Services other than as specifically authorized herein, without our prior written permission, is strictly prohibited". The site footer: "All Content © 2026 Mount Shasta Avalanche Center".
- **Checked, a detail of the terms:** several passages say "NWAC" where they mean MSAC (the risk disclaimer: "NWAC EXPLICITLY DISCLAIMS ..."), and the privacy link in the terms points to `msac.us`. The terms appear to be adapted from NWAC's. The clauses quoted above name MSAC or "our Services" and are not affected.
- **Checked 2026-12-07, robots.txt:** `User-agent: *`, `Allow: /`, and `Disallow: /admin,/admin/` (one malformed line). No AI agent named. robots.txt does not block us; the terms do.
- **Checked 2026-12-07, fetch:** a Next.js site. The home page and the climbing forecast list show "Loading posts" in the served HTML (the list is loaded by script). Single posts are in the served HTML: the general conditions post (its address under `/blog/` still carries the date 09-07-26, from the sitemap) gave 13,072 characters titled "12-02-26 General Conditions & Climbing Information" (the post is updated in place; the sitemap's lastmod is 2026-12-03), and it says "The Everitt Memorial Highway (EMH) is open to Bunny Flat" and that daily avalanche forecasts have begun. Fetching it for this check is the reading a person does; no code would.
- **Judgment:** the best source for the climb by far, and written by Forest Service rangers, which makes it tempting to call it public domain. But the site's terms are a contract for using the site, separate from copyright, and they say no robots and personal, non-commercial use only. Default to link only, as for NWAC. Note that on 2026-12-07 MSAC's post says the highway is open to Bunny Flat, while the Forest Service report (dated 11/16) says closed at Bunny Flat: both can be true (open to the trailhead, gated above it), and the brief for source 1 asks only what the report states.

## Cliff Mass Weather blog: not for Shasta

- **Checked 2026-12-07:** the latest 100 posts (2026-05-25 to 2026-12-05) through the same feed the pipeline reads: "Shasta" appears in 1, "California" in 17, "Oregon" in 31, "Rainier" in 4.
- **Judgment:** leave it out. Shasta is outside the region he writes about, so the note would almost always be "Broader context", and Shasta's forecasters list would carry only the Medford forecast discussion, which already covers it.

## Notes for the config work

- The recreation report fits `kind: page` and the existing `TextWindow`; no new fetch code.
- **Plan 08's snow section:** plan 08 says "Shasta's stations near Bunny Flat are the Mount Shasta Avalanche Center's, whose terms are not yet read". They are now read: the same terms cover "our Services" as a whole, so reading MSAC's weather stations by code is also outside them, unless the data is published elsewhere under other terms (not checked) or MSAC agrees in writing. This bears on Q-0013 for Bunny Flat.
- With MSAC link only and Cliff Mass out, Shasta's notes are one source. The page will look thinner than St. Helens' until MSAC agrees.

## Calls made in this draft

- MSAC: link only, for the forecast, the climbing posts, observations and weather stations (its terms; the brief's default).
- Cliff Mass: not used for Shasta (the counts above). The other choice is to use it with "Broader context" nearly always.
- NWS Medford's Mount Shasta recreational forecast: left out of the notes (numbers), offered as a plain link.
- The recreation report's window ends before campgrounds and the Climbing section (which only points to MSAC and lists permit prices).
