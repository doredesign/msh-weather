// The page in a real browser at phone, iPad and desktop widths, on fixed data:
// every request for this run's JSON is answered from the old page's saved
// files (reference/artifact-2026-12-02/), the satellite view from a real
// run's files (e2e/fixtures/, 2026-12-04), and the 3D view's ground from a
// made-up mountain (e2e/fixtures/terrain/; the real files live in the R2
// bucket), never live data.

import { readFile } from "node:fs/promises";
import { dirname, join } from "node:path";
import { fileURLToPath } from "node:url";

import { expect, type Page, test } from "@playwright/test";

import { MOUNTAIN_ID } from "../src/lib/groundSettings";
import { HAS_FRONT_DOOR, LIVE_MOUNTAINS } from "../src/lib/liveMountains";
import { PERIOD_TYPE } from "../src/lib/mountain";
import { SATELLITE_MAP_FILE } from "../src/lib/settings";
import { LEVEL, LONE_BUTTE_PATH, MAIN_PAGE_PATH, TERRAIN_DIRECTORY } from "./stHelensPage";

const REFERENCE = join(
  dirname(fileURLToPath(import.meta.url)),
  "..",
  "reference",
  "artifact-2026-12-02",
);
// Mount St. Helens' page and Lone Butte's, at /peak/<id>/ (ADR-0017).
const MAIN = `/${MAIN_PAGE_PATH}`;
// Marble Mountain, St. Helens' main sno-park, as the reference data keys it.
const MAIN_PARK_KEY = "marble";
const LONE_BUTTE = `/${LONE_BUTTE_PATH}`;
const FIXTURES = join(dirname(fileURLToPath(import.meta.url)), "fixtures");
const DATA_FILES = ["data.json", "forecast.json", "climo.json"] as const;
const SATELLITE_FILES = [
  { file: "satellite.json", contentType: "application/json" },
  { file: "satellite.webp", contentType: "image/webp" },
  { file: SATELLITE_MAP_FILE.LARGE, contentType: "image/webp" },
  { file: SATELLITE_MAP_FILE.SMALL, contentType: "image/webp" },
] as const;
const NOT_FOUND = 404;
// Tailwind's sm breakpoint (40rem): below it, the header is laid out for phones.
const PHONE_WIDEST_PX = 640;

// The parts of forecast.json the windy-day test changes.
interface WindyForecast {
  mountain: {
    levels: {
      id: string;
      series: { wind: { mid: (number | null)[] } };
      periods: { type: string }[];
    }[];
  };
}

async function serveReferenceData(page: Page): Promise<void> {
  for (const file of DATA_FILES) {
    await page.route(`**/data/${MOUNTAIN_ID}/${file}`, async (route) => {
      await route.fulfill({ path: join(REFERENCE, file), contentType: "application/json" });
    });
  }
  for (const { file, contentType } of SATELLITE_FILES) {
    await page.route(`**/data/${MOUNTAIN_ID}/${file}*`, async (route) => {
      await route.fulfill({ path: join(FIXTURES, file), contentType });
    });
  }
  await page.route(`**/${TERRAIN_DIRECTORY}*`, async (route) => {
    const name = new URL(route.request().url()).pathname.split("/").at(-1) ?? "";
    await route.fulfill({ path: join(FIXTURES, "terrain", name) });
  });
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
  await page.goto(MAIN);
  // The data has loaded once the header has its readouts. (WebKit and Chrome
  // word the refreshed time differently, so the test does not wait on it.)
  await expect(page.getByRole("banner")).toContainText("Not enough");
});

// Holds the header's winter job: Marble Mountain's estimated depth and verdict,
// then the most pressing condition (plan 05). The saved run has rain forecast
// at the sno-park on its 1.5 in of snow, so that shows. Lone Butte is on its
// own page (plan 04), so the main page shows none of its numbers.
test("shows Marble Mountain's depth and the most pressing condition in the header", async ({
  page,
}) => {
  await page.goto(`${MAIN}?today=2026-12-02`);
  const header = page.getByRole("banner");
  await expect(header).toContainText("Marble Mountain2inNot enough");
  await expect(header).toContainText("Rain at Marble Mountain0.2inToday, on the snow");
  await expect(header).not.toContainText("Lone Butte1in");
});

