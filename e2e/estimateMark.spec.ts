// Plan 09 in a real browser: the give or take chip beside the sno-park's
// estimate opens how the number was worked out (ADR-0025), and reported depths
// show as rings on the season chart. The saved data predates reported depths,
// so each test adds a `basis` to it before it is served; without one the page
// must look as it did before.

import { expect, type Locator, type Page, test } from "@playwright/test";

import type { BasisReport, BasisStation, EstimatePart, ParkData } from "../src/lib/dataShapes";
import { ESTIMATE_WAY, REPORT_SOURCE, REPORT_STATUS } from "../src/lib/reportSettings";
import { PARK, type ParkKey } from "../src/lib/settings";
import { VERDICT } from "../src/lib/verdict";
import { type EstimateChange, serveReferenceData } from "./referenceData";

// The day the saved data was made (reference/artifact-2026-12-02/).
const SAVED_DATA_PAGE = "/?today=2026-12-02";
const LONE_BUTTE_PAGE = "/lone-butte/?today=2026-12-02";
const FS_URL = "https://www.fs.usda.gov/r06/giffordpinchot/recreation/sno-park-marble-mountain";
const MSHI_URL = "https://www.mshinstitute.org/current-conditions";
const CHIP_NAME = /^Give or take/;
const OPEN = "true";
const CLOSED = "false";

const STATIONS: BasisStation[] = [
  { key: "jl", name: "June Lake", depth_in: 6, time_utc: "2026-12-02 20:00Z" },
  { key: "pc", name: "Pepper Creek", depth_in: 2, time_utc: "2026-12-02 20:00Z" },
];

function report(overrides: Partial<BasisReport>): BasisReport {
  return {
    source: REPORT_SOURCE.FOREST_SERVICE,
    date: "2026-12-01",
    depth_in: 5,
    phrase: "about 5 inches of snow at Marble Mountain",
    url: FS_URL,
    formula_then_in: 1.5,
    change_in: 0,
    status: REPORT_STATUS.USED,
    ...overrides,
  };
}

// The saved data with one sno-park's fields changed.
function withPark(data: EstimatePart, key: ParkKey, changes: Partial<ParkData>): EstimatePart {
  return { ...data, parks: { ...data.parks, [key]: { ...data.parks[key], ...changes } } };
}

// The Forest Service's Dec 1 report, carried forward unchanged: 5 in. The
// Institute's Nov 26 report lost to it.
const usableReport: EstimateChange = (data) => {
  const institute = report({
    source: REPORT_SOURCE.MSHI,
    date: "2026-11-26",
    depth_in: 2,
    url: MSHI_URL,
    formula_then_in: 0,
    change_in: 1.5,
    status: REPORT_STATUS.OLDER,
  });
  return withPark(data, PARK.MARBLE, {
    now: 5,
    verdict: VERDICT.THIN,
    basis: {
      way: ESTIMATE_WAY.REPORT,
      formula_in: 1.5,
      stations: STATIONS,
      reports: [report({}), institute],
    },
    reported_depths: [
      { source: REPORT_SOURCE.MSHI, date: "2026-11-26", depth_in: 2 },
      { source: REPORT_SOURCE.FOREST_SERVICE, date: "2026-12-01", depth_in: 5 },
    ],
  });
};

// A Forest Service report from Nov 20, too old to use: the formula stands.
const oldReport: EstimateChange = (data) =>
  withPark(data, PARK.MARBLE, {
    basis: {
      way: ESTIMATE_WAY.FORMULA,
      formula_in: 1.5,
      stations: STATIONS,
      reports: [report({ date: "2026-11-20", status: REPORT_STATUS.TOO_OLD })],
    },
    reported_depths: [{ source: REPORT_SOURCE.FOREST_SERVICE, date: "2026-11-20", depth_in: 5 }],
  });

// Lone Butte by the formula alone, with no report at all.
const loneButteFormula: EstimateChange = (data) =>
  withPark(data, PARK.LONE_BUTTE, {
    basis: {
      way: ESTIMATE_WAY.FORMULA,
      formula_in: 1.3,
      stations: [{ key: "sm", name: "Spencer Meadow", depth_in: 2, time_utc: "2026-12-02 20:00Z" }],
      reports: [],
    },
  });

