// The ground data's settings (plan 08, stage B2): the files each mountain's
// setup scripts make once, kept in the R2 bucket under the mountain's id, not
// in git (Q-0018). Apart from settings.ts, which is at its length limit.

import liveMountainIds from "../../mountains/live.json" with { type: "json" };

// The mountain the share image is of (plan 07) and the old /data/ addresses
// answer for; each page reads its own mountain's id from its config (plan 08,
// stage D).
export const MOUNTAIN_ID = "mt-st-helens";
// Every live mountain, from mountains/live.json, the one list the site, the
// Worker and the refresh workflow read (plan 08, stage D).
export const MOUNTAIN_IDS: readonly string[] = liveMountainIds;
// The old /data/<file> addresses, from before each mountain's data had its id
// in the path (plan 08, B3), answer from this mountain's files: links shared
// earlier name /data/share.jpg as their picture. Until the domain moves.
export const LEGACY_DATA_MOUNTAIN_ID = MOUNTAIN_ID;

// The 3D view's files sit at terrain/<id>/<file> in the bucket, and the
// Worker serves them at the same path.
export const TERRAIN_ROOT = "terrain/";
export const TERRAIN_FILE = {
  INFO: "terrain.json",
  HEIGHTS: "heightmap.u16",
  ROUTES: "routes.json",
} as const;

// The bucket the Worker reads (wrangler.jsonc "r2_buckets"), and the local
// folder that mirrors its keys for uploads (gitignored).
export const R2_BUCKET = "msh-weather-data";
export const R2_MIRROR_FOLDER = "r2";
// The kept elevation for the satellite step sits at ground/<id>/, never served.
export const ELEVATION_ROOT = "ground/";

// Remade only when a setup script runs again, so a day is a safe reuse time.
export const GROUND_CACHE_CONTROL = "public, max-age=86400";
