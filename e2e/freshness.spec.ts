// Plan 11, stage F, in a real browser (layout 4, "with the satellite line"):
// with every part fresh the page shows the one line it always has and no
// stamps; a part the refresh held back shows its stamp in its sections and is
// named in the header line and the words atop the sections; and it all goes
// once the part is fresh again. The saved files were made Dec 2, 2:56 PM.

import { expect, type Page, test } from "@playwright/test";

import { PART_FIELD } from "../src/lib/dataParts";
import { serveReferenceData } from "./referenceData";

const SAVED_DATA_PAGE = "/?today=2026-12-02";
const LONE_BUTTE_PAGE = "/lone-butte/?today=2026-12-02";
// Dec 1, 3:08 PM and 5:07 AM Pacific: a day before the saved files.
const FORECAST_BEFORE = "2026-12-01T23:08:00Z";
const NOTES_BEFORE = "2026-12-01T13:07:00Z";
// Nov 28: more than two days before, when the forecast is hidden.
const FORECAST_LONG_BEFORE = "2026-11-28T23:08:00Z";
// Browsers put a plain or a narrow space before AM and PM, and WebKit may say "at".
// The saved files are years old to the clock, so the line also says "(more than a day old)".
const SAVED_REFRESH = String.raw`Refreshed Dec 2(,| at)\s2:56\sPM( \(more than a day old\))?`;
const FORECAST_TIME = /Dec 1(,| at)\s3:08\sPM/;
const STAMP = /^Not updated since/;

const holdForecast = (since: string) => ({
  forecast: <Part extends object>(forecast: Part) => ({
    ...forecast,
    [PART_FIELD.REFRESHED_UTC]: since,
  }),
  // The estimate's projection ranges used that same held forecast.
  estimate: <Part extends object>(estimate: Part) => ({
    ...estimate,
    forecast_refreshed_utc: since,
  }),
  bivouac: <Part extends object>(bivouac: Part) => ({
    ...bivouac,
    [PART_FIELD.REFRESHED_UTC]: since,
  }),
});

const holdNotes = {
  notes: <Part extends object>(notes: Part) => ({
    ...notes,
    [PART_FIELD.REFRESHED_UTC]: NOTES_BEFORE,
  }),
};

const freshLine = (page: Page) => page.getByRole("banner").getByText(/^Refreshed/);
const region = (page: Page, name: string | RegExp) => page.getByRole("region", { name });

async function expectNoStamps(page: Page): Promise<void> {
  await expect(page.getByRole("main").getByText(STAMP)).toHaveCount(0);
  await expect(page.getByText(/not updated since/)).toHaveCount(0);
}

test("with every part fresh, the page shows one line and no stamps", async ({ page }) => {
  await serveReferenceData(page);
  await page.goto(SAVED_DATA_PAGE);
  await expect(freshLine(page)).toHaveText(new RegExp(`^${SAVED_REFRESH}$`));
  await expect(freshLine(page)).not.toContainText("not updated");
  await expectNoStamps(page);
});

