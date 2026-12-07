// Plan 08, B3, step 1 of the merge: copies every file the live site reads
// from the R2 bucket to its key under Mount St. Helens' id, leaving the old
// keys where they are: data.json at data/mt-st-helens/data.json, the state's
// state/forecast_log.json at state/mt-st-helens/forecast_log.json, and the
// rest the same way. The Worker deployed next serves the new keys, and the
// refresh pushed after it reads and writes them. The old keys are deleted a
// week later, by hand.
//
// Peter runs it: it reads and writes the real bucket (CLAUDE.md). --dry-run
// prints the copies without making them.
//
// Usage: npx tsx src/scripts/ground/copyToMountainKeys.ts [--dry-run]

import { execFileSync } from "node:child_process";
import { mkdtempSync, rmSync } from "node:fs";
import { tmpdir } from "node:os";
import { dirname, join, resolve } from "node:path";
import { fileURLToPath } from "node:url";

import { DATA_CACHE_CONTROL } from "../../lib/dataRoute";
import { LEGACY_DATA_MOUNTAIN_ID, R2_BUCKET } from "../../lib/groundSettings";
import {
  DATA_DIRECTORY,
  DATA_FILE,
  SATELLITE_IMAGE_FILE,
  SATELLITE_MAP_FILE,
} from "../../lib/settings";
import { SHARE_IMAGE } from "../../lib/shareImageSettings";

const ROOT = resolve(dirname(fileURLToPath(import.meta.url)), "../../..");
const WRANGLER = join(ROOT, "node_modules", ".bin", "wrangler");
const DRY_RUN_FLAG = "--dry-run";
export const STATE_DIRECTORY = "state/";
// The workflow's publish step sets these; state is never cached.
const STATE_CACHE_CONTROL = "private, no-store";
const TYPE = { JSON: "application/json", WEBP: "image/webp", JPEG: "image/jpeg" } as const;

interface Copy {
  from: string;
  to: string;
  contentType: string;
  cacheControl: string;
}

const published = (file: string, contentType: string): Copy => ({
  from: file,
  to: `${DATA_DIRECTORY}${LEGACY_DATA_MOUNTAIN_ID}/${file}`,
  contentType,
  cacheControl: DATA_CACHE_CONTROL,
});
const state = (file: string): Copy => ({
  from: `${STATE_DIRECTORY}${file}`,
  to: `${STATE_DIRECTORY}${LEGACY_DATA_MOUNTAIN_ID}/${file}`,
  contentType: TYPE.JSON,
  cacheControl: STATE_CACHE_CONTROL,
});

export const COPIES: readonly Copy[] = [
  published(DATA_FILE.DATA, TYPE.JSON),
  published(DATA_FILE.FORECAST, TYPE.JSON),
  published(DATA_FILE.CLIMO, TYPE.JSON),
  published(DATA_FILE.SATELLITE, TYPE.JSON),
  published(SATELLITE_IMAGE_FILE, TYPE.WEBP),
  published(SATELLITE_MAP_FILE.LARGE, TYPE.WEBP),
  published(SATELLITE_MAP_FILE.SMALL, TYPE.WEBP),
  published(SHARE_IMAGE.FILE, TYPE.JPEG),
  ...["forecast_log.json", "notes.json", "forecasters.json", "source_hashes.json"].map(state),
];

const say = (line: string): void => {
  console.log(`${new Date().toISOString()} ${line}`);
};

function copy(entry: Copy, folder: string, isDryRun: boolean): void {
  const file = join(folder, entry.to.replaceAll("/", "_"));
  const get = ["r2", "object", "get", `${R2_BUCKET}/${entry.from}`, "--file", file, "--remote"];
  const put = [
    ...["r2", "object", "put", `${R2_BUCKET}/${entry.to}`, "--file", file],
    ...["--content-type", entry.contentType, "--cache-control", entry.cacheControl, "--remote"],
  ];
  if (isDryRun) {
    say(`would run: wrangler ${get.join(" ")}`);
    say(`would run: wrangler ${put.join(" ")}`);
    return;
  }
  execFileSync(WRANGLER, get, { stdio: "inherit" });
  execFileSync(WRANGLER, put, { stdio: "inherit" });
  say(`copied ${entry.from} to ${entry.to}`);
}

if (process.argv[1] === fileURLToPath(import.meta.url)) {
  const isDryRun = process.argv.includes(DRY_RUN_FLAG);
  const folder = mkdtempSync(join(tmpdir(), "mountain-keys-"));
  try {
    COPIES.forEach((entry, index) => {
      copy(entry, folder, isDryRun);
      say(`${String(index + 1)} of ${String(COPIES.length)} done`);
    });
  } finally {
    rmSync(folder, { recursive: true, force: true });
  }
}
