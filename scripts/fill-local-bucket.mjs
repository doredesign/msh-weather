// Fills the local copy of the R2 bucket that `wrangler dev` serves /data/ from
// (ADR-0007), so the site can be viewed with its Worker before or between
// refreshes. Always local: it passes --local, so it can never write to the
// real bucket. Reads the old page's saved data by default, or a folder given
// as the first argument (for example a refresh run's output), and the parts
// the page reads (plan 11): the folder's own parts/ when a run made them,
// otherwise split from its data.json and forecast.json by the pipeline's own
// msh-parts (src/scripts/refreshParts.ts), with the station readings (plan 14)
// from the folder's parts/ or else the browser tests' sample. The satellite
// view's files (the still, the two top-down photos and their JSON) come from
// that folder when it has all of them, otherwise from the browser tests'
// sample (e2e/fixtures/, from a real run on 2026-12-04); the share image
// likewise. The ground data (past seasons and the 3D view's files, kept in
// the bucket, not git; plan 08, B2) comes from the local mirror r2/ when it
// holds it, otherwise past seasons from the old page's saved data and the 3D
// view's files from the tests' made-up mountain.
// Usage: node scripts/fill-local-bucket.mjs [folder]
import { execFileSync } from "node:child_process";
import { existsSync, mkdtempSync, rmSync } from "node:fs";
import { tmpdir } from "node:os";
import { dirname, join, resolve } from "node:path";
import { fileURLToPath } from "node:url";

import {
  MOUNTAIN_ID,
  R2_BUCKET,
  R2_MIRROR_FOLDER,
  TERRAIN_FILE,
  TERRAIN_ROOT,
} from "../src/lib/groundSettings.ts";
import { refreshParts } from "../src/scripts/refreshParts.ts";

const root = resolve(dirname(fileURLToPath(import.meta.url)), "..");
const BUCKET = R2_BUCKET;
const JSON_TYPE = "application/json";
const FILES = [
  { file: "data.json", type: JSON_TYPE },
  { file: "forecast.json", type: JSON_TYPE },
];
const WEBP_TYPE = "image/webp";
const SATELLITE_FILES = [
  { file: "satellite.webp", type: WEBP_TYPE },
  { file: "satellite-map-1920.webp", type: WEBP_TYPE },
  { file: "satellite-map-960.webp", type: WEBP_TYPE },
  { file: "satellite.json", type: JSON_TYPE },
];
// The share image (plan 07), from the folder when a run made one, otherwise
// the sample: a share image made from the same run and the saved data.
const SHARE_IMAGE_FILE = { file: "share.jpg", type: "image/jpeg" };
const SATELLITE_SAMPLE = join(root, "e2e", "fixtures");
const from = resolve(process.argv[2] ?? join(root, "reference", "artifact-2026-12-02"));
const wrangler = join(root, "node_modules", ".bin", "wrangler");
const hasSatellite = SATELLITE_FILES.every(({ file }) => existsSync(join(from, file)));
const satelliteFrom = hasSatellite ? from : SATELLITE_SAMPLE;
const work = mkdtempSync(join(tmpdir(), "msh-parts-"));
const parts = refreshParts(from, work).map(({ key, path }) => ({ key, path, type: JSON_TYPE }));
const puts = [
  ...FILES.map((entry) => ({ ...entry, folder: from })),
  ...parts,
  ...SATELLITE_FILES.map((entry) => ({ ...entry, folder: satelliteFrom })),
  {
    ...SHARE_IMAGE_FILE,
    folder: existsSync(join(from, SHARE_IMAGE_FILE.file)) ? from : SATELLITE_SAMPLE,
  },
  ...groundPuts(),
];

// Each ground file with its key in the bucket, from r2/ when it is there.
function groundPuts() {
  const mirror = join(root, R2_MIRROR_FOLDER);
  const terrainKey = (name) => `${TERRAIN_ROOT}${MOUNTAIN_ID}/${name}`;
  const pick = (key, fallback) => (existsSync(join(mirror, key)) ? join(mirror, key) : fallback);
  const terrainSample = join(root, "e2e", "fixtures", "terrain");
  const types = { [TERRAIN_FILE.HEIGHTS]: "application/octet-stream" };
  return [
    {
      key: "climo.json",
      path: pick("climo.json", join(root, "reference", "artifact-2026-12-02", "climo.json")),
      type: JSON_TYPE,
    },
    ...Object.values(TERRAIN_FILE).map((name) => ({
      key: terrainKey(name),
      path: pick(terrainKey(name), join(terrainSample, name)),
      type: types[name] ?? JSON_TYPE,
    })),
  ];
}

for (const put of puts) {
  const key = put.key ?? put.file;
  const path = put.path ?? join(put.folder, put.file);
  if (!existsSync(path)) throw new Error(`fill-local-bucket: ${path} does not exist`);
  execFileSync(
    wrangler,
    [
      "r2",
      "object",
      "put",
      `${BUCKET}/${key}`,
      "--local",
      "--file",
      path,
      "--content-type",
      put.type,
    ],
    { cwd: root, stdio: ["ignore", "ignore", "inherit"] },
  );
  console.error(`${new Date().toISOString()} put ${key} from ${path} into the local ${BUCKET}`);
}
rmSync(work, { recursive: true, force: true });
