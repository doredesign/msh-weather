// Every live mountain's page besides St. Helens' (page.spec.ts has it), on
// fixed data (mountainData.ts), at all three widths (plan 08, stage D). Each
// page follows its own config: its name, its base's snow by kind (ADR-0018),
// and no climbing season, Bivouac or second sno-park unless its config has
// them. Mount Hood's own run checks the nearest station's words exactly.

import { expect, type Page, test } from "@playwright/test";

import { baseReadout, hasSnowDepth, standInLead } from "../src/lib/baseSnow";
import { baseNoun } from "../src/lib/format";
import { MOUNTAIN_ID, MOUNTAIN_IDS } from "../src/lib/groundSettings";
import { livePageMountain } from "../src/lib/liveMountains";
import { SNOW_KIND } from "../src/lib/mountainConfigShape";
import { siteTitle } from "../src/lib/mountainWords";
import { mainPark } from "../src/lib/pageMountain";
import { mountainPath } from "../src/lib/peakPaths";
import { BASE_NOUN } from "../src/lib/settings";
import { HOOD_ID, serveMountain } from "./mountainData";

const OTHER_MOUNTAINS = MOUNTAIN_IDS.filter((id) => id !== MOUNTAIN_ID);
const TODAY = "?today=2026-12-07";

async function horizontalOverflow(page: Page): Promise<number> {
  return await page.evaluate(() => document.documentElement.scrollWidth - window.innerWidth);
}

for (const mountainId of OTHER_MOUNTAINS) {
  const mountain = livePageMountain(mountainId);
  const park = mainPark(mountain);

  test.describe(`${mountain.name}'s page`, () => {
    test("follows its own mountain, with its base's snow by kind", async ({ page }) => {
      const errors: string[] = [];
      page.on("pageerror", (error) => errors.push(error.message));
      const { data } = await serveMountain(page, mountainId);
      await page.goto(`/${mountainPath(mountainId)}${TODAY}`);
      await expect(page).toHaveTitle(siteTitle(mountain));
      const readout = baseReadout(park, data);
      const header = page.getByRole("banner");
      await expect(header).toContainText(`${readout.name}${readout.big}`);
      await expect(header).toContainText(readout.note);
      // A season switch only where a winter and a climbing season's base exist.
      await expect(page.getByRole("group", { name: "Show the page for" })).toHaveCount(
        mountain.seasonal === null ? 0 : 1,
      );
      await expect(page.locator("#biv-callout")).toBeEmpty();
      const depth = page.locator("#sec-season");
      if (hasSnowDepth(mountain, park)) {
        await expect(depth).toBeVisible();
        const sub = page.locator("#season-sub");
        if (park.kind === SNOW_KIND.MEASURED) {
          await expect(sub).toContainText(`Measured depth at ${park.name} now`);
          await expect(sub).toContainText(`SNOTEL, the station at ${park.shortName}.`);
          // Paradise is the base, not a sno-park (configs session, 2026-12-07).
          if (baseNoun(park.name) === BASE_NOUN.BASE)
            await expect(sub).not.toContainText("sno-park");
        } else {
          await expect(sub).toContainText(standInLead(park).trim());
        }
      } else {
        // No base depth and no station near: no snow depth section at all.
        await expect(depth).toBeHidden();
        await expect(page.getByRole("heading", { name: "SNOTEL stations nearby" })).toHaveCount(0);
      }
      expect(await horizontalOverflow(page)).toBe(0);
      expect(errors).toEqual([]);
    });
  });
}

// ADR-0018 on Mount Hood: Timberline has no station, so the page names the
// Mt Hood Test Site station, says how far and how much lower it is, and shows
// its depth as the station's, never as Timberline's, with no verdict.
test.describe("Mount Hood's page", () => {
  test.skip(!MOUNTAIN_IDS.includes(HOOD_ID), "Hood is not live yet (mountains/live.json)");

  test.beforeEach(async ({ page }) => {
    await serveMountain(page, HOOD_ID);
    await page.goto(`/${mountainPath(HOOD_ID)}${TODAY}`);
  });

  test("names the nearest station in the header, with how far and how much lower", async ({
    page,
  }) => {
    const header = page.getByRole("banner");
    await expect(header.getByRole("heading", { level: 1 })).toHaveText(
      "Mount Hood snow and weather",
    );
    await expect(header).toContainText("Mt Hood Test Site6in0.7 mi away, 559 ft lower");
    await expect(header).not.toContainText(/Timberline\s*\d/);
    await expect(header).not.toContainText(/Good|Fair|Thin|Not enough/);
  });

  test("charts the station's depth, saying it stands in for Timberline", async ({ page }) => {
    await expect(page.locator("#season-sub")).toContainText(
      "No station at Timberline Sno-Park; the nearest is Mt Hood Test Site, 0.7 mi away, 559 ft lower.",
    );
    const picker = page.getByLabel("Show");
    await expect(picker).toHaveValue("mt-hood-test-site");
    await expect(picker.locator("optgroup")).toHaveCount(1);
    await expect(page.locator("#season-key-line")).toHaveText("Measured depth");
  });

  test("explains the forecast, with no estimate, calibration or verdicts", async ({ page }) => {
    const more = page.locator("#sec-more");
    await expect(more).toContainText("How the forecast works");
    await expect(more).not.toContainText("How the estimate works");
    await expect(page.locator("#cal")).toHaveCount(0);
    await expect(more).toContainText("SNOTEL stations nearby");
    await expect(more).toContainText(
      "the summit (11,235 ft), mid-mountain (8,540 ft), the base (Timberline Lodge at 5,939 ft) and each sno-park",
    );
    await expect(page.locator("#stations")).toContainText("Nearest to Timberline");
  });

  test("has no season switch, no Bivouac and no second sno-park link", async ({ page }) => {
    const header = page.getByRole("banner");
    await expect(header.getByRole("button", { name: "Climbing season" })).toHaveCount(0);
    await expect(header.getByRole("link", { name: /Sno-Park/ })).toHaveCount(0);
    await expect(page.locator("#basesw")).toBeEmpty();
  });
});
