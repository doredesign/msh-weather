// Fixed data for the browser tests: every request for this run's parts is
// answered from the old page's saved files (reference/artifact-2026-12-02/),
// split into parts by the pipeline's own msh-parts (src/scripts/refreshParts.ts)
// once per test worker, with the station readings (plan 14) from
// fixtures/stations.json.gz, real readings as of that same saved refresh;
// past seasons from the same folder, the satellite view
// from a real run's files (fixtures/, 2026-12-04), and the 3D view's ground
// from a made-up mountain (fixtures/terrain/), never live data. A spec may
// change any part as it needs (plan 09's reported depths, which the saved data
// predates; a field the refresh left out, plan 11; a part held back).

import { mkdtempSync, readFileSync } from "node:fs";
import { tmpdir } from "node:os";
import { dirname, join } from "node:path";
import { fileURLToPath } from "node:url";

import type { Page } from "@playwright/test";

import { PART, PART_FILE } from "../src/lib/dataParts";
import type {
  BivouacPart,
  EstimatePart,
  ForecastPart,
  NotesPart,
  StationsPart,
} from "../src/lib/dataShapes";
import { SATELLITE_MAP_FILE, TERRAIN_DIRECTORY } from "../src/lib/settings";
import { refreshParts } from "../src/scripts/refreshParts";

export const REFERENCE = join(
  dirname(fileURLToPath(import.meta.url)),
  "..",
  "reference",
  "artifact-2026-12-02",
);
export const FIXTURES = join(dirname(fileURLToPath(import.meta.url)), "fixtures");
const CLIMO_FILE = "climo.json";
const JSON_TYPE = "application/json";
export const SATELLITE_FILES = [
  { file: "satellite.json", contentType: JSON_TYPE },
  { file: "satellite.webp", contentType: "image/webp" },
  { file: SATELLITE_MAP_FILE.LARGE, contentType: "image/webp" },
  { file: SATELLITE_MAP_FILE.SMALL, contentType: "image/webp" },
] as const;
export const NOT_FOUND = 404;

// The saved files' parts, split once per worker.
const SAVED_PARTS = new Map(
  refreshParts(REFERENCE, mkdtempSync(join(tmpdir(), "msh-e2e-parts-"))).map(({ key, path }) => [
    key,
    path,
  ]),
);

function savedPart(part: string): unknown {
  const path = SAVED_PARTS.get(part);
  if (path === undefined) throw new Error(`The saved files split into no ${part}`);
  return JSON.parse(readFileSync(path, "utf8"));
}

// Each part as a spec needs it; a change may leave a field out or put in a
// value the contract refuses, as a refresh or newer data can, so it returns
// the part loosely typed.
export interface PartChanges {
  estimate?: (part: EstimatePart) => unknown;
  forecast?: (part: ForecastPart) => unknown;
  notes?: (part: NotesPart) => unknown;
  bivouac?: (part: BivouacPart) => unknown;
  stations?: (part: StationsPart) => unknown;
}
export type EstimateChange = NonNullable<PartChanges["estimate"]>;

// The saved part, or the saved part as `change` makes it.
async function servePart(
  page: Page,
  file: string,
  change: ((saved: unknown) => unknown) | undefined,
): Promise<void> {
  await page.route(`**/data/${file}`, async (route) => {
    const saved = savedPart(file);
    await route.fulfill({
      body: JSON.stringify(change === undefined ? saved : change(saved)),
      contentType: JSON_TYPE,
    });
  });
}

export async function serveReferenceData(page: Page, changes: PartChanges = {}): Promise<void> {
  const { estimate, forecast, notes, bivouac, stations } = changes;
  await servePart(
    page,
    PART_FILE[PART.ESTIMATE],
    estimate && ((saved) => estimate(saved as EstimatePart)),
  );
  await servePart(
    page,
    PART_FILE[PART.FORECAST],
    forecast && ((saved) => forecast(saved as ForecastPart)),
  );
  await servePart(page, PART_FILE[PART.NOTES], notes && ((saved) => notes(saved as NotesPart)));
  await servePart(
    page,
    PART_FILE[PART.BIVOUAC],
    bivouac && ((saved) => bivouac(saved as BivouacPart)),
  );
  await servePart(
    page,
    PART_FILE[PART.STATIONS],
    stations && ((saved) => stations(saved as StationsPart)),
  );
  await page.route(`**/data/${CLIMO_FILE}`, async (route) => {
    await route.fulfill({ path: join(REFERENCE, CLIMO_FILE), contentType: JSON_TYPE });
  });
  for (const { file, contentType } of SATELLITE_FILES) {
    await page.route(`**/data/${file}*`, async (route) => {
      await route.fulfill({ path: join(FIXTURES, file), contentType });
    });
  }
  await page.route(`**/${TERRAIN_DIRECTORY}*`, async (route) => {
    const name = new URL(route.request().url()).pathname.split("/").at(-1) ?? "";
    await route.fulfill({ path: join(FIXTURES, "terrain", name) });
  });
}

// A part the page cannot fetch, as when a request fails.
export async function servePartMissing(page: Page, file: string): Promise<void> {
  await page.route(`**/data/${file}`, async (route) => {
    await route.fulfill({ status: NOT_FOUND });
  });
}
