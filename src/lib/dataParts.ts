// The parts the refresh publishes (plan 11, ADR-0027): one file per source,
// each saying when this refresh last produced it. The one home of their ids,
// files and time field on the page and Worker side; the pipeline's twin is
// pipeline/src/pipeline/parts_settings.py, with the same names.

import { DATA_FILE, SATELLITE_FIELD } from "./settings";

export const PART = {
  ESTIMATE: "estimate",
  FORECAST: "forecast",
  NOTES: "notes",
  BIVOUAC: "bivouac",
  SATELLITE: "satellite",
  // What each SNOTEL station sent (plan 14), written by its own step,
  // msh-stations, not split out of data.json.
  STATIONS: "stations",
} as const;
export type PartId = (typeof PART)[keyof typeof PART];
export const PART_IDS: readonly PartId[] = Object.values(PART);

// Where each part sits, under the data directory (and as its key in the R2
// bucket). The satellite view keeps the file it has published since plan 02.
export const PARTS_DIRECTORY = "parts/";
export const PART_FILE: Readonly<Record<PartId, string>> = {
  [PART.ESTIMATE]: `${PARTS_DIRECTORY}estimate.json`,
  [PART.FORECAST]: `${PARTS_DIRECTORY}forecast.json`,
  [PART.NOTES]: `${PARTS_DIRECTORY}notes.json`,
  [PART.BIVOUAC]: `${PARTS_DIRECTORY}bivouac.json`,
  [PART.SATELLITE]: DATA_FILE.SATELLITE,
  [PART.STATIONS]: `${PARTS_DIRECTORY}stations.json`,
};

// The top-level field holding the moment this refresh produced the part, in
// ISO 8601 UTC. satellite.json has carried the same moment since plan 02 as
// made_utc: the pipeline sets it from the run's clock and writes the file only
// when it publishes a new view (pipeline/src/pipeline/satellite.py), so it
// means exactly what refreshed_utc means for the other parts.
export const PART_FIELD = { REFRESHED_UTC: "refreshed_utc" } as const;
export const PART_TIME_FIELD: Readonly<Record<PartId, string>> = {
  [PART.ESTIMATE]: PART_FIELD.REFRESHED_UTC,
  [PART.FORECAST]: PART_FIELD.REFRESHED_UTC,
  [PART.NOTES]: PART_FIELD.REFRESHED_UTC,
  [PART.BIVOUAC]: PART_FIELD.REFRESHED_UTC,
  [PART.SATELLITE]: SATELLITE_FIELD.MADE_UTC,
  [PART.STATIONS]: PART_FIELD.REFRESHED_UTC,
};

// What each part is called in words, for the page's stamps and the watch's email.
export const PART_NAME: Readonly<Record<PartId, string>> = {
  [PART.ESTIMATE]: "the snow depth estimate",
  [PART.FORECAST]: "the forecast",
  [PART.NOTES]: "the notes",
  [PART.BIVOUAC]: "the Bivouac status",
  [PART.SATELLITE]: "the satellite view",
  [PART.STATIONS]: "the station readings",
};

const MS_PER_HOUR = 3_600_000;
// The page counts a part as held back when it is older than the newest part
// by more than this: longer than one refresh takes to run (plan 11, decision 3).
export const PART_STALE_AFTER_MS = 2 * MS_PER_HOUR;
// A held part keeps its stamp however old it is, except the forecast: once it
// is more than this older than the newest part the page hides it, since a
// forecast that old misleads more than it helps (ADR-0028, item 12).
export const FORECAST_HIDE_AFTER_MS = 48 * MS_PER_HOUR;
