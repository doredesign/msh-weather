# Plans

One file per piece of work, numbered. Plans are sequencing, not design: the record in `docs/hub/` is authoritative, and a plan's result is written back to it.

| Plan                                  | What it delivers                                                                                                                                                                                                                             | Hours         | Status      |
| ------------------------------------- | -------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | ------------- | ----------- |
| [01](01-refresh-on-github-actions.md) | The page moves off the Claude artifact: the pipeline runs twice a day on GitHub Actions, the page is rebuilt in Astro and Tailwind and served by a Cloudflare Worker at msh-weather.nodecreek.com                                            | not estimated | Done        |
| [02](02-satellite-snow-view.md)       | The mountain as it looks lately: recent satellite images, cloud masked out, rendered over the real terrain from the header's viewpoint                                                                                                       | not estimated | In progress |
| [03](03-turn-the-mountain.md)         | The header's satellite view in 3D: turn it, zoom in, and switch on the climbing routes, the Loowit Trail, the roads and major trails, without trapping a phone's scroll                                                                      | not estimated | Done        |
| [04](04-lone-butte-side-page.md)      | Lone Butte moves to a page of its own, and the main page becomes Marble Mountain's                                                                                                                                                           | not estimated | Done        |
| [05](05-readouts-that-fit-the-day.md) | The header's second readout changes with the weather and the time of year: rain on snow, wind, fresh or coming snow, warm-up, sun and others, picked by fixed rules                                                                          | not estimated | Done        |
| [06](06-state-in-r2.md)               | The pipeline's state moves from git to the R2 bucket, and a Cloudflare Cron Trigger starts each refresh instead of GitHub's schedule                                                                                                         | not estimated | Done        |
| [07](07-share-image.md)               | A share image: a link to the site shows a still of the 3D mountain as it looks lately, with the day's estimate, made by each refresh                                                                                                         | not estimated | In progress |
| [08](08-more-mountains.md)            | Rainier, Hood, Adams, Shasta and others, done the same way: Mount St. Helens moves into a config, a setup script drafts each new mountain from its summit, and a short checklist covers what needs reading and judgment                      | not estimated | In progress |
| [09](09-reported-depths.md)           | Snow depths people report at the sno-parks (Forest Service, Mount St. Helens Institute) are read each refresh and used when recent and the snow has not changed much since, and an info mark beside the estimate shows how it was worked out | not estimated | Done        |
| [10](10-learning-from-misses.md)      | A scorecard of how far off the estimate, the carry forward and the 7-day projection were, each refresh, with rules for messy data and for when the math may be retuned                                                                       | not estimated | Not started |

Order: 01 is the whole of the first release. Its first steps wait on two answers from Peter: the look (`mockups/look-3/`) and how each refresh's data reaches the Worker (`docs/hub/questions/`). 02 starts with a test on this Mac that needs nothing from 01; putting it on the page waits on 01's refresh job. 03 builds on 02's still view in the header; its prototype (stage A) needs nothing else. 04 is independent of 02 and 03. 05 replaces 04's interim second readout; either can land first. 07 builds on 03's 3D view and 01's refresh job; its mockups need neither to be deployed. 08's stages B and C (St. Helens as a config, the setup script) can start now; its first new mountain waits on 01's refresh job running and the new domain. 09 needs nothing else; its pipeline stage edits `update.py`, so it goes before or after 08's refactor of that file, not alongside it. 09's stage A (the estimate log) goes first, since a refresh not logged is lost. 10 reads that log: its scorecard can be built on a week of it, and a retune waits for the amounts of data 10 sets.

Cut first if it has to shrink: Astro pass 2 (numbers baked in at build time) and self-hosted fonts, both already marked optional in 01.

`drafts/` holds working drafts that are not plans (for example a proposed playbook section). They are never ticked or estimated.

## Rules

- **Tick a box only after `npm run verify` passes** with the change in the tree. A tick carries its evidence: `- [x] Task. Proved by src/....test.ts.`
- **Never weaken a task so it can be ticked.** If a task is wrong, strike it through and say why underneath.
- **Status is derived:** Not started until the first tick, In progress after, Blocked with the Blocked by line saying what, Done only when every Done when box is ticked.
- **Append to a plan's Log,** never rewrite earlier lines. Don't tick a box in a plan you did not work on.
- Deploys and git are Peter's; a session prepares the change and prints the command.
