import { readFileSync } from "node:fs";
import { join } from "node:path";

import { describe, expect, it } from "vitest";

import { MOUNTAIN_ID, MOUNTAIN_IDS } from "./groundSettings";
import { LIVE_MOUNTAINS, liveMountain } from "./liveMountains";
import { mountainPath, parkPath, parkSlug } from "./peakPaths";
import { LONE_BUTTE_PATH, MAIN_PAGE_PATH } from "./settings";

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

  it("refuses a mountain that has no page", () => {
    expect(() => liveMountain("mt-hood")).toThrow("No live mountain mt-hood; live: mt-st-helens");
  });
});

// public/_redirects cannot import the settings, so this holds it to them: the
// old addresses must land on the pages that exist.
describe("the old addresses' redirects", () => {
  const rules = readFileSync(join(import.meta.dirname, "../../public/_redirects"), "utf8")
    .split("\n")
    .filter((line) => line.trim() !== "" && !line.startsWith("#"))
    .map((line) => line.split(/\s+/));

  it("forward Lone Butte's old page for good, and the front door for now", () => {
    expect(rules).toEqual([
      ["/lone-butte", `/${LONE_BUTTE_PATH}`, "301"],
      ["/lone-butte/", `/${LONE_BUTTE_PATH}`, "301"],
      ["/", `/${MAIN_PAGE_PATH}`, "302"],
    ]);
  });
});
