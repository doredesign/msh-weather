# src/lib

The pure core: it computes over what it is handed and reaches for no browser, no Astro, no network, no clock (`docs/Architecture.md`). Every number the page shows is worked out here, from this run's JSON, by the old page's rules (`reference/artifact-2026-12-02/index.html`).

| File                             | Holds                                                                                                                                                      |
| -------------------------------- | ---------------------------------------------------------------------------------------------------------------------------------------------------------- |
| `settings.ts`                    | The one home of every setting: data paths, sno-parks and stations, thresholds, the Bivouac rule (`BIVOUAC_NEWS_DAYS`, `?today=`), links and credit wording |
| `dataShapes.ts`                  | The JSON shapes, and `toPageData`, the check at the fetch boundary                                                                                         |
| `format.ts`                      | Numbers, calendar dates (UTC) and moments (Pacific time)                                                                                                   |
| `climo.ts`                       | Past seasons: day of season, per-season values, percentiles                                                                                                |
| `verdict.ts`                     | Verdict names; the pipeline decides the verdict                                                                                                            |
| `sevenDay.ts`                    | Day cards, the 7-day snow total (the old page's formula: NWS snow summed) and the per-model table                                                          |
| `mountain.ts`                    | Levels, the season's base, the next 24 hours, per-model rain and snow                                                                                      |
| `bivouac.ts`                     | The Forest Service status and whether it is still news                                                                                                     |
| `seasonView.ts`                  | Winter and climbing-season order, the link fragment, header readouts                                                                                       |
| `sunAndClock.ts`                 | Sunrise and sunset, Pacific wall-clock times                                                                                                               |
| `svgNode.ts`                     | Charts as plain data; `src/client/dom.ts` turns them into SVG                                                                                              |
| `chartColors.ts`                 | Chart colors as the theme's CSS variables                                                                                                                  |
| `seasonChart.ts`, `pastChart.ts` | Snow depth this season; this date in past seasons                                                                                                          |
| `meteogram*.ts`                  | The old page's mountain chart: frame, panels, snow strip, readouts                                                                                         |
| `skyline.ts`, `mshSkyline.json`  | The USGS skyline and the elevation picker's drawing                                                                                                        |
| `icons.ts`                       | Weather icons and tab icons as data                                                                                                                        |
| `pageText.ts`                    | The sentences and rows around the charts                                                                                                                   |
| `testing/`                       | Small hand-built fixtures for the tests (never the reference files)                                                                                        |

`mshSkyline.json` is generated: `python3 -I scripts/msh-skyline.py <out.js> --json src/lib/mshSkyline.json`. Tests sit beside each file and run with `npm test`.
