// A refresh's output split into the parts the page reads (plan 11), with the
// pipeline's own split, msh-parts (pipeline/src/pipeline/parts.py), so the
// local bucket and the browser tests get exactly what a refresh publishes.
// Used by scripts/fill-local-bucket.mjs (run by plain Node, so this file
// imports only Node's own modules) and by the browser tests' fixed data
// (e2e/referenceData.ts).
//
// A folder with its own parts/ (a refresh run's output) keeps them. Otherwise
// its data.json and forecast.json are split, with the notes the run used: the
// folder's notes.json and forecasters.json when it has them, or else the
// copies data.json and forecast.json carried until plan 11 (the old page's
// saved files have only those).

import { execFileSync } from "node:child_process";
import {
  copyFileSync,
  existsSync,
  mkdirSync,
  readdirSync,
  readFileSync,
  writeFileSync,
} from "node:fs";
import { dirname, join, resolve } from "node:path";
import { fileURLToPath } from "node:url";

const ROOT = resolve(dirname(fileURLToPath(import.meta.url)), "..", "..");
const PIPELINE = join(ROOT, "pipeline");
const PARTS_FOLDER = "parts";
const STATE_FOLDER = "state";
// The refresh's files, as the pipeline names them (pipeline/src/pipeline/settings.py).
const REFRESH_FILE = { DATA: "data.json", FORECAST: "forecast.json" } as const;
const NOTES_FILE = { REPORTS: "notes.json", FORECASTERS: "forecasters.json" } as const;
// Where data.json and forecast.json carried a copy of each notes file.
const NOTES_COPY = {
  [NOTES_FILE.REPORTS]: { file: REFRESH_FILE.DATA, field: "notes" },
  [NOTES_FILE.FORECASTERS]: { file: REFRESH_FILE.FORECAST, field: "forecasters" },
} as const;
// msh-parts by its function, so this works before its command is installed.
const SPLIT_COMMAND = "from pipeline.parts import main; raise SystemExit(main())";

export interface PartFile {
  // Its key in the bucket and its path under data/: parts/<part>.json.
  key: string;
  path: string;
}

function readObject(path: string): Record<string, unknown> {
  const value: unknown = JSON.parse(readFileSync(path, "utf8"));
  if (typeof value !== "object" || value === null) {
    throw new Error(`Splitting into parts: ${path} is not a JSON object`);
  }
  return value as Record<string, unknown>;
}

function writeNotes(from: string, state: string, name: keyof typeof NOTES_COPY): void {
  const own = join(from, name);
  if (existsSync(own)) {
    copyFileSync(own, join(state, name));
    return;
  }
  const { file, field } = NOTES_COPY[name];
  const copy = readObject(join(from, file))[field];
  if (copy === undefined) {
    throw new Error(`Splitting into parts: ${from} has no ${name} and ${file} has no ${field}`);
  }
  writeFileSync(join(state, name), JSON.stringify(copy));
}

function partsIn(folder: string): PartFile[] {
  return readdirSync(folder)
    .filter((name) => name.endsWith(".json"))
    .map((name) => ({ key: `${PARTS_FOLDER}/${name}`, path: join(folder, name) }));
}

// Each part of the refresh in `from`, split into `work` when it has none.
export function refreshParts(from: string, work: string): PartFile[] {
  const own = join(from, PARTS_FOLDER);
  if (existsSync(own)) return partsIn(own);
  const state = join(work, STATE_FOLDER);
  mkdirSync(state, { recursive: true });
  for (const file of Object.values(REFRESH_FILE)) copyFileSync(join(from, file), join(work, file));
  writeNotes(from, state, NOTES_FILE.REPORTS);
  writeNotes(from, state, NOTES_FILE.FORECASTERS);
  execFileSync(
    "uv",
    [
      "run",
      "--project",
      PIPELINE,
      "--no-sync",
      "python",
      "-c",
      SPLIT_COMMAND,
      work,
      "--state",
      state,
    ],
    { cwd: ROOT, stdio: ["ignore", "ignore", "pipe"] },
  );
  return partsIn(join(work, PARTS_FOLDER));
}
