// "Snow at the stations" (plan 14) in a real browser, on the saved station
// readings (fixtures/stations.json.gz, as of 2026-12-02): every SNOTEL station
// on the map, on the skyline and in the list, and one station's readings
// opening over the page. The rule the section is built on: picking a station,
// opening it, stepping to the next and closing it never move the page.

import { expect, type Locator, type Page, test } from "@playwright/test";

import { PART, PART_FILE } from "../src/lib/dataParts";
import { servePartMissing, serveReferenceData } from "./referenceData";

const SAVED_DATA_PAGE = "/?today=2026-12-02";
const LONE_BUTTE_PAGE = "/lone-butte/?today=2026-12-02";
// Tailwind's xl (80rem): from here a station opens in place of the list.
const WIDE_FROM_PX = 1280;
const PRESSED = "aria-pressed";

const section = (page: Page): Locator => page.getByRole("region", { name: "Snow at the stations" });
// A station's mark on the map or the skyline says its name, elevation and depth.
const marks = (page: Page, station: string): Locator =>
  section(page).getByRole("button", { name: new RegExp(`^${station}, [\\d,]+ ft, `) });
// A station's row in the list starts with its name and gives its depth.
const row = (page: Page, station: string): Locator =>
  section(page).getByRole("button", { name: new RegExp(`^${station}\\s*\\d+ in`) });
const isWide = (page: Page): boolean => (page.viewportSize()?.width ?? 0) >= WIDE_FROM_PX;

// Where the page sits: its scroll, and where the pictures and the list are.
async function placeOf(page: Page): Promise<Record<string, number>> {
  return await page.evaluate(() => {
    const top = (id: string): number =>
      Math.round(document.getElementById(id)?.getBoundingClientRect().top ?? Number.NaN);
    return {
      scroll: Math.round(window.scrollY),
      map: top("stations-map"),
      profile: top("stations-profile"),
      height: document.documentElement.scrollHeight,
    };
  });
}

// The open station's view: the sheet below the widest layout, the panel on it.
function openView(page: Page): Locator {
  return isWide(page)
    ? section(page).locator("#stations-panel")
    : page.getByRole("dialog", { name: "Station readings" });
}

async function openSection(page: Page, path: string): Promise<void> {
  await serveReferenceData(page);
  await page.goto(path);
  await expect(page.getByRole("banner")).toContainText("Not enough");
  await section(page).getByRole("heading", { level: 2 }).scrollIntoViewIfNeeded();
  await expect(marks(page, "Swift Creek")).toHaveCount(2);
}

