// Real refreshes on hand, split into parts as msh-parts splits them
// (pipeline/src/pipeline/parts_settings.py, plan 11's table): the golden
// refresh, the old page's saved files and the live files of 2026-12-17. For
// the tests of the data contract and of the page's reading of the parts.

import { readFileSync } from "node:fs";
import { dirname, join } from "node:path";
import { fileURLToPath } from "node:url";
import { gunzipSync } from "node:zlib";

import { PART, PART_FIELD, type PartId } from "../dataParts";
import { DATA_FILE } from "../settings";

export type Json = Record<string, unknown>;

export const ROOT = join(dirname(fileURLToPath(import.meta.url)), "..", "..", "..");
const GOLDEN = join(ROOT, "pipeline", "tests", "fixtures", "golden");
const STATE = join(ROOT, "pipeline", "tests", "fixtures", "state");
const REFERENCE = join(ROOT, "reference", "artifact-2026-12-02");
export const LIVE = join(ROOT, "src", "lib", "testing", "live-2026-12-17");
export const GZIP = ".gz";

export function readJson(path: string): unknown {
  const bytes = readFileSync(path);
  const text = path.endsWith(GZIP) ? gunzipSync(bytes).toString("utf8") : bytes.toString("utf8");
  return JSON.parse(text);
}

type DataJson = Json & { generated_utc: string };
type ForecastJson = Json & { generated_utc: string };

// One refresh's output: data.json, forecast.json, and the notes it used.
interface Refresh {
  name: string;
  data: DataJson;
  forecast: ForecastJson;
  reports: unknown;
  forecasters: unknown;
}

export const REFRESHES: Refresh[] = [
  {
    name: "the golden refresh (2026-12-05)",
    data: readJson(join(GOLDEN, `${DATA_FILE.DATA}${GZIP}`)) as DataJson,
    forecast: readJson(join(GOLDEN, `${DATA_FILE.FORECAST}${GZIP}`)) as ForecastJson,
    reports: readJson(join(STATE, "notes.json")),
    forecasters: readJson(join(STATE, "forecasters.json")),
  },
  // The live files are kept gzipped, as the goldens are, so Prettier leaves their bytes alone.
  ...[REFERENCE, LIVE].map((folder) => {
    const suffix = folder === LIVE ? GZIP : "";
    const data = readJson(join(folder, `${DATA_FILE.DATA}${suffix}`)) as DataJson;
    const forecast = readJson(join(folder, `${DATA_FILE.FORECAST}${suffix}`)) as ForecastJson;
    return {
      name: folder === REFERENCE ? "the old page's saved files" : "the live files of 2026-12-17",
      data,
      forecast,
      reports: data["notes"],
      forecasters: forecast["forecasters"],
    };
  }),
];

// The split msh-parts makes, field for field (plan 11's table).
export function splitIntoParts(
  refresh: Refresh,
): Record<Exclude<PartId, typeof PART.SATELLITE>, Json> {
  const { data, forecast } = refresh;
  return {
    [PART.ESTIMATE]: {
      [PART_FIELD.REFRESHED_UTC]: data.generated_utc,
      forecast_refreshed_utc: forecast.generated_utc,
      stations: data["stations"],
      parks: data["parks"],
    },
    [PART.FORECAST]: {
      [PART_FIELD.REFRESHED_UTC]: forecast.generated_utc,
      runs: forecast["runs"],
      labels: forecast["labels"],
      nws: forecast["nws"],
      mountain: forecast["mountain"],
      stations: forecast["stations"],
      parks: forecast["parks"],
      afd: forecast["afd"] ?? null,
    },
    [PART.BIVOUAC]: {
      [PART_FIELD.REFRESHED_UTC]: forecast.generated_utc,
      access: forecast["access"],
    },
    [PART.NOTES]: {
      [PART_FIELD.REFRESHED_UTC]: data.generated_utc,
      reports: refresh.reports,
      forecasters: refresh.forecasters,
    },
  };
}
