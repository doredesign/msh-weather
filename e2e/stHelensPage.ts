// Mount St. Helens' page as the build works it out from its config (plan 08,
// stage D), for the specs that check it: its address, Lone Butte's, the 3D
// view's files and its summit level's id.

import { MOUNTAIN_ID } from "../src/lib/groundSettings";
import { livePageMountain } from "../src/lib/liveMountains";
import { mountainPath } from "../src/lib/peakPaths";
import { terrainDirectory } from "../src/lib/settings";

export const ST_HELENS = livePageMountain(MOUNTAIN_ID);
export const MAIN_PAGE_PATH = mountainPath(MOUNTAIN_ID);
export const LONE_BUTTE_PATH = ST_HELENS.parks.find((park) => park.path !== null)?.path ?? "";
export const TERRAIN_DIRECTORY = terrainDirectory(MOUNTAIN_ID);
export const LEVEL = { SUMMIT: ST_HELENS.summitLevel } as const;