// Holds plan 05's order: with no rain at the sno-park, a 60 mph summit wind
// takes the second readout; and on a quiet day it falls back to the snow coming.
test.describe("on a windy day", () => {
  test.beforeEach(async ({ page }) => {
    await page.route(`**/data/${MOUNTAIN_ID}/forecast.json`, async (route) => {
      const forecast = JSON.parse(
        await readFile(join(REFERENCE, "forecast.json"), "utf8"),
      ) as WindyForecast;
      for (const level of forecast.mountain.levels) {
        if (level.id === LEVEL.SUMMIT) level.series.wind.mid = level.series.wind.mid.map(() => 60);
        for (const period of level.periods) period.type = PERIOD_TYPE.SNOW;
      }
      await route.fulfill({ json: forecast });
    });
    await page.goto(`${MAIN}?today=2026-12-02`);
  });

  test("the header shows the summit wind", async ({ page }) => {
    await expect(page.getByRole("banner")).toContainText("Summit wind60mphNext 24 hours");
  });
});

test("on a quiet day the header shows the snow coming", async ({ page }) => {
  await page.goto(`${MAIN}?today=2026-12-09`);
  await expect(page.getByRole("banner")).toContainText("Snow coming0inNext 3 days");
});

// Holds plan 05 in climbing season: the Bivouac leads while it is news, and the
// saved run's 2 in of new snow at the summit takes the second readout.
test("the climbing-season header shows the Bivouac and the weather up top", async ({ page }) => {
  await page.goto(`${MAIN}?today=2026-12-02#climbing`);
  const header = page.getByRole("banner");
  await expect(header).toContainText("Climbers BivouacClosedSince December 1");
  await expect(header).toContainText("New snow up top2inNext 24 hours");
});

// Holds plan 04: Lone Butte is one tap away from the first screen, and the main
// page has no sno-park switch.
test("links to Lone Butte's page from the first screen, with no sno-park switch", async ({
  page,
}) => {
  const link = page.getByRole("banner").getByRole("link", { name: "Lone Butte Sno-Park" });
  await expect(link).toBeInViewport();
  await expect(page.getByRole("group", { name: "Sno-park", exact: true })).toHaveCount(0);
  await link.click();
  await expect(page).toHaveURL(/\/lone-butte\/?$/);
  await expect(page.getByRole("heading", { level: 1 })).toHaveText("Lone Butte Sno-Park");
});

// Holds ADR-0017's move: the old addresses forward to the pages at /peak/<id>/,
// so links shared before the move keep working, the date to show kept.
// While St. Helens is the only live mountain, / forwards to it; from the
// second, / is the front door (frontDoor.spec.ts).
test("the old addresses forward to the pages under /peak", async ({ page }) => {
  if (!HAS_FRONT_DOOR) {
    await page.goto("/?today=2026-12-02");
    await expect(page).toHaveURL(`${MAIN}?today=2026-12-02`);
    await expect(page.getByRole("banner")).toContainText("Marble Mountain2inNot enough");
  }
  await page.goto("/lone-butte/?today=2026-12-02");
  await expect(page).toHaveURL(`${LONE_BUTTE}?today=2026-12-02`);
  await page.goto("/lone-butte");
  await expect(page).toHaveURL(LONE_BUTTE);
});

