# 05. Header readouts that fit the day

**Status:** Done
**Blocked by:** Nothing for stage A.
**Lands in:** `src/lib/` (the readout rules and their settings), `src/client/headerView.ts`, `pipeline/` (sky cover, if Peter wants the sun readout), `mockups/readouts/`, `e2e/`
**Last touched:** 2026-12-04, done: Peter approved the readouts as built (session 2026-12-04-02). Sun and avalanche danger were not built.

## Problem and approach

The header shows two big readouts. In winter they are the two sno-parks' depths; in climbing season, the Climbers Bivouac or the summit wind. Plan 04 moves Lone Butte to its own page, which frees one winter slot. Peter, on what fills it (Q-0007): new snow coming is right early in the season while it is still falling, but late season and summer need something else, so show whichever of several readouts matters most given the weather and the time of year. The page is for skiers, snowmobilers and climbers.

The approach: **the first slot is the season's anchor and stays put; the second shows the most pressing condition, picked by fixed rules.** A reader always finds the depth (winter) or the Bivouac or summit (climbing season) in the same place, and the slot beside it changes with the day. Each candidate readout is a rule over the refresh's data with its threshold in `settings.ts`, so the choice is a formula, never a judgment. The rules run in order of priority, and the first that fires takes the slot; when none fires, the season's quiet default does.

This is how a senior engineer would keep it sane: one pure function, `pickReadouts(conditions, season view)`, with a table of tests (this weather and this season give these two readouts), and the thresholds in one place where Peter can tune them.

### The candidates

What each needs, and whether the data is already there. Thresholds are first guesses for Peter to tune, not settled.

| Readout                             | Fires when (first guess)                                                            | For                         | Data                                                                                                                                                                                             |
| ----------------------------------- | ----------------------------------------------------------------------------------- | --------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------ |
| Rain on the snow at Marble Mountain | Middle forecast has rain, not snow, at the sno-park in the next 2 days              | Skiers, snowmobilers        | Have it (the 7-day's rain or snow per model)                                                                                                                                                     |
| High summit wind                    | Summit wind over about 40 mph in the next 24 hours                                  | Climbers, skiers going high | Have it                                                                                                                                                                                          |
| Big snow coming                     | Over about 8 in at the sno-park in the next 3 days                                  | Everyone                    | Have it                                                                                                                                                                                          |
| Fresh snow                          | The estimate rose by about 4 in or more in the last 2 days                          | Skiers, snowmobilers        | Have it (the estimate's series)                                                                                                                                                                  |
| Warm-up                             | Freezing level above the summit tomorrow, on snow (crust, wet snow, corn in spring) | Skiers, climbers            | Have it (freezing level by level)                                                                                                                                                                |
| Summit window                       | Tomorrow at the summit is dry, wind under about 20 mph                              | Climbers                    | Have it; with sky cover it can also say clear                                                                                                                                                    |
| Sun                                 | Sky mostly clear tomorrow                                                           | Everyone                    | **Not yet:** needs the NWS sky cover field added to the pipeline (an existing source, so no new terms)                                                                                           |
| Avalanche danger                    | Danger is considerable or higher                                                    | Everyone in winter          | **Blocked:** NWAC's terms forbid reading its site without written consent (ADR-0002). Needs the same permission as Q-0002, widened to the danger rating. Until then a plain link, never a number |
| Climbers Bivouac open or closed     | While it is news, as today                                                          | Climbers                    | Have it                                                                                                                                                                                          |
| Snow coming (quiet default, winter) | Nothing above fires                                                                 | Everyone                    | Have it                                                                                                                                                                                          |

Left for Peter to say if he wants them: road 83 plowing to the sno-park (no source found yet), and a cold snap for climbers.

### Proposed order

- **Winter:** rain on snow, avalanche danger (once allowed), high wind, big snow coming, fresh snow, warm-up, sun; default: snow coming.
- **Climbing season:** anchor is the Bivouac while it is news, otherwise the summit window or summit wind; second slot: high wind, rain or snow up high, warm-up, sun; default: summit wind.

Safety-relevant readouts (rain on snow, avalanche danger, high wind) come first, then the good news. A readout says its reason in a short line under the number, as the readouts do now ("Rain Thursday, not snow", "Gusts to 55 mph tomorrow").

## Decisions

1. **One anchor slot, one changing slot.** Proposed, as above. The other way, both slots changing, means a reader can't find the depth in the same place twice.
2. **Fixed rules in priority order, thresholds in `settings.ts`.** No scoring or weighting: a list a reader of the code can follow, and a test table that pins it.
3. **Sun needs a pipeline change; avalanche danger needs NWAC.** Both are optional: the rest ships without them. Whether to add sky cover is Peter's call (stage A shows what the sun readout would look like).

## Read first

- `src/lib/seasonView.ts` (`winterReadouts`, `climbingReadouts`, the `Readout` shape) and `src/client/headerView.ts`
- `src/lib/dataShapes.ts` (what the forecast and estimate data carry)
- ADR-0002 and Q-0002 (NWAC)

## Tasks

**A. What it would look like (must)**

- [x] A page in `mockups/readouts/` showing the header with each candidate in the second slot, on real numbers from a past refresh where one exists, at phone and desktop widths, with the proposed wording. Peter marks which to keep, their order, and the thresholds.

**B. The rules (must)**

- [x] `pickReadouts` in `src/lib/` with the kept candidates, their thresholds in `settings.ts`, and a table of tests: one row per readout firing, rows for two firing at once (priority decides), and the defaults. Proved by src/lib/readouts.test.ts (built with the proposed set; Peter's marks may trim it).
- [x] The header uses it; plan 04's interim second readout (new snow coming) is replaced. Proved by e2e/page.spec.ts.
- [x] Browser tests: fixtures for a rainy, a windy and a quiet forecast each show the expected readout. Proved by e2e/page.spec.ts (the saved run is the rainy one).

**C. Optional, each on Peter's word**

- [ ] Sky cover from the NWS gridpoint forecast in the pipeline, with a test, and the sun readout.
- [ ] Avalanche danger, only after NWAC agrees in writing (Q-0002).

## Done when

- [x] The winter header shows Marble Mountain's depth and the most pressing condition, and the climbing-season header the Bivouac or summit and the most pressing condition, by rules with tests.
- [x] `npm run verify` and `npx playwright test` pass.

## Left out on purpose

- More than two readouts.
- Different readouts for skiers, snowmobilers and climbers chosen by the reader: one header serves them all, by priority.
- Any readout the page can't back with fetched data and a fixed rule.
- "Not enough snow to ride" for snowmobilers (Peter, 2026-12-04: a judgment call the estimate isn't reliable enough to make).

## Log

- 2026-12-04: Written from Peter's answer to Q-0007. Nothing built.
- 2026-12-04: Peter dropped the snowmobile readout (a judgment call the data can't back) and said to do plans 03 to 05.
- 2026-12-04: Built `src/lib/readouts.ts` with the proposed rules and `READOUT_RULE` thresholds, minus the snowmobile one. Climbing season keeps today's pairs as defaults (Bivouac and summit wind; summit wind and freezing level) and adds new snow or rain up top, a warm-up and a calm dry day. Stage A's page is `mockups/readouts/index.html` (the real header with each readout put in). Sun and avalanche danger are not built.
- 2026-12-04: Peter: "those readouts work." Kept the set, order and thresholds as built; the mockups page is deleted (it is in git history). Done. Sun (needs NWS sky cover) and avalanche danger (needs NWAC's consent, Q-0002) stay unbuilt.
