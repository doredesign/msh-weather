// The two mountains' pages as the build works them out, for the unit tests:
// Mount St. Helens as it is live, and Mount Hood from its config (not yet
// live), with the names a test uses for their keys taken from the configs.

import hood from "../../../mountains/mt-hood.json" with { type: "json" };
import hoodSkyline from "../../../mountains/mt-hood/skyline.json" with { type: "json" };
import { livePageMountain } from "../liveMountains";
import { toMountainConfig } from "../mountainConfig";
import type { PageMountain, PagePark } from "../pageMountain";
import { toPageMountain } from "../pageMountain";

export const ST_HELENS: PageMountain = livePageMountain("mt-st-helens");
export const HOOD_CONFIG = toMountainConfig(hood, "mountains/mt-hood.json");
export const HOOD: PageMountain = toPageMountain(HOOD_CONFIG, {
  viewBox: hoodSkyline.viewBox,
  path: hoodSkyline.d,
  landmarks: hoodSkyline.landmarks,
});

function parkAt(mountain: PageMountain, index: number): PagePark {
  const park = mountain.parks[index];
  if (park === undefined) throw new Error(`${mountain.id} has no sno-park ${String(index)}`);
  return park;
}

const stHelensSeasons = ST_HELENS.seasonal;
if (stHelensSeasons === null) throw new Error("St. Helens has a winter and a summer base");

export const MSH_LEVEL = {
  SUMMIT: ST_HELENS.summitLevel,
  MID: ST_HELENS.midLevel,
  MARBLE: stHelensSeasons.winter,
  BIVOUAC: stHelensSeasons.summer,
} as const;

export const MARBLE = parkAt(ST_HELENS, 0);
export const LONE_BUTTE = parkAt(ST_HELENS, 1);
export const MSH_PARK = { MARBLE: MARBLE.key, LONE_BUTTE: LONE_BUTTE.key } as const;
export const TIMBERLINE = parkAt(HOOD, 0);

// St. Helens' stations by the keys its config gives them.
export const MSH_STATION = {
  PEPPER_CREEK: "pc",
  JUNE_LAKE: "jl",
  SPENCER_MEADOW: "sm",
  SHEEP_CANYON: "sc",
  SURPRISE_LAKES: "sl",
  SWIFT_CREEK: "sw",
} as const;