test.describe("the main page", () => {
  test.beforeEach(async ({ page }) => {
    await openSection(page, SAVED_DATA_PAGE);
  });

  // Holds what the section is for: every station, where it is, how high, and
  // what it reads, with the sno-parks among them, highest first.
  test("shows every station on the map, the skyline and the list, highest first", async ({
    page,
  }) => {
    const stations = [
      "Swift Creek",
      "Surprise Lakes",
      "Sheep Canyon",
      "Spirit Lake",
      "June Lake",
      "Spencer Meadow",
      "Pepper Creek",
    ];
    // One mark on the map and one stake on the skyline for each.
    for (const station of stations) await expect(marks(page, station)).toHaveCount(2);
    const list = section(page).locator("#stations-list");
    await expect(list).toContainText(
      /Swift Creek.*Surprise Lakes.*Sheep Canyon.*Spirit Lake.*June Lake.*Spencer Meadow.*Lone Butte Sno-Park.*Marble Mountain Sno-Park.*Pepper Creek/s,
    );
    await expect(row(page, "Swift Creek")).toContainText("4,440 ft, south side");
    await expect(row(page, "Swift Creek")).toContainText("34°F");
    await expect(list).toContainText("2,700 ft, estimated");
    await expect(section(page)).toContainText("Seven automated SNOTEL stations");
    await expect(section(page)).toContainText(/Heights are drawn about \d+ times taller/);
  });

  // Holds the screen to the rule for an old depth: Surprise Lakes sent its
  // last depth long before the newest readings, so it must never read as now.
  test("an old depth says since when, in place of a change", async ({ page }) => {
    await expect(row(page, "Surprise Lakes")).toContainText("no depth since Dec 2");
    await expect(row(page, "Surprise Lakes")).not.toContainText(/up \d|down \d|no change/);
  });

  // The page opens on the sno-park's own first station.
  test("opens on June Lake, which Marble Mountain's estimate uses", async ({ page }) => {
    await expect(section(page).locator("#stations-picked-name")).toHaveText("June Lake");
    for (const mark of await marks(page, "June Lake").all()) {
      await expect(mark).toHaveAttribute(PRESSED, "true");
    }
  });

  // Holds Peter's rule (2026-12-20): the page must not jump when a station is
  // picked. The first layout opened rows in place, and everything under the
  // finger slid.
  test("picking a station on the map or the skyline marks it and moves nothing", async ({
    page,
  }) => {
    await section(page).locator("#stations-map").scrollIntoViewIfNeeded();
    const before = await placeOf(page);
    await marks(page, "Pepper Creek").first().click();
    await expect(section(page).locator("#stations-picked-name")).toHaveText("Pepper Creek");
    await marks(page, "Sheep Canyon").last().click();
    await expect(section(page).locator("#stations-picked-name")).toHaveText("Sheep Canyon");
    await expect(section(page).locator("#stations-picked-place")).toHaveText("3,990 ft, west side");
    for (const mark of await marks(page, "Sheep Canyon").all()) {
      await expect(mark).toHaveAttribute(PRESSED, "true");
    }
    expect(await placeOf(page)).toEqual(before);
    await expect(openView(page)).toBeHidden();
  });

  // The same rule for a station's readings: they open over the page (a sheet)
  // or in place of the list at one height (the widest layout), never inside it.
  test("a station's readings open, step and close without moving the page", async ({ page }) => {
    await section(page).locator("#stations-profile").scrollIntoViewIfNeeded();
    const before = await placeOf(page);
    await section(page).getByRole("button", { name: "Readings", exact: true }).click();
    const view = openView(page);
    await expect(view).toBeVisible();
    await expect(view.getByRole("heading", { level: 3 })).toHaveText("June Lake");
    await expect(view).toContainText("Snow depth");
    await expect(view).toContainText("Water in the snow");
    await expect(view).toContainText("rain and melted snow in 24 hours");
    const box = await view.boundingBox();

    await view.getByRole("button", { name: "The next station up" }).click();
    await expect(view.getByRole("heading", { level: 3 })).toHaveText("Spirit Lake");
    await view.getByRole("button", { name: "7 days" }).click();
    await expect(view.getByRole("button", { name: "7 days" })).toHaveAttribute(PRESSED, "true");
    await expect(view).toContainText("Temperature");
    await view.getByRole("button", { name: "The next station down" }).click();
    await view.getByRole("button", { name: "The next station down" }).click();
    await expect(view.getByRole("heading", { level: 3 })).toHaveText("Spencer Meadow");
    // Stepping left the view where and as big as it was, and marked the station.
    expect(await view.boundingBox()).toEqual(box);
    await expect(section(page).locator("#stations-picked-name")).toHaveText("Spencer Meadow");

    const close = isWide(page)
      ? view.getByRole("button", { name: "All stations" })
      : view.getByRole("button", { name: "Close", exact: true });
    await close.click();
    await expect(view).toBeHidden();
    await expect(row(page, "Spencer Meadow")).toBeVisible();
    expect(await placeOf(page)).toEqual(before);
  });

  // A row is the other way in: it opens that station.
  test("a row in the list opens its station", async ({ page }) => {
    await row(page, "Pepper Creek").scrollIntoViewIfNeeded();
    await row(page, "Pepper Creek").click();
    const view = openView(page);
    await expect(view.getByRole("heading", { level: 3 })).toHaveText("Pepper Creek");
    await expect(view.getByRole("button", { name: "The next station down" })).toBeDisabled();
    await expect(view.getByRole("link", { name: /readings at NRCS/ })).toHaveAttribute(
      "href",
      /1104:WA:SNTL/,
    );
  });

  // The three strips read out with the page's one readout box.
  test("the history reads out the day under the pointer", async ({ page }) => {
    await row(page, "Swift Creek").scrollIntoViewIfNeeded();
    await row(page, "Swift Creek").click();
    const view = openView(page);
    await view.getByText("Snow depth, in").scrollIntoViewIfNeeded();
    const strips = view.getByText("Snow depth, in").locator("xpath=..").locator("xpath=..");
    const box = await strips.boundingBox();
    if (box === null) throw new Error("The history strips are not on the screen");
    await page.mouse.move(box.x + box.width * 0.5, box.y + 60);
    const readout = view.getByRole("status");
    await expect(readout).toBeVisible();
    await expect(readout).toContainText("Snow depth");
    await expect(readout).toContainText("Rain and melted snow");
  });

  // The old table in "More about this page" now only says which stations each
  // estimate uses, and points here for what they read.
  test("More about this page points at the section for the readings", async ({ page }) => {
    const more = page.getByRole("region", { name: "More about this page" });
    await more.getByText("SNOTEL stations behind the estimate").click();
    await expect(more.getByRole("link", { name: "Snow at the stations" })).toHaveAttribute(
      "href",
      "#sec-stations",
    );
    await expect(more.getByRole("columnheader", { name: "Used for" })).toBeVisible();
    await expect(more.getByRole("columnheader", { name: "Depth now" })).toHaveCount(0);
  });
});

// The stations part is read on its own (plan 11): without it the section says
// so and the rest of the page draws; held back by a refresh, it says since when.
test.describe("when the station readings could not be fetched", () => {
  test.beforeEach(async ({ page }) => {
    await serveReferenceData(page);
    await servePartMissing(page, PART_FILE[PART.STATIONS]);
    await page.goto(SAVED_DATA_PAGE);
    await expect(page.getByRole("banner")).toContainText("Not enough");
  });

  test("the section says so, and the rest of the page draws", async ({ page }) => {
    await expect(section(page)).toContainText(
      "Couldn't load this section's data. Try reloading the page.",
    );
    await expect(marks(page, "Swift Creek")).toHaveCount(0);
    await expect(section(page).getByRole("button", { name: "Readings", exact: true })).toBeHidden();
    await expect(
      page.getByRole("region", { name: "Snow depth this season" }).locator("#season svg").first(),
    ).toBeVisible();
  });
});

test("station readings a refresh held back say since when", async ({ page }) => {
  await serveReferenceData(page, {
    stations: (part) => ({ ...part, refreshed_utc: "2026-12-01T18:00:00+00:00" }),
  });
  await page.goto(SAVED_DATA_PAGE);
  await expect(marks(page, "Swift Creek")).toHaveCount(2);
  await expect(section(page).getByRole("heading", { level: 2 }).locator("xpath=..")).toContainText(
    /Not updated since Dec 1/,
  );
});

// Lone Butte's page shows the same section and opens on its own first station.
test("Lone Butte's page opens the section on Spencer Meadow", async ({ page }) => {
  await openSection(page, LONE_BUTTE_PAGE);
  await expect(section(page).locator("#stations-picked-name")).toHaveText("Spencer Meadow");
  await expect(row(page, "Spencer Meadow")).toBeVisible();
});