// The same, with Surprise Lakes' newest depth refused (ADR-0035).
const loneButteLeftOut: EstimateChange = (data) =>
  withPark(data, PARK.LONE_BUTTE, {
    basis: {
      way: ESTIMATE_WAY.FORMULA,
      formula_in: 1.3,
      stations: [
        { key: "sm", name: "Spencer Meadow", depth_in: 2, time_utc: "2026-12-02 20:00Z" },
        { key: "sl", name: "Surprise Lakes", depth_in: 4, time_utc: "2026-12-02 08:00Z" },
        { key: "pc", name: "Pepper Creek", depth_in: 2, time_utc: "2026-12-02 20:00Z" },
      ],
      reports: [],
      left_out: [
        { key: "sl", name: "Surprise Lakes", depth_in: 84, time_utc: "2026-12-02 20:00Z" },
      ],
    },
  });

async function openPage(page: Page, change: EstimateChange | undefined, path = SAVED_DATA_PAGE) {
  await serveReferenceData(page, change === undefined ? {} : { estimate: change });
  await page.goto(path);
  // The data has loaded once the header has its readouts.
  await expect(page.getByRole("banner")).toContainText(/Not enough|Thin/);
}

const headerChip = (page: Page): Locator =>
  page.getByRole("banner").getByRole("button", { name: CHIP_NAME });

async function panelOf(chip: Locator): Promise<Locator> {
  const id = await chip.getAttribute("aria-controls");
  expect(id).not.toBeNull();
  return chip.page().locator(`#${id ?? ""}`);
}

// A tap on a touch screen, a click with a mouse.
async function press(chip: Locator, hasTouch: boolean): Promise<void> {
  await (hasTouch ? chip.tap() : chip.click());
}

// Holds the page as it was for data written before reported depths.
test("shows no chip and no reported depth key when the data has no basis", async ({ page }) => {
  await openPage(page, undefined);
  await expect(page.getByRole("button", { name: CHIP_NAME })).toHaveCount(0);
  await expect(page.getByText("Depth reported at the sno-park")).toBeHidden();
});

// Holds the rule on the page: a usable report is the number shown, and the
// panel says where it came from, what the stations did since, and what was not used.
test("a usable report is the number shown, and the chip says how", async ({ page, hasTouch }) => {
  await openPage(page, usableReport);
  await expect(page.getByRole("banner")).toContainText("Marble Mountain5inThin");
  const chip = headerChip(page);
  await expect(chip).toHaveAccessibleName("Give or take 8 in: how 5 in was worked out");
  await press(chip, hasTouch);
  const panel = await panelOf(chip);
  await expect(panel).toBeVisible();
  await expect(panel).toContainText("Forest Service, Dec 1: about 5 in.");
  await expect(panel).toContainText(
    "Since then the SNOTEL stations nearby (June Lake and Pepper Creek) show the snow about the same.",
  );
  await expect(panel).toContainText(
    "Not used: Mount St. Helens Institute, Nov 26: about 2 in. A newer report was used.",
  );
  await expect(panel).toContainText("Give or take 8 in. Not a measurement.");
  await expect(panel.getByRole("link", { name: "Forest Service" })).toHaveAttribute("href", FS_URL);
  // ADR-0025: the source's own words never reach the page.
  await expect(panel).not.toContainText("inches of snow");
});

test("an old report leaves the formula in charge, and the chip says why", async ({
  page,
  hasTouch,
}) => {
  await openPage(page, oldReport);
  const chip = headerChip(page);
  await press(chip, hasTouch);
  const panel = await panelOf(chip);
  await expect(panel).toContainText("Worked out by a formula from the SNOTEL stations nearby");
  await expect(panel).toContainText(
    "Not used: Forest Service, Nov 20: about 5 in. More than a week old.",
  );
});

// Holds the chip's controls: a second press and a press outside close it, and
// on a computer Escape closes it and gives focus back to the chip.
test("the chip opens and closes by tap, click and keyboard", async ({ page, hasTouch }) => {
  await openPage(page, usableReport);
  const chip = headerChip(page);
  const panel = await panelOf(chip);
  await press(chip, hasTouch);
  await expect(chip).toHaveAttribute("aria-expanded", OPEN);
  await expect(panel).toBeVisible();
  await (hasTouch ? page.touchscreen.tap(5, 5) : page.mouse.click(5, 5));
  await expect(chip).toHaveAttribute("aria-expanded", CLOSED);
  await expect(panel).toBeHidden();
  await press(chip, hasTouch);
  await expect(panel).toBeVisible();
  await (hasTouch ? chip.tap({ force: true }) : chip.click({ force: true }));
  await expect(panel).toBeHidden();
  await chip.focus();
  await page.keyboard.press("Enter");
  await expect(chip).toHaveAttribute("aria-expanded", OPEN);
  await page.keyboard.press("Escape");
  await expect(chip).toHaveAttribute("aria-expanded", CLOSED);
  await expect(chip).toBeFocused();
});

