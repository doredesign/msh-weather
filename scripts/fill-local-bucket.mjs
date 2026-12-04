// Fills the local copy of the R2 bucket that `wrangler dev` serves /data/ from
// (ADR-0007), so the site can be viewed with its Worker before or between
// refreshes. Always local: it passes --local, so it can never write to the
// real bucket. Reads the old page's saved data by default, or a folder given
// as the first argument (for example a refresh run's output). The satellite
// view's files (the still, the two top-down photos and their JSON) come from
// that folder when it has all of them, otherwise from the browser tests'
// sample (e2e/fixtures/, from a real run on 2026-12-04).
// Usage: node scripts/fill-local-bucket.mjs [folder]
import { execFileSync } from "node:child_process";
import { existsSync } from "node:fs";
import { dirname, join, resolve } from "node:path";
import { fileURLToPath } from "node:url";

const root = resolve(dirname(fileURLToPath(import.meta.url)), "..");
const BUCKET = "msh-weather-data";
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
const SATELLITE_SAMPLE = join(root, "e2e", "fixtures");
const from = resolve(process.argv[2] ?? join(root, "reference", "artifact-2026-12-02"));
const wrangler = join(root, "node_modules", ".bin", "wrangler");
const hasSatellite = SATELLITE_FILES.every(({ file }) => existsSync(join(from, file)));
const satelliteFrom = hasSatellite ? from : SATELLITE_SAMPLE;
const puts = [
  ...FILES.map((entry) => ({ ...entry, folder: from })),
  ...SATELLITE_FILES.map((entry) => ({ ...entry, folder: satelliteFrom })),
];

for (const { file, type, folder } of puts) {
  const path = join(folder, file);
  if (!existsSync(path)) throw new Error(`fill-local-bucket: ${path} does not exist`);
  execFileSync(
    wrangler,
    ["r2", "object", "put", `${BUCKET}/${file}`, "--local", "--file", path, "--content-type", type],
    { cwd: root, stdio: ["ignore", "ignore", "inherit"] },
  );
  console.error(`${new Date().toISOString()} put ${file} from ${folder} into the local ${BUCKET}`);
}
