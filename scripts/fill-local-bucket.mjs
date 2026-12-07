// Fills the local copy of the R2 bucket that `wrangler dev` serves /data/ and
// /terrain/ from (ADR-0007), for every live mountain (mountains/live.json),
// each file at its key under the mountain's id (data/<id>/, terrain/<id>/;
// plan 08, B3), so the site can be viewed with its Worker before or between
// refreshes. Always local: it passes --local, so it can never write to the
// real bucket.
//
// The refresh's files (data.json, forecast.json and the satellite view) come
// from the folder given as the first argument: one subfolder per mountain id,
// as a local run of every mountain writes them (out/<id>/). Without a folder,
// or for St. Helens without a subfolder of its own, St. Helens' come from the
// folder itself or the old page's saved data. A mountain with no satellite
// view of its own gets the browser tests' sample (e2e/fixtures/), and the
// share image is St. Helens' (plan 07). The ground data (past seasons and the
// 3D view's files, kept in the bucket, not git; plan 08, B2) comes from the
// local mirror r2/ when it holds it, otherwise St. Helens' past seasons from
// the old page's saved data and the 3D view's files from the tests' made-up
// mountain. A mountain with neither its refresh files nor its past seasons is
// an error naming what is missing.
//
// Usage: node scripts/fill-local-bucket.mjs [folder]
import { execFileSync } from "node:child_process";
import { existsSync } from "node:fs";
import { dirname, join, resolve } from "node:path";
import { fileURLToPath } from "node:url";

import {
  MOUNTAIN_ID,
  MOUNTAIN_IDS,
  R2_BUCKET,
  R2_MIRROR_FOLDER,
  TERRAIN_FILE,
  TERRAIN_ROOT,
} from "../src/lib/groundSettings.ts";

const root = resolve(dirname(fileURLToPath(import.meta.url)), "..");
const REFERENCE = join(root, "reference", "artifact-2026-12-02");
const SATELLITE_SAMPLE = join(root, "e2e", "fixtures");
const TERRAIN_SAMPLE = join(root, "e2e", "fixtures", "terrain");
const MIRROR = join(root, R2_MIRROR_FOLDER);
// St. Helens' past seasons sat at the mirror's root before plan 08, B3.
const OLD_CLIMO = join(MIRROR, "climo.json");
const wrangler = join(root, "node_modules", ".bin", "wrangler");

const JSON_TYPE = "application/json";
const WEBP_TYPE = "image/webp";
const REFRESH_FILES = [
  { file: "data.json", type: JSON_TYPE },
  { file: "forecast.json", type: JSON_TYPE },
];
const SATELLITE_FILES = [
  { file: "satellite.webp", type: WEBP_TYPE },
  { file: "satellite-map-1920.webp", type: WEBP_TYPE },
  { file: "satellite-map-960.webp", type: WEBP_TYPE },
  { file: "satellite.json", type: JSON_TYPE },
];
const SHARE_IMAGE_FILE = { file: "share.jpg", type: "image/jpeg" };
const CLIMO_FILE = "climo.json";
const HEIGHTS_TYPE = "application/octet-stream";

const given = process.argv[2] === undefined ? null : resolve(process.argv[2]);
const say = (line) => {
  console.error(`${new Date().toISOString()} ${line}`);
};
const firstThere = (paths) => paths.find((path) => path !== null && existsSync(path)) ?? null;
const dataKey = (id, file) => `data/${id}/${file}`;

// The folder a mountain's refresh files come from, or null if it has none.
function refreshFolder(id) {
  const own = given === null ? null : join(given, id);
  if (own !== null && existsSync(join(own, REFRESH_FILES[0].file))) return own;
  if (id !== MOUNTAIN_ID) return null;
  return given !== null && existsSync(join(given, REFRESH_FILES[0].file)) ? given : REFERENCE;
}

function putsFor(id) {
  const folder = refreshFolder(id);
  if (folder === null) {
    throw new Error(
      `fill-local-bucket: no data.json for ${id}: give a folder holding ${id}/data.json`,
    );
  }
  const hasSatellite = SATELLITE_FILES.every(({ file }) => existsSync(join(folder, file)));
  const climo = firstThere([
    join(MIRROR, dataKey(id, CLIMO_FILE)),
    id === MOUNTAIN_ID ? OLD_CLIMO : null,
    id === MOUNTAIN_ID ? join(REFERENCE, CLIMO_FILE) : null,
  ]);
  if (climo === null) {
    throw new Error(
      `fill-local-bucket: no past seasons for ${id} in ${R2_MIRROR_FOLDER}/${dataKey(id, CLIMO_FILE)}`,
    );
  }
  const terrainKey = (name) => `${TERRAIN_ROOT}${id}/${name}`;
  return [
    ...REFRESH_FILES.map(({ file, type }) => ({
      key: dataKey(id, file),
      path: join(folder, file),
      type,
    })),
    ...SATELLITE_FILES.map(({ file, type }) => ({
      key: dataKey(id, file),
      path: join(hasSatellite ? folder : SATELLITE_SAMPLE, file),
      type,
    })),
    { key: dataKey(id, CLIMO_FILE), path: climo, type: JSON_TYPE },
    ...Object.values(TERRAIN_FILE).map((name) => ({
      key: terrainKey(name),
      path: firstThere([join(MIRROR, terrainKey(name)), join(TERRAIN_SAMPLE, name)]),
      type: name === TERRAIN_FILE.HEIGHTS ? HEIGHTS_TYPE : JSON_TYPE,
    })),
  ];
}

function shareImagePut() {
  const own = join(refreshFolder(MOUNTAIN_ID), SHARE_IMAGE_FILE.file);
  return {
    key: dataKey(MOUNTAIN_ID, SHARE_IMAGE_FILE.file),
    path: existsSync(own) ? own : join(SATELLITE_SAMPLE, SHARE_IMAGE_FILE.file),
    type: SHARE_IMAGE_FILE.type,
  };
}

const puts = [...MOUNTAIN_IDS.flatMap(putsFor), shareImagePut()];
puts.forEach((put, index) => {
  if (put.path === null || !existsSync(put.path)) {
    throw new Error(`fill-local-bucket: ${String(put.path)} does not exist`);
  }
  const args = ["r2", "object", "put", `${R2_BUCKET}/${put.key}`, "--local", "--file", put.path];
  execFileSync(wrangler, [...args, "--content-type", put.type], {
    cwd: root,
    stdio: ["ignore", "ignore", "inherit"],
  });
  const where = `(${String(index + 1)} of ${String(puts.length)})`;
  say(`put ${put.key} from ${put.path} into the local ${R2_BUCKET} ${where}`);
});
