// The front door at / (ADR-0020, layout 4; ADR-0024): once two or more
// mountains are live, every one of them by name, north to south, each with
// its snow at the base by kind, on fixed data. With one live mountain there
// is no front door: / forwards to it (page.spec.ts).

import { readFile } from "node:fs/promises";
import { dirname, join } from "node:path";
import { fileURLToPath } from "node:url";

import { expect, test } from "@playwright/test";

import type { SiteData } from "../src/lib/dataShapes";
import { frontDoorSnow } from "../src/lib/frontDoor";
import { MOUNTAIN_ID } from "../src/lib/groundSettings";
import { HAS_FRONT_DOOR, livePageMountain, pickerEntries } from "../src/lib/liveMountains";
import { mainPark } from "../src/lib/pageMountain";
import { mountainPath } from "../src/lib/peakPaths";
import { serveMountain } from "./mountainData";
import { LONE_BUTTE_PATH } from "./stHelensPage";

const REFERENCE_DATA = join(
  dirname(fileURLToPath(import.meta.url)),
  "..",
  "reference",
  "artifact-2026-12-02",
  "data.json",
);

test.skip(!HAS_FRONT_DOOR, "one live mountain: / forwards to it");

// Every live mountain's data.json: St. Helens' reference run, the rest made up.
async function serveEveryMountain(
  page: Parameters<typeof serveMountain>[0],
): Promise<Map<string, SiteData>> {
  const data = new Map<string, SiteData>();
  const stHelens = JSON.parse(await readFile(REFERENCE_DATA, "utf8")) as SiteData;
  data.set(MOUNTAIN_ID, stHelens);
  await page.route(`**/data/${MOUNTAIN_ID}/data.json`, async (route) => {
    await route.fulfill({ json: stHelens });
  });
  for (const entry of pickerEntries().filter((one) => one.id !== MOUNTAIN_ID)) {
    data.set(entry.id, (await serveMountain(page, entry.id)).data);
  }
  return data;
}

test("lists every live mountain north to south, each with its snow at the base", async ({
  page,
}) => {
  const data = await serveEveryMountain(page);
  const response = await page.goto("/");
  expect(response?.status()).toBe(200);
  await expect(page).toHaveURL(/\/$/);
  const rows = page.getByRole("banner").getByRole("listitem");
  const entries = pickerEntries();
  await expect(rows).toHaveCount(entries.length);
  for (const [index, entry] of entries.entries()) {
    const row = rows.nth(index);
    await expect(row.getByRole("link")).toHaveAttribute("href", `/${mountainPath(entry.id)}`);
    await expect(row).toContainText(entry.short);
    const served = data.get(entry.id);
    if (served === undefined) throw new Error(`No data served for ${entry.id}`);
    const snow = frontDoorSnow(mainPark(livePageMountain(entry.id)), served);
    await expect(row).toContainText(snow.line);
    if (snow.depth !== null) await expect(row).toContainText(`${snow.depth}in`);
  }
  await expect(page.locator("#fresh")).toContainText("Refreshed");
  const overflow = await page.evaluate(
    () => document.documentElement.scrollWidth - window.innerWidth,
  );
  expect(overflow).toBe(0);
});

test("opens a mountain's page from its name", async ({ page }) => {
  await serveEveryMountain(page);
  await page.goto("/");
  const [first] = pickerEntries();
  await page.getByRole("link", { name: new RegExp(`^${first?.short ?? ""}`) }).click();
  await expect(page).toHaveURL(new RegExp(`/${mountainPath(first?.id ?? "")}$`));
});

// The old site's "/#lone-butte" link still opens Lone Butte's page.
test("sends the old #lone-butte link to Lone Butte's page", async ({ page }) => {
  await page.goto("/#lone-butte");
  await expect(page).toHaveURL(new RegExp(`/${LONE_BUTTE_PATH}$`));
});