// Holds the chip in the snow depth section, where the give or take is the chip.
test("the snow depth section's give or take opens the same note", async ({ page, hasTouch }) => {
  await openPage(page, usableReport);
  const section = page.locator("#sec-season");
  const chip = section.getByRole("button", { name: CHIP_NAME });
  await expect(chip).toHaveText("give or take 8 in");
  await chip.scrollIntoViewIfNeeded();
  await press(chip, hasTouch);
  await expect(await panelOf(chip)).toContainText("Forest Service, Dec 1: about 5 in.");
});

// Holds the rings: reported depths get a key entry on the sno-park's chart.
test("reported depths show in the season chart's key", async ({ page }) => {
  await openPage(page, usableReport);
  await expect(page.getByText("Depth reported at the sno-park")).toBeVisible();
});

test("Lone Butte's page has the chip too", async ({ page, hasTouch }) => {
  await openPage(page, loneButteFormula, LONE_BUTTE_PAGE);
  const chip = headerChip(page);
  await expect(chip).toHaveAccessibleName("Give or take 7 in: how 1 in was worked out");
  await press(chip, hasTouch);
  await expect(await panelOf(chip)).toContainText("No recent depth report from the sno-park.");
});

// Holds the left out depth to the note: nothing outside it mentions one.
test("a station depth that was left out is named only inside the note", async ({
  page,
  hasTouch,
}) => {
  await openPage(page, loneButteLeftOut, LONE_BUTTE_PAGE);
  const words = page.getByText("Likely a sensor error.");
  await expect(words.filter({ visible: true })).toHaveCount(0);
  const chip = headerChip(page);
  await press(chip, hasTouch);
  await expect(await panelOf(chip)).toContainText(
    "Not used: Surprise Lakes 84 in (Wed 12:00 PM). Likely a sensor error.",
  );
  await expect(words.filter({ visible: true })).toHaveCount(1);
});

// The page's teal focus ring (--color-cyan-dim in light mode).
const PAGE_RING = "rgb(14, 116, 144)";

// Below Tailwind's sm breakpoint (40rem) the note is a bottom sheet.
const PHONE_WIDEST_PX = 640;

const isPhone = (page: Page): boolean => (page.viewportSize()?.width ?? 0) < PHONE_WIDEST_PX;

const outlineOf = async (element: Locator): Promise<string> =>
  await element.evaluate((node) => getComputedStyle(node).outlineColor);

// Holds the ring inside the note: the header turns focus rings white for the
// sky, and the note is a white box inside the header.
test("the note's link keeps the page's focus ring inside the header", async ({ page }) => {
  test.skip(isPhone(page), "on phones the note is a sheet, checked below");
  await openPage(page, usableReport);
  const chip = headerChip(page);
  // By keyboard throughout, so the link's focus counts as keyboard focus.
  await chip.focus();
  await page.keyboard.press("Enter");
  const link = (await panelOf(chip)).getByRole("link", { name: "Forest Service" });
  await link.focus();
  await expect(link).toBeFocused();
  expect(await outlineOf(link)).toBe(PAGE_RING);
});

test("on a phone the note's sheet takes focus and keeps the page's ring", async ({ page }) => {
  test.skip(!isPhone(page), "wider screens open the note as a popover, checked above");
  await openPage(page, usableReport);
  const chip = headerChip(page);
  await chip.focus();
  await page.keyboard.press("Enter");
  const panel = await panelOf(chip);
  const close = panel.getByRole("button", { name: "Close" });
  await expect(close).toBeFocused();
  await page.keyboard.press("Tab");
  const link = panel.getByRole("link", { name: "Forest Service" });
  await expect(link).toBeFocused();
  expect(await outlineOf(link)).toBe(PAGE_RING);
});
