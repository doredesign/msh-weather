// A new mountain's first state in the R2 bucket (plan 08, stage D): the
// refresh's state job refuses to start from a missing file, on purpose, so a
// mountain joining mountains/live.json needs its four state files under
// state/<id>/ first: an empty forecast log, an empty notes list for each of
// its sno-parks, an empty forecasters list and no source hashes yet.
//
// It refuses to write if any of the four is already in the bucket, so it can
// never overwrite a mountain's real state. Peter runs it once per mountain
// (it writes to the real bucket, CLAUDE.md); --dry-run prints the files and
// the uploads without making them.
//
// Usage: npx tsx src/scripts/ground/seedMountainState.ts <mountain id> [--dry-run]

import { execFileSync, spawnSync } from "node:child_process";
import { mkdtempSync, readFileSync, rmSync, writeFileSync } from "node:fs";
import { tmpdir } from "node:os";
import { dirname, join, resolve } from "node:path";
import { fileURLToPath } from "node:url";

import { R2_BUCKET } from "../../lib/groundSettings";
import type { MountainConfig } from "../../lib/mountainConfig";
import { toMountainConfig } from "../../lib/mountainConfig";
import { STATE_DIRECTORY } from "./copyToMountainKeys";

const ROOT = resolve(dirname(fileURLToPath(import.meta.url)), "../../..");
const WRANGLER = join(ROOT, "node_modules", ".bin", "wrangler");
const DRY_RUN_FLAG = "--dry-run";
const JSON_TYPE = "application/json";
// The workflow's publish step writes the state with this; it is never cached.
const STATE_CACHE_CONTROL = "private, no-store";

// The state files and the shapes the pipeline reads (note_store.py, forecast.py).
export const STATE_FILE = {
  FORECAST_LOG: "forecast_log.json",
  NOTES: "notes.json",
  FORECASTERS: "forecasters.json",
  SOURCE_HASHES: "source_hashes.json",
} as const;
const FORECASTERS_LIST = "items";

// Each state file's first content, for this mountain.
export function seedStateFiles(config: MountainConfig): Record<string, unknown> {
  return {
    [STATE_FILE.FORECAST_LOG]: { forecasts: {}, obs: {} },
    [STATE_FILE.NOTES]: Object.fromEntries(config.parks.map((park) => [park.key, []])),
    [STATE_FILE.FORECASTERS]: { [FORECASTERS_LIST]: [] },
    [STATE_FILE.SOURCE_HASHES]: {},
  };
}

export function stateKey(mountainId: string, file: string): string {
  return `${STATE_DIRECTORY}${mountainId}/${file}`;
}

const say = (line: string): void => {
  console.log(`${new Date().toISOString()} ${line}`);
};

function isInBucket(key: string): boolean {
  const get = ["r2", "object", "get", `${R2_BUCKET}/${key}`, "--pipe", "--remote"];
  return spawnSync(WRANGLER, get, { stdio: "ignore" }).status === 0;
}

function seed(mountainId: string, isDryRun: boolean): void {
  const file = join(ROOT, "mountains", `${mountainId}.json`);
  const config = toMountainConfig(JSON.parse(readFileSync(file, "utf8")), file);
  const files = seedStateFiles(config);
  const keys = Object.keys(files).map((name) => stateKey(config.id, name));
  if (!isDryRun) {
    const there = keys.filter(isInBucket);
    if (there.length > 0) {
      throw new Error(`Not seeding ${config.id}: already in the bucket: ${there.join(", ")}`);
    }
  }
  const folder = mkdtempSync(join(tmpdir(), "seed-state-"));
  try {
    for (const [name, content] of Object.entries(files)) {
      const path = join(folder, name);
      writeFileSync(path, `${JSON.stringify(content)}\n`);
      const put = ["r2", "object", "put", `${R2_BUCKET}/${stateKey(config.id, name)}`];
      const options = ["--file", path, "--content-type", JSON_TYPE];
      const command = [...put, ...options, "--cache-control", STATE_CACHE_CONTROL, "--remote"];
      if (isDryRun) {
        say(`would put ${JSON.stringify(content)}: wrangler ${command.join(" ")}`);
        continue;
      }
      execFileSync(WRANGLER, command, { stdio: "inherit" });
      say(`seeded ${stateKey(config.id, name)}`);
    }
  } finally {
    rmSync(folder, { recursive: true, force: true });
  }
}

if (process.argv[1] === fileURLToPath(import.meta.url)) {
  const mountainId = process.argv[2];
  if (mountainId === undefined || mountainId.startsWith("--")) {
    throw new Error(
      "usage: npx tsx src/scripts/ground/seedMountainState.ts <mountain id> [--dry-run]",
    );
  }
  seed(mountainId, process.argv.includes(DRY_RUN_FLAG));
}