// Holds the old page's "#lone-butte" link: it now opens Lone Butte's page.
test("the old #lone-butte link opens Lone Butte's page", async ({ page }) => {
  // A fresh load, as from a bookmark: the page is already open. The old link
  // is at the old address, which forwards to the mountain's page first.
  await page.goto("about:blank");
  await page.goto("/#lone-butte");
  await expect(page).toHaveURL(/\/lone-butte\/?$/);
  await expect(page.getByRole("banner")).toContainText("Lone Butte1inNot enough");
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
  await expect(page.getByRole("banner")).toContainText("Climbers BivouacClosed");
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
  await expect(page.getByRole("banner")).toContainText("Climbers BivouacClosed");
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

// Holds a bug Peter saw on 2026-12-04: white hill shapes along the photo's
// foot. The image is see-through below the nearest ground in each column (the
// near edge of the ground we have, which runs over hills), and a snow-white
// block behind it showed through above the fade. Across any row of the foot,
// almost no pixel may stand far brighter than the rest of the row.
test("the satellite view's foot fades evenly, with no white shapes", async ({ page }) => {
  const photo = page.locator("#satellite > div").first();
  await expect(page.locator("#satellite-image")).toBeVisible();
  const shot = (await photo.screenshot()).toString("base64");
  const worstShare = await page.evaluate(async (base64) => {
    const image = new Image();
    image.src = `data:image/png;base64,${base64}`;
    await image.decode();
    const canvas = document.createElement("canvas");
    canvas.width = image.width;
    canvas.height = image.height;
    const context = canvas.getContext("2d");
    if (context === null) throw new Error("no 2D canvas");
    context.drawImage(image, 0, 0);
    let worst = 0;
    // The foot runs from about two thirds of the way down to where the fade is solid.
    for (let fraction = 0.66; fraction <= 0.82; fraction += 0.02) {
      const row = context.getImageData(0, Math.round(image.height * fraction), image.width, 1).data;
      const light: number[] = [];
      for (let x = 0; x < image.width; x += 1) {
        const [red = 0, green = 0, blue = 0] = row.subarray(x * 4, x * 4 + 3);
        light.push(0.2126 * red + 0.7152 * green + 0.0722 * blue);
      }
      const middle =
        [...light].sort((one, other) => one - other)[Math.floor(light.length / 2)] ?? 0;
      const bright = light.filter((value) => value > middle + 60).length / light.length;
      worst = Math.max(worst, bright);
    }
    return worst;
  }, shot);
  expect(worstShare).toBeLessThan(0.02);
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
    await page.route(`**/data/${MOUNTAIN_ID}/satellite.json*`, () => {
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
      await page.route(`**/data/${MOUNTAIN_ID}/${file}*`, async (route) => {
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

// Holds a bug seen on 2026-12-07: the chart's key always said "18 past seasons",
// so a base or station with a shorter record (Rainier's Paradise has 17) showed
// one count in the sentence above the chart and another in its key.
test("the chart's key counts the same past seasons as the sentence above it", async ({ page }) => {
  await page.route(`**/data/${MOUNTAIN_ID}/climo.json`, async (route) => {
    const climo = JSON.parse(await readFile(join(REFERENCE, "climo.json"), "utf8")) as {
      parks: Record<string, { seasons: Record<string, unknown> }>;
    };
    const park = climo.parks[MAIN_PARK_KEY];
    if (park !== undefined) {
      park.seasons = Object.fromEntries(Object.entries(park.seasons).slice(1));
    }
    await route.fulfill({ json: climo });
  });
  await page.goto(`${MAIN}?today=2026-12-02`);
  const section = page.getByRole("region", { name: "Snow depth this season" });
  await expect(section).toContainText("in 17 past seasons");
  await expect(section).toContainText("Middle half of 17 past seasons");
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
  await section.getByLabel("Show").selectOption({ label: "Marble Mountain, 2,700 ft" });
  await expect(
    section.getByRole("img", { name: /^Marble Mountain Sno-Park snow depth/ }),
  ).toBeVisible();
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
// the estimate, with a readout on each dot. Lone Butte's is on its own page.
test("how the estimate works shows Marble Mountain's calibration chart", async ({ page }) => {
  const item = page.locator("details", { hasText: "How the estimate works" });
  await item.getByText("How the estimate works").click();
  await expect(
    item.getByRole("img", { name: /Marble Mountain Sno-Park against the estimate .* 21 reports/ }),
  ).toBeVisible();
  // The last report is drawn on top, so no other dot covers it.
  await item.locator('[data-role="readout-hit"]').last().hover();
  await expect(item.getByRole("status")).toContainText("Reported");
  await expect(item).not.toContainText("Spencer Meadow (3,400 ft)");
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

// Holds a bug the configs session found on 2026-12-07: NWAC's "#/zone" link
// landed on its page of all zones. The link opens West Slopes South's own
// forecast, under the same words.
test("the NWAC avalanche link opens the zone's own forecast", async ({ page }) => {
  const item = page.locator("details", { hasText: "Other sources worth checking" });
  await item.getByText("Other sources worth checking").click();
  await expect(
    item.getByRole("link", { name: "NWAC avalanche forecast, West Slopes South" }),
  ).toHaveAttribute("href", "https://nwac.us/forecasts/avalanche/west-slopes-south");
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

// Holds plan 04: Lone Butte's own page has everything the old page showed for
// it (the estimate, the 7-day, the snow depth chart, its reports and how its
// estimate works) and links back to the main page.
test.describe("Lone Butte's page", () => {
  test.beforeEach(async ({ page }) => {
    await page.goto(`${LONE_BUTTE}?today=2026-12-02`);
    await expect(page.getByRole("banner")).toContainText("Not enough");
  });

  test("shows Lone Butte's estimate and the snow coming there", async ({ page }) => {
    const header = page.getByRole("banner");
    await expect(header).toContainText("Lone Butte1inNot enough");
    await expect(header).toContainText("Snow coming0.7in");
    await expect(header.getByRole("link", { name: /Mount St. Helens/ })).toHaveAttribute(
      "href",
      MAIN,
    );
  });

  test("shows its 7-day, snow depth, reports and calibration", async ({ page }) => {
    await expect(page.getByRole("heading", { name: "7-day forecast at Lone Butte" })).toBeVisible();
    const depth = page.getByRole("region", { name: "Snow depth this season" });
    await expect(depth.getByRole("img", { name: /^Lone Butte Sno-Park snow depth/ })).toBeVisible();
    await expect(page.getByRole("region", { name: "Latest reports" })).toBeVisible();
    const item = page.locator("details", { hasText: "How the estimate works" });
    await item.getByText("How the estimate works").click();
    await expect(
      item.getByRole("img", { name: /Lone Butte Sno-Park against the estimate .* 12 reports/ }),
    ).toBeVisible();
    await expect(item).toContainText("12 Forest Service reports at Lone Butte");
    await expect(item).not.toContainText("Estimate = 0.14 × June Lake");
  });

  test("has no horizontal overflow", async ({ page }) => {
    expect(await horizontalOverflow(page)).toBeLessThanOrEqual(0);
  });
});

// Holds plan 03's 3D satellite view: once the page's data has drawn, it fades
// in over the still from the same side; a sideways drag turns it, a vertical
// swipe still scrolls the page, the wheel scrolls the page and only Ctrl with
// it zooms (never out past the opening view), and the routes start off.
test.describe("the 3D satellite view", () => {
  const mountain = (page: Page) => page.locator("#mountain-3d");
  const ready = async (page: Page): Promise<void> => {
    await expect(mountain(page)).toHaveAttribute("data-state", "ready", { timeout: 15_000 });
  };
  const heading = async (page: Page): Promise<number> =>
    Number(await mountain(page).getAttribute("data-heading"));
  const zoom = async (page: Page): Promise<number> =>
    Number(await mountain(page).getAttribute("data-zoom"));
  const canvasMiddle = async (page: Page): Promise<{ x: number; y: number }> => {
    const box = await mountain(page).locator("canvas").boundingBox();
    if (box === null) throw new Error("the 3D view has no canvas");
    return { x: box.x + box.width / 2, y: box.y + box.height * 0.6 };
  };

  test("fades in over the still from the same side, with the routes off", async ({ page }) => {
    await ready(page);
    await expect(mountain(page)).toHaveAttribute("data-from", "south-southeast");
    await expect(mountain(page)).not.toHaveClass(/opacity-0/);
    await expect(page.locator("#satellite-image")).toHaveClass(/opacity-0/);
    await page.getByRole("button", { name: "Routes" }).click();
    for (const box of await page.locator("#routes-panel input").all()) {
      await expect(box).not.toBeChecked();
    }
    await expect(page.locator("#routes-credit")).toBeHidden();
  });

  test("a sideways mouse drag turns it, and back to the start returns", async ({
    page,
    isMobile,
  }) => {
    test.skip(isMobile, "phones turn it by touch");
    await ready(page);
    const start = await heading(page);
    const { x, y } = await canvasMiddle(page);
    await page.mouse.move(x, y);
    await page.mouse.down();
    await page.mouse.move(x + 150, y, { steps: 10 });
    await page.mouse.up();
    await expect.poll(() => heading(page)).not.toBeCloseTo(start, 0);
    await page.getByRole("button", { name: "Back to the start view" }).click();
    await expect.poll(() => heading(page)).toBeCloseTo(start, 0);
  });

  test("on a phone a vertical swipe scrolls the page, and a sideways one turns it", async ({
    page,
    browserName,
    isMobile,
  }) => {
    test.skip(!isMobile || browserName !== "chromium", "touch is sent through Chrome's own input");
    await ready(page);
    const start = await heading(page);
    const { x, y } = await canvasMiddle(page);
    const touch = await page.context().newCDPSession(page);
    const swipe = async (dx: number, dy: number): Promise<void> => {
      await touch.send("Input.dispatchTouchEvent", { type: "touchStart", touchPoints: [{ x, y }] });
      for (let step = 1; step <= 10; step++) {
        const at = { x: x + (dx * step) / 10, y: y + (dy * step) / 10 };
        await touch.send("Input.dispatchTouchEvent", { type: "touchMove", touchPoints: [at] });
      }
      await touch.send("Input.dispatchTouchEvent", { type: "touchEnd", touchPoints: [] });
    };
    // Sideways first, at the top of the page: it turns the mountain.
    await swipe(-150, 0);
    await expect.poll(() => heading(page)).not.toBeCloseTo(start, 0);
    expect(await page.evaluate(() => window.scrollY)).toBe(0);
    // Then up: the page scrolls, and the mountain does not turn.
    const turned = await heading(page);
    await swipe(0, -250);
    await expect.poll(() => page.evaluate(() => window.scrollY)).toBeGreaterThan(50);
    expect(await heading(page)).toBeCloseTo(turned, 1);
  });

  test("the wheel scrolls the page; Ctrl and the wheel zoom in, never out past the start", async ({
    page,
    isMobile,
  }) => {
    test.skip(isMobile, "phones have no wheel");
    await ready(page);
    const { x, y } = await canvasMiddle(page);
    await page.mouse.move(x, y);
    await page.mouse.wheel(0, 300);
    await expect.poll(() => page.evaluate(() => window.scrollY)).toBeGreaterThan(50);
    expect(await zoom(page)).toBe(1);
    await page.evaluate(() => {
      window.scrollTo({ top: 0, behavior: "instant" });
    });
    await expect.poll(() => page.evaluate(() => window.scrollY)).toBe(0);
    await page.mouse.move(x, y);
    await page.keyboard.down("Control");
    await page.mouse.wheel(0, -200);
    await expect.poll(() => zoom(page)).toBeGreaterThan(1.05);
    for (let turn = 0; turn < 10; turn++) await page.mouse.wheel(0, 400);
    await page.keyboard.up("Control");
    await expect.poll(() => zoom(page)).toBe(1);
  });

  // Peter, 2026-12-04: in the sky on a phone, the controls covered most of the
  // mountain. On phones they sit on the photo's faded foot, below the mountain,
  // with the caption moved down clear of them.
  test("on a phone the controls sit below the mountain, clear of the caption", async ({ page }) => {
    const width = page.viewportSize()?.width ?? 0;
    test.skip(width >= PHONE_WIDEST_PX, "wider screens keep them in the sky");
    await ready(page);
    const slot = await page.locator("#satellite-slot").boundingBox();
    const controls = await page.locator("#mountain-controls").boundingBox();
    const caption = await page.locator("#satellite-dates").boundingBox();
    if (slot === null || controls === null || caption === null) throw new Error("not laid out");
    expect(controls.y).toBeGreaterThan(slot.y + slot.height * 0.6);
    expect(controls.y + controls.height).toBeLessThanOrEqual(caption.y);
  });

  test("each route layer shows and hides, credited", async ({ page }) => {
    await ready(page);
    const before = await mountain(page).screenshot();
    await page.getByRole("button", { name: "Routes" }).click();
    await page.getByRole("checkbox", { name: /Loowit Trail/ }).check();
    await expect(mountain(page)).toHaveAttribute("data-layers", "loowit");
    await expect(page.locator("#routes-credit")).toHaveText(
      "Most trails and roads: U.S. Forest Service.",
    );
    await expect.poll(async () => (await mountain(page).screenshot()).equals(before)).toBe(false);
    await page.getByRole("checkbox", { name: /Loowit Trail/ }).uncheck();
    await expect(mountain(page)).toHaveAttribute("data-layers", "");
    await expect(page.locator("#routes-credit")).toBeHidden();
    await page.keyboard.press("Escape");
    await expect(page.locator("#routes-panel")).toBeHidden();
  });
});

// Without WebGL the still stays, with its dates and credit, and no controls.
test.describe("without WebGL", () => {
  test("the header keeps the still with its date line and credit", async ({ page }) => {
    await page.addInitScript(() => {
      const proto = HTMLCanvasElement.prototype;
      const original: unknown = Reflect.get(proto, "getContext");
      Reflect.set(proto, "getContext", function (this: HTMLCanvasElement, ...args: unknown[]) {
        if (String(args[0]).startsWith("webgl")) return null;
        return Reflect.apply(original as (...rest: unknown[]) => unknown, this, args);
      });
    });
    await page.goto(MAIN);
    const header = page.getByRole("banner");
    await expect(header).toContainText("Mostly from the satellite pass on Dec 2.");
    await expect(header.getByRole("img", { name: /latest clear satellite passes/ })).toBeVisible();
    await expect(page.locator("#satellite-image")).not.toHaveClass(/opacity-0/);
    await expect(page.locator("#mountain-controls")).toBeHidden();
    await expect(page.locator("#mountain-3d canvas")).toHaveCount(0);
  });
});

// Holds layout 4's picker (ADR-0020) and Peter's rule for it (Q-0019): it
// lists only mountains that have a page, never one still to come. On phones
// and iPad the first tab names the mountain and opens a sheet of them; on
// desktop the same list sits above "On this page".
const DESKTOP_MENU_FROM_PX = 1024; // Tailwind's lg, where the side menu shows
test.describe("the mountain picker", () => {
  test("on phones and iPad the first tab opens the mountains, this one marked", async ({
    page,
  }) => {
    const width = page.viewportSize()?.width ?? 0;
    test.skip(width >= DESKTOP_MENU_FROM_PX, "desktop lists them beside the page");
    const tabs = page.getByRole("navigation", { name: "Sections" }).getByRole("listitem");
    await expect(tabs).toHaveCount(5);
    await expect(tabs.first()).toContainText("St. Helens");
    await tabs.first().getByRole("button", { name: "Mountains, on St. Helens" }).click();
    const sheet = page.getByRole("dialog", { name: "Mountains" });
    await expect(sheet).toBeVisible();
    await expect(sheet.getByRole("listitem")).toHaveCount(LIVE_MOUNTAINS.length);
    const here = sheet.getByRole("link", { name: /Mount St\. Helens/ });
    await expect(here).toHaveAttribute("aria-current", "page");
    await expect(here).toContainText("You're here");
    await expect(sheet).not.toContainText(/later/i);
    await sheet.getByRole("button", { name: "Close" }).click();
    await expect(sheet).toBeHidden();
  });

  test("on desktop the Mountains list sits above the sections, this one marked", async ({
    page,
  }) => {
    const width = page.viewportSize()?.width ?? 0;
    test.skip(width < DESKTOP_MENU_FROM_PX, "phones and iPad use the first tab");
    const list = page.getByRole("navigation", { name: "Mountains" });
    await expect(list).toBeVisible();
    await expect(list.getByRole("listitem")).toHaveCount(LIVE_MOUNTAINS.length);
    await expect(list.getByRole("link", { name: "St. Helens" })).toHaveAttribute(
      "aria-current",
      "page",
    );
    await expect(list).not.toContainText(/later/i);
    await expect(page.getByRole("navigation", { name: "On this page" })).toBeVisible();
  });
});
