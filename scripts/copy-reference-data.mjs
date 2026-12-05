// Copies the old page's data.json and forecast.json (reference/artifact-2026-12-02/)
// into public/data/, so the site can be viewed locally before the refresh job
// exists. Both are gitignored there. Past seasons (climo.json) and the 3D
// view's ground are kept in the R2 bucket: npx tsx src/scripts/ground/fetchGround.ts
// Usage: node scripts/copy-reference-data.mjs
import { copyFileSync, mkdirSync } from "node:fs";
import { dirname, join, resolve } from "node:path";
import { fileURLToPath } from "node:url";

const root = resolve(dirname(fileURLToPath(import.meta.url)), "..");
const from = join(root, "reference", "artifact-2026-12-02");
const to = join(root, "public", "data");
const FILES = ["data.json", "forecast.json"];

mkdirSync(to, { recursive: true });
for (const file of FILES) {
  copyFileSync(join(from, file), join(to, file));
  console.error(`${new Date().toISOString()} copied ${file} to public/data/`);
}
