import { readFileSync } from "node:fs";
import { join } from "node:path";

import { describe, expect, it } from "vitest";

import { MOUNTAIN_ID, MOUNTAIN_IDS } from "./groundSettings";
import { HAS_FRONT_DOOR, LIVE_MOUNTAINS, liveMountain, pickerEntries } from "./liveMountains";
import { mountainPath, parkPath, parkSlug } from "./peakPaths";
import { LONE_BUTTE } from "./testing/mountains";

const MAIN_PAGE_PATH = mountainPath(MOUNTAIN_ID);
const LONE_BUTTE_PATH = LONE_BUTTE.path ?? "";

describe("page paths", () => {
  it("puts a mountain's page at peak/<id>/", () => {
    expect(mountainPath("mt-st-helens")).toBe("peak/mt-st-helens/");
    expect(MAIN_PAGE_PATH).toBe("peak/mt-st-helens/");
  });

  it("makes a sno-park's slug from its name", () => {
    expect(parkSlug("Lone Butte Sno-Park")).toBe("lone-butte");
    expect(parkSlug("Marble Mountain Sno-Park")).toBe("marble-mountain");
    expect(parkSlug("Timberline")).toBe("timberline");
    expect(parkSlug("Cold Springs (Adams)")).toBe("cold-springs-adams");
  });

  it("puts Lone Butte's page under St. Helens', from its config's name", () => {
    const lonebutte = liveMountain(MOUNTAIN_ID).parks[1];
    expect(lonebutte?.name).toBe("Lone Butte Sno-Park");
    expect(parkPath(MOUNTAIN_ID, lonebutte?.name ?? "")).toBe(LONE_BUTTE_PATH);
    expect(LONE_BUTTE_PATH).toBe("peak/mt-st-helens/lone-butte/");
  });
});

describe("live mountains", () => {
  it("are the ones the Worker serves ground data for", () => {
    expect(LIVE_MOUNTAINS.map((mountain) => mountain.id)).toEqual(MOUNTAIN_IDS);
  });

  // Peter, 2026-12-07 (Q-0019): the picker lists only mountains with a page.
  it("are all the picker lists, north to south", () => {
    const byLatitude = [...LIVE_MOUNTAINS].sort((one, two) => two.summit.lat - one.summit.lat);
    expect(pickerEntries().map((entry) => entry.id)).toEqual(byLatitude.map((live) => live.id));
    expect(pickerEntries().map((entry) => [entry.id, entry.short])).toEqual([
      ["mt-rainier", "Rainier"],
      ["mt-adams", "Adams"],
      ["mt-st-helens", "St. Helens"],
      ["mt-hood", "Hood"],
      ["mt-shasta", "Shasta"],
    ]);
  });

  it("refuses a mountain that has no page", () => {
    expect(() => liveMountain("mt-baker")).toThrow("No live mountain mt-baker; live: mt-st-helens");
  });
});

// The front door forwards to the one live mountain until there are two
// (ADR-0024); from then on / is layout 4's front door and has no rule.
function expectedRules(): string[][] {
  const loneButte = [
    ["/lone-butte", `/${LONE_BUTTE_PATH}`, "301"],
    ["/lone-butte/", `/${LONE_BUTTE_PATH}`, "301"],
  ];
  const [only] = MOUNTAIN_IDS;
  return HAS_FRONT_DOOR || only === undefined
    ? loneButte
    : [...loneButte, ["/", `/${mountainPath(only)}`, "302"]];
}

// public/_redirects cannot import the settings, so this holds it to them: the
// old addresses must land on the pages that exist.
describe("the old addresses' redirects", () => {
  const rules = readFileSync(join(import.meta.dirname, "../../public/_redirects"), "utf8")
    .split("\n")
    .filter((line) => line.trim() !== "" && !line.startsWith("#"))
    .map((line) => line.split(/\s+/));

  it("forward Lone Butte's old page for good, and the front door while one mountain is live", () => {
    expect(rules).toEqual(expectedRules());
  });
});
