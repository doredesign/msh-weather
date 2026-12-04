// The page in a real browser at phone, iPad and desktop widths, on fixed data:
// every request for this run's JSON is answered from the old page's saved
// files (reference/artifact-2026-12-02/), and the satellite view from a real
// run's two files (e2e/fixtures/, 2026-12-04), never live data.

import { dirname, join } from "node:path";
import { fileURLToPath } from "node:url";

import { expect, type Page, test } from "@playwright/test";

const REFERENCE = join(
  dirname(fileURLToPath(import.meta.url)),
  "..",
  "reference",
  "artifact-2026-12-02",
);
const FIXTURES = join(dirname(fileURLToPath(import.meta.url)), "fixtures");
const DATA_FILES = ["data.json", "forecast.json", "climo.json"] as const;
const SATELLITE_FILES = [
  { file: "satellite.json", contentType: "application/json" },
  { file: "satellite.webp", contentType: "image/webp" },
] as const;
const NOT_FOUND = 404;

async function serveReferenceData(page: Page): Promise<void> {
  for (const file of DATA_FILES) {
    await page.route(`**/data/${file}`, async (route) => {
      await route.fulfill({ path: join(REFERENCE, file), contentType: "application/json" });
    });
  }
  for (const { file, contentType } of SATELLITE_FILES) {
    await page.route(`**/data/${file}*`, async (route) => {
      await route.fulfill({ path: join(FIXTURES, file), contentType });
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

// Holds plan 02's satellite view: the header shows the mountain from the
// latest clear satellite passes, says which passes, and credits Copernicus.
test("the header shows the satellite view with its dates and credit", async ({ page }) => {
  const header = page.getByRole("banner");
  await expect(header.getByRole("img", { name: /latest clear satellite passes/ })).toBeVisible();
  await expect(header).toContainText("Mostly from the satellite pass on Dec 2.");
  await expect(header).toContainText("Contains modified Copernicus Sentinel data 2026.");
  await expect(page.locator("#skyline")).toBeHidden();
});

// Holds Peter's spacing for the photo (2026-12-04): the readouts may sit over
// the sky, but never touch the mountain, and the photo is never cropped top
// or bottom, so the whole summit shows.
test("the satellite view keeps clear of the readouts and shows the whole summit", async ({
  page,
}) => {
  const photo = page.getByRole("banner").getByRole("img", { name: /satellite passes/ });
  await expect(photo).toBeVisible();
  const fit = await photo.evaluate((image) => {
    if (!(image instanceof HTMLImageElement)) throw new Error("the satellite view is not an image");
    const box = image.getBoundingClientRect();
    const readouts = document.getElementById("readouts")?.getBoundingClientRect();
    if (readouts === undefined) throw new Error("the header has no readouts");
    return {
      gap: box.top - readouts.bottom,
      shownShape: box.height / box.width,
      imageShape: image.naturalHeight / image.naturalWidth,
    };
  });
  expect(fit.gap).toBeGreaterThanOrEqual(16);
  expect(fit.shownShape).toBeGreaterThanOrEqual(fit.imageShape - 0.001);
});

// Holds a bug seen on 2026-12-04: in dark mode the header showed the drawn
// mountain, filled in the dark page color, until satellite.json had arrived,
// so every load flashed a black mountain before the photo. A published photo
// must show without waiting on the JSON, and the drawing must not.
test.describe("while the satellite view's dates are still loading", () => {
  test.use({ colorScheme: "dark" });

  test("the header shows the published photo, never the drawing", async ({ page }) => {
    await page.route("**/data/satellite.json*", () => {
      // Never answered: the dates are still on their way.
    });
    await page.reload();
    await expect(page.getByRole("banner")).toContainText("Not enough");
    await expect(
      page.getByRole("banner").getByRole("img", { name: /latest clear satellite passes/ }),
    ).toBeVisible();
    await expect(page.locator("#skyline")).toBeHidden();
  });
});

// Before the refresh has published a satellite view, the header shows the
// drawn skyline instead, with no date line.
test.describe("before any satellite view is published", () => {
  test.beforeEach(async ({ page }) => {
    for (const { file } of SATELLITE_FILES) {
      await page.route(`**/data/${file}*`, async (route) => {
        await route.fulfill({ status: NOT_FOUND });
      });
    }
    await page.reload();
    await expect(page.getByRole("banner")).toContainText("Not enough");
  });

  test("the header shows the drawn mountain", async ({ page }) => {
    await expect(page.locator("#skyline")).toBeVisible();
    await expect(page.getByRole("banner").getByRole("img")).toHaveCount(0);
  });

  // Holds a bug seen on 2026-12-03: at desktop width the header cropped the top
  // of the mountain flat, because its height was a fixed share of the width that
  // no longer matched the skyline's proportions. The whole summit must show.
  test("the drawn mountain shows whole, summit included", async ({ page }) => {
    // The skyline is decorative (hidden from screen readers), so it is measured in the page.
    const croppedOffTop = await page.evaluate(() => {
      const drawing = document.querySelector("#skyline svg");
      const mountain = drawing?.querySelector("path");
      if (!drawing || !mountain) throw new Error("header skyline not found");
      return drawing.getBoundingClientRect().top - mountain.getBoundingClientRect().top;
    });
    expect(croppedOffTop).toBeLessThanOrEqual(0);
  });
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

// Holds the old page's station picker: "Show" swaps the sno-park's estimate
// for one SNOTEL station's measured depth, and picking a sno-park brings the
// estimate back.
test("the depth chart shows a SNOTEL station's measured depth when picked", async ({ page }) => {
  const section = page.getByRole("region", { name: "Snow depth this season" });
  await expect(
    section.getByRole("img", { name: /^Marble Mountain Sno-Park snow depth/ }),
  ).toBeVisible();
  await section.getByLabel("Show").selectOption({ label: "June Lake, 3,440 ft" });
  await expect(section.getByRole("img", { name: /^June Lake SNOTEL snow depth/ })).toBeVisible();
  await expect(section).toContainText("Measured at June Lake SNOTEL (3,440 ft)");
  await expect(section.getByText("Measured depth", { exact: true })).toBeVisible();
  await expect(section.getByText("4 in, thin cover starts")).toBeHidden();
  await section.getByRole("button", { name: "Lone Butte" }).click();
  await expect(section.getByRole("img", { name: /^Lone Butte Sno-Park snow depth/ })).toBeVisible();
  await expect(section.getByText("Estimated depth", { exact: true })).toBeVisible();
});

// Holds the old page's two views: the last 6 weeks open on today and scroll
// back for the rest of the season; the whole season fits without scrolling.
test("the depth chart's last 6 weeks scroll back, and the whole season fits", async ({ page }) => {
  const section = page.getByRole("region", { name: "Snow depth this season" });
  const scroller = section.getByRole("group", { name: /scrolls sideways/ });
  await expect(section.getByText("Scroll the chart back for earlier in the season.")).toBeVisible();
  const overflow = await scroller.evaluate((box) => box.scrollWidth - box.clientWidth);
  expect(overflow).toBeGreaterThan(0);
  // It opens at the right end, with today in view.
  const today = await section.getByText("Today", { exact: true }).boundingBox();
  const view = await scroller.boundingBox();
  expect(today && view && today.x >= view.x && today.x <= view.x + view.width).toBe(true);
  await section.getByRole("button", { name: "Whole season" }).click();
  await expect(section.getByText("Scroll the chart back for earlier in the season.")).toBeHidden();
  await expect(section.getByRole("group", { name: /scrolls sideways/ })).toHaveCount(0);
});

// Holds the readouts the old page had on its snow charts: the day under the
// pointer on the season chart, and each past season's row.
test("the snow charts read out the value under the pointer", async ({ page }) => {
  const section = page.getByRole("region", { name: "Snow depth this season" });
  const chart = section.getByRole("img", { name: /snow depth since October 1/ });
  const box = await chart.boundingBox();
  if (box === null) throw new Error("the season chart has no box");
  await chart.hover({ position: { x: box.width - 120, y: box.height / 2 } });
  const readout = section.getByRole("status");
  await expect(readout).toBeVisible();
  await expect(readout).toContainText("June Lake SNOTEL");

  const past = page.locator("details", { hasText: "This date in past seasons" });
  await past.getByText("This date in past seasons").click();
  await past.locator('[data-role="readout-hit"]').nth(2).hover();
  await expect(past.getByRole("status")).toContainText("2010-11 season");
  await expect(past.getByRole("status")).toContainText("27 in");
});

// Holds the old page's calibration chart: each Forest Service report against
// the estimate, for either sno-park, with a readout on each dot.
test("how the estimate works shows the calibration chart for each sno-park", async ({ page }) => {
  const item = page.locator("details", { hasText: "How the estimate works" });
  await item.getByText("How the estimate works").click();
  await expect(
    item.getByRole("img", { name: /Marble Mountain Sno-Park against the estimate .* 21 reports/ }),
  ).toBeVisible();
  // The last report is drawn on top, so no other dot covers it.
  await item.locator('[data-role="readout-hit"]').last().hover();
  await expect(item.getByRole("status")).toContainText("Reported");
  await item.getByRole("button", { name: "Lone Butte" }).click();
  await expect(
    item.getByRole("img", { name: /Lone Butte Sno-Park against the estimate .* 12 reports/ }),
  ).toBeVisible();
  await expect(item).toContainText("12 Forest Service reports at Lone Butte");
});

// Holds the old page's method text, which Peter asked to keep (2026-12-03):
// how the model forecast and each refresh work, and what June Lake alone missed.
test("how the estimate works explains the forecast and the refresh", async ({ page }) => {
  const item = page.locator("details", { hasText: "How the estimate works" });
  await item.getByText("How the estimate works").click();
  await expect(item.getByText(/June Lake alone gave about 13 in of error/)).toBeVisible();
  await expect(item.getByText(/the Kuchera method/)).toBeVisible();
  await expect(item.getByText(/Twice a day, each update pulls SNOTEL depths/)).toBeVisible();
});

// Holds a bug seen on 2026-12-03: on a phone, a tap showed a chart's readout
// and took it away again at once, because a lifted finger counts as the
// pointer leaving. A tap must leave the readout showing.
test("a tap on a chart leaves its readout showing", async ({ page, hasTouch }) => {
  test.skip(!hasTouch, "a tap needs a touch screen");
  const section = page.getByRole("region", { name: "Snow depth this season" });
  const chart = section.getByRole("img", { name: /snow depth since October 1/ });
  const box = await chart.boundingBox();
  if (box === null) throw new Error("the season chart has no box");
  await chart.tap({ position: { x: box.width - 120, y: box.height / 2 } });
  await expect(section.getByRole("status")).toBeVisible();
  await expect(section.getByRole("status")).toContainText("Past median");

  const mountain = page.getByRole("region", { name: "Weather on the mountain" });
  const meteogram = mountain.getByRole("img", {
    name: /forecast chart: temperature, wind and snow/,
  });
  await meteogram.scrollIntoViewIfNeeded();
  const area = await meteogram.boundingBox();
  if (area === null) throw new Error("the mountain chart has no box");
  await meteogram.tap({ position: { x: area.width / 2, y: 120 } });
  await expect(mountain.getByRole("status")).toBeVisible();
});
