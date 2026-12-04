# Where the satellite view goes: brief

Plan 02, decision 3. Peter saw the stage A test (`../satellite-test/index.html`) on 2026-12-03 and wants the satellite view on the page. This round decides only where it sits. The look is settled (ADR-0006), so every variant is `../look-3/1-two-numbers.html` with the image placed somewhere, built by `build.mjs` (`node mockups/satellite-view/build.mjs`).

Every variant shows the stage A render (`../satellite-test/render.png`), the age line in plain words, and the credit "Contains modified Copernicus Sentinel data 2026. Elevation: U.S. Geological Survey 3DEP." The footer's data line gains the Sentinel credit in all of them.

| #   | Variant                 | Where                                                                                         |
| --- | ----------------------- | --------------------------------------------------------------------------------------------- |
| 1   | Header photo            | Replaces the drawn mountain in the header; age line and credit just under it                  |
| 2   | Header switch           | The header keeps the drawing; a Satellite view button swaps in the photo (`?photo` starts on) |
| 3   | Own section             | A Satellite view section after snow depth this season, with its own phone tab                 |
| 4   | In the elevation picker | Weather on the mountain's level markers drawn on the photo instead of the plain drawing       |
| 5   | In snow depth           | The photo opens the snow depth section, above the season chart                                |

The bottom of each placement fades into the page, which also hides the render's dark foreground and its stray gray column (a known stage A flaw the pipeline still has to fix).
