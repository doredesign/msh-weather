// The share image's page (plan 07), which scripts/share-image.mjs screenshots
// each refresh. Fixed data as in page.spec.ts: this run's estimate part from
// the old page's saved files (referenceData.ts), the satellite view from e2e/fixtures/, the 3D view's
// ground from the made-up mountain in e2e/fixtures/terrain/. The image is only
// ever made in Chrome at 1200 by 630, so only the desktop project runs it.

import { expect, test } from "@playwright/test";

import { PART, PART_FILE } from "../src/lib/dataParts";
import { SHARE_IMAGE } from "../src/lib/shareImageSettings";
import { servePartMissing, serveReferenceData } from "./referenceData";

const SHARE_URL = `/${SHARE_IMAGE.PATH}`;
const STATE = SHARE_IMAGE.STATE_ATTRIBUTE;
const DRAW_TIMEOUT_MS = 20_000;

test.use({ viewport: { width: SHARE_IMAGE.WIDTH, height: SHARE_IMAGE.HEIGHT } });

test.beforeEach(async ({ page }, testInfo) => {
  test.skip(testInfo.project.name !== "desktop", "the share image is made in Chrome only");
  await serveReferenceData(page);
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
  await page.route("**/data/satellite.json*", async (route) => {
    await route.fulfill({ status: 404 });
  });
  await page.goto(SHARE_URL);
  await expect(page.locator("html")).toHaveAttribute(SHARE_IMAGE.ERROR_ATTRIBUTE, /HTTP 404/);
});

// The share page reads the estimate part (plan 11); without it there is no
// number to show, so nothing is published.
test("says it failed when the estimate part cannot be fetched", async ({ page }) => {
  await servePartMissing(page, PART_FILE[PART.ESTIMATE]);
  await page.goto(SHARE_URL);
  await expect(page.locator("html")).toHaveAttribute(
    SHARE_IMAGE.ERROR_ATTRIBUTE,
    /parts\/estimate\.json: HTTP 404/,
  );
});
