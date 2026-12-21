// Copies the old page's data.json and forecast.json (reference/artifact-2026-12-02/)
// into public/data/, and the parts the page reads (plan 11) into
// public/data/parts/, so the site can be viewed with `npm run dev`, which has
// no Worker and no bucket. The parts are split from those two files by the
// pipeline's own msh-parts, with the browser tests' sample station readings
// (src/scripts/refreshParts.ts; it needs `uv` and the pipeline's environment).
// All of it is gitignored there. Past seasons (climo.json) and the 3D
// view's ground are kept in the R2 bucket: npx tsx src/scripts/ground/fetchGround.ts
// Usage: node scripts/copy-reference-data.mjs
import { copyFileSync, mkdirSync, mkdtempSync, rmSync } from "node:fs";
import { tmpdir } from "node:os";
import { dirname, join, resolve } from "node:path";
import { fileURLToPath } from "node:url";

import { refreshParts } from "../src/scripts/refreshParts.ts";

const root = resolve(dirname(fileURLToPath(import.meta.url)), "..");
const from = join(root, "reference", "artifact-2026-12-02");
const to = join(root, "public", "data");
const FILES = ["data.json", "forecast.json"];
const log = (message) => console.error(`${new Date().toISOString()} ${message}`);

mkdirSync(to, { recursive: true });
for (const file of FILES) {
  copyFileSync(join(from, file), join(to, file));
  log(`copied ${file} to public/data/`);
}
const work = mkdtempSync(join(tmpdir(), "msh-parts-"));
for (const { key, path } of refreshParts(from, work)) {
  mkdirSync(dirname(join(to, key)), { recursive: true });
  copyFileSync(path, join(to, key));
  log(`copied ${key} to public/data/`);
}
rmSync(work, { recursive: true, force: true });
