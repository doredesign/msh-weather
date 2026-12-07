// The mountains that have pages, each read from its config and checked
// (mountainConfig.ts). A config is listed here only once its setup checklist
// is done: a draft such as mountains/mt-hood.json is refused by the reader on
// purpose, so the site never reads every file in mountains/. The live ids
// are mountains/live.json (groundSettings.ts's MOUNTAIN_IDS); this table only
// finds each one's config, and a test holds the two together.

import adams from "../../mountains/mt-adams.json" with { type: "json" };
import adamsSkyline from "../../mountains/mt-adams/skyline.json" with { type: "json" };
import hood from "../../mountains/mt-hood.json" with { type: "json" };
import hoodSkyline from "../../mountains/mt-hood/skyline.json" with { type: "json" };
import rainier from "../../mountains/mt-rainier.json" with { type: "json" };
import rainierSkyline from "../../mountains/mt-rainier/skyline.json" with { type: "json" };
import shasta from "../../mountains/mt-shasta.json" with { type: "json" };
import shastaSkyline from "../../mountains/mt-shasta/skyline.json" with { type: "json" };
import stHelens from "../../mountains/mt-st-helens.json" with { type: "json" };
import stHelensSkyline from "../../mountains/mt-st-helens/skyline.json" with { type: "json" };
import type { MountainConfig } from "./mountainConfig";
import { toMountainConfig } from "./mountainConfig";
import type { PageMountain, SkylineDrawing } from "./pageMountain";
import { shortName, toPageMountain } from "./pageMountain";

const CONFIG_FILES: Readonly<Record<string, unknown>> = {
  "mt-st-helens": stHelens,
  "mt-hood": hood,
  "mt-rainier": rainier,
  "mt-adams": adams,
  "mt-shasta": shasta,
};
// Each live mountain's header skyline, mountains/<id>/skyline.json.
const SKYLINE_FILES: Readonly<Record<string, { viewBox: string; d: string; landmarks: object }>> = {
  "mt-st-helens": stHelensSkyline,
  "mt-hood": hoodSkyline,
  "mt-rainier": rainierSkyline,
  "mt-adams": adamsSkyline,
  "mt-shasta": shastaSkyline,
};

export const LIVE_MOUNTAINS: readonly MountainConfig[] = Object.entries(CONFIG_FILES).map(
  ([id, raw]) => {
    const config = toMountainConfig(raw, `mountains/${id}.json`);
    if (config.id !== id) {
      throw new Error(`mountains/${id}.json says its id is ${config.id}`);
    }
    return config;
  },
);

export function liveMountain(mountainId: string): MountainConfig {
  const found = LIVE_MOUNTAINS.find((mountain) => mountain.id === mountainId);
  if (found === undefined) {
    throw new Error(
      `No live mountain ${mountainId}; live: ${LIVE_MOUNTAINS.map((live) => live.id).join(", ")}`,
    );
  }
  return found;
}

export interface PickerEntry {
  id: string;
  name: string;
  short: string;
}

// The mountains the picker lists, north to south: only the ones with a page
// (Peter, 2026-12-07, Q-0019), never one still to come.
export function pickerEntries(): PickerEntry[] {
  return [...LIVE_MOUNTAINS]
    .sort((north, south) => south.summit.lat - north.summit.lat)
    .map((mountain) => ({ id: mountain.id, name: mountain.name, short: shortName(mountain.name) }));
}

export function liveSkyline(mountainId: string): SkylineDrawing {
  const file = SKYLINE_FILES[mountainId];
  if (file === undefined) throw new Error(`No skyline for live mountain ${mountainId}`);
  return {
    viewBox: file.viewBox,
    path: file.d,
    landmarks: file.landmarks as SkylineDrawing["landmarks"],
  };
}

// What the page's browser script needs about its mountain (pageMountain.ts).
export function livePageMountain(mountainId: string): PageMountain {
  return toPageMountain(liveMountain(mountainId), liveSkyline(mountainId));
}

// The front door shows only once two or more mountains are live (ADR-0024).
export const HAS_FRONT_DOOR = LIVE_MOUNTAINS.length > 1;
