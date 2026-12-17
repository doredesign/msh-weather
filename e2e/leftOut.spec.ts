// Plan 11 in a real browser: fields the refresh can leave out or null, as the
// data contract names them (src/lib/dataContract.ts). Each one stopped the
// whole page with "Couldn't load this run's data", or put "null" in front of a
// reader (R-0006). Served from the old page's saved files, split into parts,
// with the field taken out or nulled, as the refresh writes it. A part the
// refresh could not produce at all is parts.spec.ts's.

import { expect, type Page, test } from "@playwright/test";

import { ESTIMATE_WAY } from "../src/lib/reportSettings";
import { PARK } from "../src/lib/settings";
import { VERDICT } from "../src/lib/verdict";
import { type PartChanges, serveReferenceData } from "./referenceData";

const SAVED_DATA_PAGE = "/?today=2026-12-02";
const LOAD_FAILED = "Couldn't load this run's data";

async function openPage(page: Page, changes: PartChanges) {
  await serveReferenceData(page, changes);
  await page.goto(SAVED_DATA_PAGE);
  // The data has loaded once the header has its readouts.
  await expect(page.getByRole("banner")).toContainText(/Not enough|No data/);
  await expect(page.getByText(LOAD_FAILED)).toHaveCount(0);
}

// forecast.py leaves `afd` out when the NWS discussion cannot be fetched, and
// the forecast part writes it as null.
test("with no forecast discussion, the page loads and says it could not be fetched", async ({
  page,
}) => {
  await openPage(page, { forecast: (forecast) => ({ ...forecast, afd: null }) });
  const section = page.locator("#sec-fx");
  await expect(section).toContainText(
    "Couldn't fetch the forecast discussion with this refresh. The next refresh tries again.",
  );
  await expect(section.getByText("The full Cascades discussion")).toBeHidden();
  await expect(section).toContainText("Northwest Avalanche Center");
});

// With no current reading at the stations behind the formula, update.py
// writes now, err and method as null; the chart's words said "give or take
// null in" and the chip "± null in".
test("with no station reading, the page says why there is no estimate and shows no null", async ({
  page,
}) => {
  await openPage(page, {
    estimate: (data) => ({
      ...data,
      parks: {
        ...data.parks,
        [PARK.MARBLE]: {
          ...data.parks[PARK.MARBLE],
          now: null,
          err: null,
          method: null,
          verdict: VERDICT.UNKNOWN,
          basis: { way: ESTIMATE_WAY.FORMULA, formula_in: null, stations: [], reports: [] },
        },
      },
    }),
  });
  await expect(page.getByRole("region", { name: "Snow depth this season" })).toContainText(
    "No estimate at Marble Mountain Sno-Park now: the SNOTEL stations it is worked out from have no recent reading.",
  );
  await expect(page.getByRole("button", { name: /^Give or take/ })).toHaveCount(0);
  await expect(page.locator("body")).not.toContainText("null");
});