test.describe("with the forecast held back", () => {
  test.beforeEach(async ({ page }) => {
    await serveReferenceData(page, holdForecast(FORECAST_BEFORE));
    await page.goto(SAVED_DATA_PAGE);
  });

  test("the header line names it", async ({ page }) => {
    await expect(freshLine(page)).toHaveText(
      new RegExp(`^${SAVED_REFRESH}\\. Forecast not updated since Dec 1\\.$`),
    );
  });

  test("the words atop the sections say which part is older and why", async ({ page }) => {
    const note = page.getByRole("main").getByText(/^Forecast not updated since Dec 1/);
    await expect(note).toBeVisible();
    await expect(note).toContainText("didn't come through");
  });

  // Peter, 2026-12-22: the caption belongs to the picture, so it comes right
  // under it; which part is older is about the page, so it comes after.
  test("the picture's caption comes before the words about the page", async ({ page }) => {
    const caption = page.locator("#satellite-dates");
    const note = page.getByText(/^Forecast not updated since Dec 1.*didn't come through/);
    await expect(caption).toContainText("satellite pass");
    await expect(note).toBeVisible();
    await expect(page.getByRole("figure").filter({ has: note })).toHaveCount(0);
    const captionBox = await caption.boundingBox();
    const noteBox = await note.boundingBox();
    if (captionBox === null || noteBox === null) throw new Error("not laid out");
    expect(noteBox.y).toBeGreaterThanOrEqual(captionBox.y + captionBox.height);
  });

  test("the forecast's sections carry its stamp, and the others do not", async ({ page }) => {
    for (const name of ["Weather on the mountain", /^7-day forecast/]) {
      await expect(region(page, name).getByText(STAMP)).toHaveText(FORECAST_TIME);
    }
    for (const name of ["Snow depth this season", "Latest reports"]) {
      await expect(region(page, name).getByText(STAMP)).toHaveCount(0);
    }
  });

  // Decision 7: the projection uses the fresh estimate and the held forecast.
  test("the projection says when its forecast is from", async ({ page }) => {
    await expect(region(page, "Snow depth this season")).toContainText(
      /rough projection through the 7-day forecast \(from Dec 1(,| at)\s3:08\sPM\)/,
    );
  });

  test("it all goes once the forecast is fresh again", async ({ page }) => {
    await serveReferenceData(page);
    await page.reload();
    await expect(freshLine(page)).toHaveText(new RegExp(`^${SAVED_REFRESH}$`));
    await expectNoStamps(page);
    await expect(region(page, "Snow depth this season")).not.toContainText("(from Dec 1");
  });
});

test("with the forecast and the notes held back, the header names both", async ({ page }) => {
  await serveReferenceData(page, { ...holdForecast(FORECAST_BEFORE), ...holdNotes });
  await page.goto(SAVED_DATA_PAGE);
  await expect(freshLine(page)).toHaveText(/Forecast and reports not updated since Dec 1\.$/);
  await expect(page.getByRole("main")).toContainText("the latest updates didn't come through");
  for (const name of ["What forecasters are saying", "Latest reports"]) {
    await expect(region(page, name).getByText(STAMP)).toHaveText(/Dec 1(,| at)\s5:07\sAM/);
  }
});

test("on Lone Butte's page, a held part shows its stamp and the words at the top", async ({
  page,
}) => {
  await serveReferenceData(page, { ...holdForecast(FORECAST_BEFORE), ...holdNotes });
  await page.goto(LONE_BUTTE_PAGE);
  await expect(freshLine(page)).toHaveText(/Forecast and reports not updated since Dec 1\.$/);
  await expect(page.getByRole("main").getByText(/^Forecast not updated since Dec 1/)).toBeVisible();
  await expect(region(page, /^7-day forecast/).getByText(STAMP)).toHaveText(FORECAST_TIME);
  await expect(region(page, "Latest reports").getByText(STAMP)).toBeVisible();
});

// ADR-0028, item 12: a forecast that old misleads more than it helps.
test("a forecast held back more than two days is hidden, and says since when", async ({ page }) => {
  await serveReferenceData(page, holdForecast(FORECAST_LONG_BEFORE));
  await page.goto(SAVED_DATA_PAGE);
  const mountain = region(page, "Weather on the mountain");
  await expect(mountain).toContainText(/The forecast hasn't updated since Nov 28/);
  await expect(mountain.getByRole("group", { name: "Choose an elevation" })).toBeHidden();
  await expect(mountain.getByText(STAMP)).toBeHidden();
  await expect(freshLine(page)).toHaveText(/Forecast not updated since Nov 28\.$/);
  await expect(page.getByRole("banner")).toContainText("Marble Mountain2inNot enough");
});

// ADR-0033: with NRCS down a refresh makes no estimate, so the depths on the
// page are the last good ones, and every section they feed says how old.
test("with the estimate held back, the last good depth stays, marked with its time", async ({
  page,
}) => {
  await serveReferenceData(page, {
    estimate: (estimate) => ({
      ...estimate,
      [PART_FIELD.REFRESHED_UTC]: FORECAST_BEFORE,
      forecast_refreshed_utc: FORECAST_BEFORE,
    }),
  });
  await page.goto(SAVED_DATA_PAGE);
  await expect(page.getByRole("banner")).toContainText("Marble Mountain2inNot enough");
  await expect(freshLine(page)).toHaveText(/Snow depths not updated since Dec 1\.$/);
  await expect(page.getByRole("main").getByText(/^Snow depths not updated since/)).toBeVisible();
  for (const name of ["Snow depth this season", /^7-day forecast/]) {
    await expect(region(page, name).getByText(STAMP)).toHaveText(FORECAST_TIME);
  }
  await expect(region(page, "Weather on the mountain").getByText(STAMP)).toHaveCount(0);
});
