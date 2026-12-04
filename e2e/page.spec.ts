// The page in a real browser at phone, iPad and desktop widths, on fixed data:
// every request for this run's JSON is answered from the old page's saved
// files (reference/artifact-2026-12-02/), never live data.

import { dirname, join } from "node:path";
import { fileURLToPath } from "node:url";

import { expect, type Page, test } from "@playwright/test";

const REFERENCE = join(
  dirname(fileURLToPath(import.meta.url)),
  "..",
  "reference",
  "artifact-2026-12-02",
);
const DATA_FILES = ["data.json", "forecast.json", "climo.json"] as const;

async function serveReferenceData(page: Page): Promise<void> {
  for (const file of DATA_FILES) {
    await page.route(`**/data/${file}`, async (route) => {
      await route.fulfill({ path: join(REFERENCE, file), contentType: "application/json" });
    });
  }
}

async function sectionHeadings(page: Page): Promise<string[]> {
  const headings = await page
    .getByRole("main")
    .getByRole("heading", { level: 2 })
    .allTextContents();
  return headings.map((heading) => heading.replace(/\s+/g, " ").trim());
}

async function horizontalOverflow(page: Page): Promise<number> {
  return await page.evaluate(() => document.documentElement.scrollWidth - window.innerWidth);
}

test.beforeEach(async ({ page }) => {
  await serveReferenceData(page);
  await page.goto("/");
  // The data has loaded once the header has its readouts. (WebKit and Chrome
  // word the refreshed time differently, so the test does not wait on it.)
  await expect(page.getByRole("banner")).toContainText("Not enough");
});

// Holds the header's whole job: each sno-park's estimated depth and verdict.
test("shows both sno-park depths in the header", async ({ page }) => {
  const header = page.getByRole("banner");
  await expect(header).toContainText("Marble Mountain2inNot enough");
  await expect(header).toContainText("Lone Butte1inNot enough");
});

// Holds the season views: climbing season drops the sno-park forecast and
// depth and adds the one-line sno-park section, in the order of ADR-0005.
test("switching to climbing season reorders the sections", async ({ page }) => {
  expect(await sectionHeadings(page)).toEqual([
    "Weather on the mountain",
    "7-day forecast at Marble Mountain",
    "Snow depth this season",
    "What forecasters are saying",
    "Latest reports",
    "More about this page",
  ]);
  await page.getByRole("button", { name: "Climbing season" }).click();
  await expect(page).toHaveURL(/#climbing$/);
  expect(await sectionHeadings(page)).toEqual([
    "Weather on the mountain",
    "What forecasters are saying",
    "Latest reports",
    "The sno-parks",
    "More about this page",
  ]);
  await expect(page.getByRole("banner")).toContainText("Summit wind");
});

// Holds the elevation picker: picking a level redraws the chart for it.
test("picking an elevation updates the chart heading", async ({ page }) => {
  await expect(page.getByText("Base, 2,700 ft", { exact: true })).toBeVisible();
  await page
    .getByRole("group", { name: "Choose an elevation" })
    .getByRole("button", { name: /^Summit/ })
    .click();
  await expect(page.getByText("Summit, 8,363 ft", { exact: true })).toBeVisible();
  await expect(page.getByText("Base, 2,700 ft", { exact: true })).toHaveCount(0);
});

// Holds the layout at every width: nothing pushes the page sideways, in either season.
test("the page has no horizontal overflow", async ({ page }) => {
  expect(await horizontalOverflow(page)).toBeLessThanOrEqual(0);
  await page.getByRole("button", { name: "Climbing season" }).click();
  await expect(page.getByRole("banner")).toContainText("Summit wind");
  expect(await horizontalOverflow(page)).toBeLessThanOrEqual(0);
});

// Holds a bug seen on 2026-12-03: at desktop width the header cropped the top
// of the mountain flat, because its height was a fixed share of the width that
// no longer matched the skyline's proportions. The whole summit must show.
test("the header shows the whole mountain, summit included", async ({ page }) => {
  // The skyline is decorative (hidden from screen readers), so it is measured in the page.
  const croppedOffTop = await page.evaluate(() => {
    const drawing = document.querySelector("header svg[viewBox]:last-of-type");
    const mountain = drawing?.querySelector("path");
    if (!drawing || !mountain) throw new Error("header skyline not found");
    return drawing.getBoundingClientRect().top - mountain.getBoundingClientRect().top;
  });
  expect(croppedOffTop).toBeLessThanOrEqual(0);
});

// Holds the dark theme: the page follows the phone's light or dark setting,
// as the old page did (Peter, 2026-12-03). Dark means a dark page with light text.
test.describe("with the phone set to dark", () => {
  test.use({ colorScheme: "dark" });

  test("the page turns dark with light text", async ({ page }) => {
    const brightness = await page.evaluate(() => {
      const channels = (color: string): number[] =>
        (color.match(/[\d.]+/g) ?? []).slice(0, 3).map(Number);
      const average = (color: string): number => {
        const [red = 0, green = 0, blue = 0] = channels(color);
        return (red + green + blue) / 3;
      };
      const html = getComputedStyle(document.documentElement);
      const body = getComputedStyle(document.body);
      return { page: average(html.backgroundColor), text: average(body.color) };
    });
    expect(brightness.page).toBeLessThan(60);
    expect(brightness.text).toBeGreaterThan(200);
  });
});
