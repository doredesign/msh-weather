// The mountains that have pages, each read from its config and checked
// (mountainConfig.ts). A config is listed here only once its setup checklist
// is done: a draft such as mountains/mt-hood.json is refused by the reader on
// purpose, so the site never reads every file in mountains/. The live ids
// are mountains/live.json (groundSettings.ts's MOUNTAIN_IDS); this table only
// finds each one's config, and a test holds the two together.

import stHelens from "../../mountains/mt-st-helens.json" with { type: "json" };
import type { MountainConfig } from "./mountainConfig";
import { toMountainConfig } from "./mountainConfig";

const CONFIG_FILES: Readonly<Record<string, unknown>> = {
  "mt-st-helens": stHelens,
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

// The name a tab or a list has room for: "Mount Hood" is "Hood".
const MOUNT_PREFIX = /^Mount /;
export function shortName(mountainName: string): string {
  return mountainName.replace(MOUNT_PREFIX, "");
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
