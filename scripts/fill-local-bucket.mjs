// Fills the local copy of the R2 bucket that `wrangler dev` serves /data/ from
// (ADR-0007), so the site can be viewed with its Worker before or between
// refreshes. Always local: it passes --local, so it can never write to the
// real bucket. Reads the old page's saved data by default, or a folder given
// as the first argument (for example a refresh run's output).
// Usage: node scripts/fill-local-bucket.mjs [folder]
import { execFileSync } from "node:child_process";
import { existsSync } from "node:fs";
import { dirname, join, resolve } from "node:path";
import { fileURLToPath } from "node:url";

const root = resolve(dirname(fileURLToPath(import.meta.url)), "..");
const BUCKET = "msh-weather-data";
const FILES = ["data.json", "forecast.json"];
const CONTENT_TYPE = "application/json";
const from = resolve(process.argv[2] ?? join(root, "reference", "artifact-2026-12-02"));
const wrangler = join(root, "node_modules", ".bin", "wrangler");

for (const file of FILES) {
  const path = join(from, file);
  if (!existsSync(path)) throw new Error(`fill-local-bucket: ${path} does not exist`);
  execFileSync(
    wrangler,
    [
      "r2",
      "object",
      "put",
      `${BUCKET}/${file}`,
      "--local",
      "--file",
      path,
      "--content-type",
      CONTENT_TYPE,
    ],
    { cwd: root, stdio: ["ignore", "ignore", "inherit"] },
  );
  console.error(`${new Date().toISOString()} put ${file} from ${from} into the local ${BUCKET}`);
}
