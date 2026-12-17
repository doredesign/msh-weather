// Plan 11, stage E, in a real browser: the page reads each part on its own, so
// one part it cannot parse (data newer than the page, decision 6) or cannot
// fetch shows a short line in its own sections, and the rest of the page
// draws. Before, one bad field anywhere stopped the whole page with
// "Couldn't load this run's data" (R-0006).

import { expect, test } from "@playwright/test";

import { PART, PART_FILE } from "../src/lib/dataParts";
import { servePartMissing, serveReferenceData } from "./referenceData";

const SAVED_DATA_PAGE = "/?today=2026-12-02";
const LONE_BUTTE_PAGE = "/lone-butte/?today=2026-12-02";
const LOAD_FAILED = "Couldn't load this run's data";
const NEWER = "This section's data is newer than this page. Reload the page to see it.";
const MISSING = "Couldn't load this section's data. Try reloading the page.";
// A value no version of the contract this page knows allows.
const UNREADABLE_RUNS = "every model";

test.describe("with the forecast part unreadable and the notes part missing", () => {
  test.beforeEach(async ({ page }) => {
    await serveReferenceData(page, {
      forecast: (forecast) => ({ ...forecast, runs: UNREADABLE_RUNS }),
    });
    await servePartMissing(page, PART_FILE[PART.NOTES]);
    await page.goto(SAVED_DATA_PAGE);
  });

  test("the header still shows Marble Mountain's depth", async ({ page }) => {
    const header = page.getByRole("banner");
    await expect(header).toContainText("Marble Mountain2inNot enough");
    await expect(page.getByText(LOAD_FAILED)).toHaveCount(0);
  });

  test("the forecast's sections say the data is newer than the page", async ({ page }) => {
    const mountain = page.getByRole("region", { name: "Weather on the mountain" });
    await expect(mountain).toContainText(NEWER);
    await expect(mountain.getByRole("group", { name: "Choose an elevation" })).toBeHidden();
    const sevenDay = page.getByRole("region", { name: "7-day forecast at Marble Mountain" });
    await expect(sevenDay).toContainText(NEWER);
  });

  test("the notes' sections say they could not be loaded", async ({ page }) => {
    const forecasters = page.getByRole("region", { name: "What forecasters are saying" });
    await expect(forecasters).toContainText(MISSING);
    // The discussion is the forecast's, which is the newer data here.
    await expect(forecasters).toContainText(NEWER);
    await expect(forecasters).toContainText("Northwest Avalanche Center");
    await expect(page.getByRole("region", { name: "Latest reports" })).toContainText(MISSING);
  });

  test("the snow depth still draws from the estimate", async ({ page }) => {
    const depth = page.getByRole("region", { name: "Snow depth this season" });
    await expect(depth).toContainText("Estimated depth at Marble Mountain Sno-Park now");
    await expect(depth.locator("#season svg").first()).toBeVisible();
  });
});

test("on Lone Butte's page, a missing forecast leaves the depth, the chart and the reports", async ({
  page,
}) => {
  await serveReferenceData(page);
  await servePartMissing(page, PART_FILE[PART.FORECAST]);
  await page.goto(LONE_BUTTE_PAGE);
  await expect(page.getByRole("banner")).toContainText("Lone Butte1inNot enough");
  await expect(page.getByRole("banner")).not.toContainText("Snow coming");
  await expect(page.getByRole("region", { name: /^7-day forecast/ })).toContainText(MISSING);
  const depth = page.getByRole("region", { name: "Snow depth this season" });
  await expect(depth).toContainText("Estimated depth at Lone Butte Sno-Park now");
  await expect(page.getByRole("region", { name: "Latest reports" })).not.toContainText(MISSING);
  await expect(page.getByText(LOAD_FAILED)).toHaveCount(0);
});

test("an unreadable estimate shows its line in the header and its sections", async ({ page }) => {
  await serveReferenceData(page, { estimate: (estimate) => ({ ...estimate, parks: [] }) });
  await page.goto(SAVED_DATA_PAGE);
  await expect(page.getByRole("banner")).toContainText(NEWER);
  await expect(page.getByRole("region", { name: "Snow depth this season" })).toContainText(NEWER);
  // The mountain is the forecast's alone, so it draws.
  const mountain = page.getByRole("region", { name: "Weather on the mountain" });
  await expect(mountain.getByRole("group", { name: "Choose an elevation" })).toBeVisible();
  await expect(page.getByText(LOAD_FAILED)).toHaveCount(0);
});
