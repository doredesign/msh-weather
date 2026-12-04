# src/lib

The pure core: it computes over what it is handed and reaches for no browser, no Astro, no network, no clock (`docs/Architecture.md`). Every number the page shows is worked out here, from this run's JSON, by the old page's rules (`reference/artifact-2026-12-02/index.html`).

| File                                | Holds                                                                                                                                                              |
| ----------------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------ |
| `settings.ts`                       | The one home of every setting: data paths, sno-parks and stations, thresholds, the Bivouac rule (`BIVOUAC_NEWS_DAYS`, `?today=`), links and credit wording         |
| `dataShapes.ts`                     | The JSON shapes, and `toPageData`, the check at the fetch boundary                                                                                                 |
| `format.ts`                         | Numbers, calendar dates (UTC) and moments (Pacific time)                                                                                                           |
| `climo.ts`                          | Past seasons: day of season, per-season values, percentiles                                                                                                        |
| `verdict.ts`                        | Verdict names; the pipeline decides the verdict                                                                                                                    |
| `sevenDay.ts`                       | Day cards, the 7-day snow total (the old page's formula: NWS snow summed) and the per-model table                                                                  |
| `mountain.ts`                       | Levels, the season's base, the next 24 hours, per-model rain and snow                                                                                              |
| `bivouac.ts`                        | The Forest Service status and whether it is still news                                                                                                             |
| `seasonView.ts`                     | Winter and climbing-season order, the link fragments, the sno-park and snow-coming readouts                                                                        |
| `readouts.ts`                       | The main page's two header readouts: the season's anchor and the most pressing condition, by fixed rules in priority order (plan 05; thresholds in `READOUT_RULE`) |
| `sunAndClock.ts`                    | Sunrise and sunset, Pacific wall-clock times                                                                                                                       |
| `svgNode.ts`                        | Charts as plain data; `src/client/dom.ts` turns them into SVG                                                                                                      |
| `dataRoute.ts`                      | The Worker's logic (`src/worker.ts` is only its entry): the refresh's published files under `/data/` from the R2 bucket, everything else to the static assets      |
| `satelliteView.ts`                  | The header's satellite view: the check of `satellite.json`, the line saying which passes the image is from, and its Copernicus credit                              |
| `chartColors.ts`                    | Chart colors as the theme's CSS variables                                                                                                                          |
| `seasonSource.ts`                   | What the snow depth chart shows: the sno-park's estimate or one SNOTEL station (the "Show" picker)                                                                 |
| `seasonLayout.ts`, `seasonChart.ts` | Snow depth this season: its lines, the last 6 weeks or whole season layout, and the drawing                                                                        |
| `seasonTip.ts`                      | The snow depth chart's readout for one day                                                                                                                         |
| `pastChart.ts`                      | This date in past seasons, with a readout on each row                                                                                                              |
| `calibrationChart.ts`               | How the estimate works: each Forest Service report against the estimate                                                                                            |
| `chartTip.ts`                       | What a chart readout says, as data, and the marks a snow chart draws for it                                                                                        |
| `meteogram*.ts`                     | The old page's mountain chart: frame, panels, snow strip, readouts                                                                                                 |
| `skyline.ts`, `mshSkyline.json`     | The USGS skyline and the elevation picker's drawing                                                                                                                |
| `icons.ts`                          | Weather icons and tab icons as data                                                                                                                                |
| `pageText.ts`                       | The sentences and rows around the charts                                                                                                                           |
| `testing/`                          | Small hand-built fixtures for the tests (never the reference files)                                                                                                |

`mshSkyline.json` is generated: `python3 -I scripts/msh-skyline.py <out.js> --json src/lib/mshSkyline.json`. Tests sit beside each file and run with `npm test`.
