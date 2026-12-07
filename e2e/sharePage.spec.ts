// The share image's page (plan 07), which scripts/share-image.mjs screenshots
// each refresh. Fixed data as in page.spec.ts: this run's JSON from the old
// page's saved files, the satellite view from e2e/fixtures/, the 3D view's
// ground from the made-up mountain in e2e/fixtures/terrain/. The image is only
// ever made in Chrome at 1200 by 630, so only the desktop project runs it.

import { dirname, join } from "node:path";
import { fileURLToPath } from "node:url";

import { expect, type Page, test } from "@playwright/test";

import { MOUNTAIN_ID } from "../src/lib/groundSettings";
import { SATELLITE_MAP_FILE } from "../src/lib/settings";
import { SHARE_IMAGE } from "../src/lib/shareImageSettings";
import { TERRAIN_DIRECTORY } from "./stHelensPage";

const HERE = dirname(fileURLToPath(import.meta.url));
const REFERENCE = join(HERE, "..", "reference", "artifact-2026-12-02");
const FIXTURES = join(HERE, "fixtures");
const JSON_TYPE = "application/json";
const WEBP_TYPE = "image/webp";
const SHARE_URL = `/${SHARE_IMAGE.PATH}`;
const STATE = SHARE_IMAGE.STATE_ATTRIBUTE;
const DRAW_TIMEOUT_MS = 20_000;

async function serveFixedData(page: Page): Promise<void> {
  for (const file of ["data.json", "forecast.json", "climo.json"]) {
    await page.route(`**/data/${MOUNTAIN_ID}/${file}`, async (route) => {
      await route.fulfill({ path: join(REFERENCE, file), contentType: JSON_TYPE });
    });
  }
  const satellite = [
    { file: "satellite.json", contentType: JSON_TYPE },
    { file: SATELLITE_MAP_FILE.LARGE, contentType: WEBP_TYPE },
  ];
  for (const { file, contentType } of satellite) {
    await page.route(`**/data/${MOUNTAIN_ID}/${file}*`, async (route) => {
      await route.fulfill({ path: join(FIXTURES, file), contentType });
    });
  }
  await page.route(`**/${TERRAIN_DIRECTORY}*`, async (route) => {
    const name = new URL(route.request().url()).pathname.split("/").at(-1) ?? "";
    await route.fulfill({ path: join(FIXTURES, "terrain", name) });
  });
}

test.use({ viewport: { width: SHARE_IMAGE.WIDTH, height: SHARE_IMAGE.HEIGHT } });

test.beforeEach(async ({ page }, testInfo) => {
  test.skip(testInfo.project.name !== "desktop", "the share image is made in Chrome only");
  await serveFixedData(page);
});

test("draws the mountain and the day's words, all inside the 1200 by 630 frame", async ({
  page,
}) => {
  await page.goto(SHARE_URL);
  await expect(page.locator("html")).toHaveAttribute(STATE, SHARE_IMAGE.READY, {
    timeout: DRAW_TIMEOUT_MS,
  });
  await expect(page.locator("#mountain-3d canvas")).toHaveCount(1);
  const card = page.locator("#share-card");
  await expect(card).toContainText("Mount St. Helens snow and weather");
  await expect(card).toContainText("Marble Mountain");
  await expect(card).toContainText("Not enough snow");
  await expect(card).toContainText("Dec 2, 2:56 PM");
  // The Copernicus legal notice asks for it on modified data (Q-0011).
  await expect(page.locator("#share-credit")).toHaveText(
    "Contains modified Copernicus Sentinel data 2026",
  );
  for (const id of ["share-refreshed", "share-depth", "share-verdict", "share-credit"]) {
    const box = await page.locator(`#${id}`).boundingBox();
    if (box === null) throw new Error(`#${id} is not drawn`);
    expect(box.x).toBeGreaterThanOrEqual(0);
    expect(box.y).toBeGreaterThanOrEqual(0);
    expect(box.x + box.width).toBeLessThanOrEqual(SHARE_IMAGE.WIDTH);
    expect(box.y + box.height).toBeLessThanOrEqual(SHARE_IMAGE.HEIGHT);
  }
  const pageSize = await page.evaluate(() => ({
    width: document.documentElement.scrollWidth,
    height: document.documentElement.scrollHeight,
  }));
  expect(pageSize).toEqual({ width: SHARE_IMAGE.WIDTH, height: SHARE_IMAGE.HEIGHT });
});

test("is kept out of search results", async ({ page }) => {
  await page.goto(SHARE_URL);
  await expect(page.locator('meta[name="robots"]')).toHaveAttribute("content", "noindex");
});

// A runner without WebGL would otherwise publish a sky with no mountain.
test("says it failed, and why, when the browser has no WebGL", async ({ page }) => {
  await page.addInitScript(() => {
    const proto = HTMLCanvasElement.prototype;
    const original: unknown = Reflect.get(proto, "getContext");
    Reflect.set(proto, "getContext", function (this: HTMLCanvasElement, ...args: unknown[]) {
      if (String(args[0]).startsWith("webgl")) return null;
      return Reflect.apply(original as (...rest: unknown[]) => unknown, this, args);
    });
  });
  await page.goto(SHARE_URL);
  const html = page.locator("html");
  await expect(html).toHaveAttribute(STATE, SHARE_IMAGE.FAILED);
  await expect(html).toHaveAttribute(SHARE_IMAGE.ERROR_ATTRIBUTE, /no WebGL 2/);
});

test("says it failed when no satellite view has been published", async ({ page }) => {
  await page.route(`**/data/${MOUNTAIN_ID}/satellite.json*`, async (route) => {
    await route.fulfill({ status: 404 });
  });
  await page.goto(SHARE_URL);
  await expect(page.locator("html")).toHaveAttribute(SHARE_IMAGE.ERROR_ATTRIBUTE, /HTTP 404/);
});
