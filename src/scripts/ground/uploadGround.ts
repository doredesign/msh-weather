// Uploads the ground data in r2/ to the R2 bucket, each file at the key its
// path names (plan 08, stage B2): r2/terrain/<id>/ (the 3D view's files, which
// the Worker serves), r2/ground/<id>/ (the satellite step's elevation, never
// served) and r2/data/<id>/climo.json (past seasons, plan 08, B3). First it checks every mountain's
// 3D view files (src/lib/terrainChecks.ts) and uploads nothing if one fails.
//
// Peter runs it: it writes to the real bucket (CLAUDE.md). A session may run
// it with --dry-run, which checks and prints the uploads without making them.
//
// Usage: npx tsx src/scripts/ground/uploadGround.ts [--dry-run]

import { execFileSync } from "node:child_process";
import { readdirSync, readFileSync, statSync } from "node:fs";
import { dirname, extname, join, relative, resolve, sep } from "node:path";
import { fileURLToPath } from "node:url";

import { R2_BUCKET, R2_MIRROR_FOLDER, TERRAIN_ROOT } from "../../lib/groundSettings";
import type { Ground } from "../../lib/mountain3d";
import { TERRAIN_FILE } from "../../lib/settings";
import { terrainProblems } from "../../lib/terrainChecks";
import { decodeHeights, parseRoutes, parseTerrainInfo } from "../../lib/terrainFiles";

const ROOT = resolve(dirname(fileURLToPath(import.meta.url)), "../../..");
const MIRROR = join(ROOT, R2_MIRROR_FOLDER);
const WRANGLER = join(ROOT, "node_modules", ".bin", "wrangler");
const DRY_RUN_FLAG = "--dry-run";
const CONTENT_TYPE: Record<string, string> = {
  ".json": "application/json",
  ".u16": "application/octet-stream",
  ".gz": "application/gzip",
};

const say = (line: string): void => {
  console.log(`${new Date().toISOString()} ${line}`);
};

function filesUnder(folder: string): string[] {
  return readdirSync(folder, { withFileTypes: true }).flatMap((entry) => {
    const path = join(folder, entry.name);
    return entry.isDirectory() ? filesUnder(path) : [path];
  });
}

function terrainProblemsIn(folder: string): string[] {
  const readJson = (name: string): unknown => JSON.parse(readFileSync(join(folder, name), "utf8"));
  const info = parseTerrainInfo(readJson(TERRAIN_FILE.INFO));
  const bytes = readFileSync(join(folder, TERRAIN_FILE.HEIGHTS));
  const buffer = bytes.buffer.slice(bytes.byteOffset, bytes.byteOffset + bytes.byteLength);
  const ground: Ground = { info, heights: decodeHeights(buffer, info) };
  return terrainProblems(ground, parseRoutes(readJson(TERRAIN_FILE.ROUTES)));
}

function checkTerrain(): void {
  const terrainRoot = join(MIRROR, TERRAIN_ROOT);
  const mountains = readdirSync(terrainRoot).filter((name) =>
    statSync(join(terrainRoot, name)).isDirectory(),
  );
  const problems = mountains.flatMap((id) =>
    terrainProblemsIn(join(terrainRoot, id)).map((problem) => `${id}: ${problem}`),
  );
  if (problems.length > 0) {
    throw new Error(
      `Not uploading: the 3D view's files fail their checks:\n${problems.join("\n")}`,
    );
  }
  say(`checked the 3D view's files of ${mountains.join(", ")}`);
}

function upload(path: string, isDryRun: boolean): void {
  const key = relative(MIRROR, path).split(sep).join("/");
  const contentType = CONTENT_TYPE[extname(path)];
  if (contentType === undefined)
    throw new Error(`Uploading ${key}: no content type for ${extname(path)}`);
  const args = ["r2", "object", "put", `${R2_BUCKET}/${key}`, "--file", path];
  const command = [...args, "--content-type", contentType, "--remote"];
  if (isDryRun) {
    say(`would run: wrangler ${command.join(" ")}`);
    return;
  }
  execFileSync(WRANGLER, command, { stdio: "inherit" });
  say(`uploaded ${key} (${String(Math.round(statSync(path).size / 1024))} KB)`);
}

const isDryRun = process.argv.includes(DRY_RUN_FLAG);
checkTerrain();
const files = filesUnder(MIRROR);
say(`${isDryRun ? "would upload" : "uploading"} ${String(files.length)} files to ${R2_BUCKET}`);
files.forEach((path, index) => {
  upload(path, isDryRun);
  say(`${String(index + 1)} of ${String(files.length)} done`);
});
