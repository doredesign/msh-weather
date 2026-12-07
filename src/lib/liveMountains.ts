// The mountains that have pages, each read from its config and checked
// (mountainConfig.ts). A config is listed here only once its setup checklist
// is done: a draft such as mountains/mt-hood.json is refused by the reader on
// purpose, so the site never reads every file in mountains/. The ids are
// groundSettings.ts's MOUNTAIN_IDS, which the Worker reads too; a test holds
// the two lists together.

import stHelens from "../../mountains/mt-st-helens.json";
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

// Mountains on plan 08's list without a page yet (Q-0014), shown in the
// picker as later (ADR-0020's layout 4). A mountain leaves this list when its
// config joins CONFIG_FILES. The latitude is the summit's, for the order.
const COMING_MOUNTAINS = [
  { id: "mt-rainier", name: "Mount Rainier", summitLat: 46.853 },
  { id: "mt-adams", name: "Mount Adams", summitLat: 46.202 },
  { id: "mt-hood", name: "Mount Hood", summitLat: 45.3736 },
  { id: "mt-shasta", name: "Mount Shasta", summitLat: 41.4092 },
] as const;

export interface PickerEntry {
  id: string;
  name: string;
  short: string;
  isLive: boolean;
}

// Every mountain the picker lists, north to south, live or later.
export function pickerEntries(): PickerEntry[] {
  const live = LIVE_MOUNTAINS.map((mountain) => ({
    id: mountain.id,
    name: mountain.name,
    summitLat: mountain.summit.lat,
    isLive: true,
  }));
  const liveIds = new Set(live.map((mountain) => mountain.id));
  const coming = COMING_MOUNTAINS.filter((mountain) => !liveIds.has(mountain.id)).map(
    (mountain) => ({ ...mountain, isLive: false }),
  );
  return [...live, ...coming]
    .sort((north, south) => south.summitLat - north.summitLat)
    .map(({ id, name, isLive }) => ({ id, name, short: shortName(name), isLive }));
}
