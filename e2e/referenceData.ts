// Fixed data for the browser tests: every request for this run's JSON is
// answered from the old page's saved files (reference/artifact-2026-12-02/),
// the satellite view from a real run's files (fixtures/, 2026-12-04), and the
// 3D view's ground from a made-up mountain (fixtures/terrain/), never live data.
// A spec may serve its own version of the saved data.json (plan 09's
// reported depths, which the saved data predates).

import { readFile } from "node:fs/promises";
import { dirname, join } from "node:path";
import { fileURLToPath } from "node:url";

import type { Page } from "@playwright/test";

import type { SiteData } from "../src/lib/dataShapes";
import { SATELLITE_MAP_FILE, TERRAIN_DIRECTORY } from "../src/lib/settings";

export const REFERENCE = join(
  dirname(fileURLToPath(import.meta.url)),
  "..",
  "reference",
  "artifact-2026-12-02",
);
export const FIXTURES = join(dirname(fileURLToPath(import.meta.url)), "fixtures");
const DATA_FILE = "data.json";
const OTHER_DATA_FILES = ["forecast.json", "climo.json"] as const;
const JSON_TYPE = "application/json";
export const SATELLITE_FILES = [
  { file: "satellite.json", contentType: JSON_TYPE },
  { file: "satellite.webp", contentType: "image/webp" },
  { file: SATELLITE_MAP_FILE.LARGE, contentType: "image/webp" },
  { file: SATELLITE_MAP_FILE.SMALL, contentType: "image/webp" },
] as const;
export const NOT_FOUND = 404;

export type DataChange = (data: SiteData) => SiteData;

export async function serveReferenceData(page: Page, change?: DataChange): Promise<void> {
  await page.route(`**/data/${DATA_FILE}`, async (route) => {
    if (change === undefined) {
      await route.fulfill({ path: join(REFERENCE, DATA_FILE), contentType: JSON_TYPE });
      return;
    }
    const data = JSON.parse(await readFile(join(REFERENCE, DATA_FILE), "utf8")) as SiteData;
    await route.fulfill({ body: JSON.stringify(change(data)), contentType: JSON_TYPE });
  });
  for (const file of OTHER_DATA_FILES) {
    await page.route(`**/data/${file}`, async (route) => {
      await route.fulfill({ path: join(REFERENCE, file), contentType: JSON_TYPE });
    });
  }
  for (const { file, contentType } of SATELLITE_FILES) {
    await page.route(`**/data/${file}*`, async (route) => {
      await route.fulfill({ path: join(FIXTURES, file), contentType });
    });
  }
  await page.route(`**/${TERRAIN_DIRECTORY}*`, async (route) => {
    const name = new URL(route.request().url()).pathname.split("/").at(-1) ?? "";
    await route.fulfill({ path: join(FIXTURES, "terrain", name) });
  });
}
