// The shapes of this run's JSON, exactly as the pipeline writes them (the old
// page's shapes, reference/artifact-2026-12-02/*.json), and the check that a
// fetched file has them before the page uses it.

import { SNOW_KIND } from "./mountainConfigShape";
import type { ModelKey } from "./settings";

export type DatedValue = [date: string, inches: number];
export type DatedRange = [date: string, low: number, high: number];

export interface Spread {
  mid: number;
  lo: number;
  hi: number;
  n: number;
}

export interface NwsDay {
  date: string;
  snow_in: number;
  precip_in: number;
  tmax_f: number;
  tmin_f: number;
  pop: number | null;
  snowlevel_min_ft: number | null;
  snowlevel_max_ft: number | null;
}

export interface NwsPeriod {
  name: string;
  detail: string;
}

export interface NwsForecast {
  grid: string;
  grid_elev_ft: number | null;
  updated: string | null;
  days: NwsDay[];
  periods?: NwsPeriod[];
}

export interface WrittenNote {
  source: string;
  url: string;
  date: string;
  text: string;
  who?: string;
}

// A base whose snow is not a fitted estimate says which kind it is and which
// station (plan 08, stage D; ADR-0018, Q-0015). A fitted base has no "snow".
export type ParkSnow =
  | { kind: typeof SNOW_KIND.MEASURED | typeof SNOW_KIND.NEAREST_STATION; station: string }
  | { kind: typeof SNOW_KIND.NONE };

export interface ParkData {
  name: string;
  elev: number;
  // null when the base has no depth of its own (the nearest station, or none)
  now: number | null;
  // null for a reading, which has no fitted typical error
  err: number | null;
  // how it was worked out, or the station's name; null with no depth
  method: string | null;
  snow?: ParkSnow;
  verdict: string;
  series: DatedValue[];
  forecast: NwsForecast;
  projection: DatedValue[];
  projection_range: DatedRange[];
}

export interface StationData {
  name: string;
  elev: number;
  triplet: string;
  latest?: { depth: number | null; time_utc: string };
  series: DatedValue[];
  projection: DatedValue[];
  projection_range: DatedRange[];
}

// Stations and sno-parks are keyed as the mountain's config keys them
// (pageMountain.ts holds the keys a page may ask for; keyed() fails loudly on any other).
export interface SiteData {
  generated_utc: string;
  stations: Record<string, StationData>;
  parks: Record<string, ParkData>;
  // Each sno-park's written reports under its key, beside when they were
  // checked; no checked_utc until a refresh has read the written sources.
  notes: { checked_utc?: string; [park: string]: WrittenNote[] | string | undefined };
}

// A sno-park's written reports, none when the run has none for it.
export function parkNotes(data: SiteData, park: string): WrittenNote[] {
  const notes = data.notes[park];
  return Array.isArray(notes) ? notes : [];
}

export interface ModelPeriod {
  tmax_f: number;
  tmin_f: number;
  snow_share: number | null;
  precip_in: number;
  snow_in: number;
  frz_ft: number | null;
  wind_mph: number | null;
  wind_dir: string;
}

export interface LevelPeriod {
  date: string;
  period: string;
  start?: string;
  end?: string;
  type: string;
  precip: Spread;
  snow: Spread;
  frz: Spread | null;
  wind_dir: string;
  models: Partial<Record<ModelKey, ModelPeriod>>;
}

export type NullableSeries = (number | null)[];
export interface SpreadSeries {
  mid: NullableSeries;
  lo: NullableSeries;
  hi: NullableSeries;
}

export interface LevelSeries {
  times: string[];
  t: SpreadSeries;
  wind: SpreadSeries;
  frz: SpreadSeries | null;
  dir: NullableSeries;
  models: Partial<
    Record<ModelKey, { t: NullableSeries; wind: NullableSeries; frz?: NullableSeries }>
  >;
}

export interface MountainLevel {
  id: string;
  name: string;
  place: string;
  elev_ft: number;
  series: LevelSeries;
  periods: LevelPeriod[];
}

export interface ParkModelDay {
  date: string;
  snow: Spread | null;
  models: Partial<Record<ModelKey, { snow_in: number }>>;
}

// The Forest Service's Climbers Bivouac status. `open` is null when the page
// could not be read. Declared as a record so the external field keeps its name.
export const OPEN_FIELD = "open";
export type BivouacAccess = Record<typeof OPEN_FIELD, boolean | null> & {
  badge: string;
  conditions: string;
  closes: string | null;
  url: string;
  checked_utc: string;
};

export interface ForecastDiscussion {
  issued: string;
  synopsis: string;
  cascades: string[];
  url: string;
}

export interface ForecastData {
  generated_utc: string;
  runs: Partial<Record<ModelKey, string>>;
  labels: Record<ModelKey, string>;
  mountain: { levels: MountainLevel[] };
  parks: Record<string, { elev_ft: number; days: ParkModelDay[] }>;
  // Keyed by the config's access key (St. Helens' "bivouac"); a mountain
  // without an access page has none (Mount Hood).
  access?: Partial<Record<string, BivouacAccess>>;
  afd: ForecastDiscussion;
  forecasters: { checked_utc?: string; items: WrittenNote[] };
}

export interface CalibrationPoint {
  date: string;
  reported: number;
  est: number;
}

// Past seasons: [day of the season counted from November 1, inches].
export type SeasonReadings = [dayIndex: number, inches: number][];
export interface ClimoSeries {
  seasons: Record<string, SeasonReadings>;
}

// Only a fitted estimate has past seasons and a calibration of its own; a
// mountain with none (Mount Hood) has no "parks" at all.
export type ParkClimo = ClimoSeries & { calibration: CalibrationPoint[]; fit_mae: number };
export interface ClimoData {
  parks?: Partial<Record<string, ParkClimo>>;
  stations: Partial<Record<string, ClimoSeries>>;
}

export interface PageData {
  data: SiteData;
  forecast: ForecastData;
  climo: ClimoData;
}

// The top-level fields each file must carry. A file missing one is not this
// run's data, and the page says so rather than drawing half a page.
const REQUIRED_FIELDS = {
  data: ["generated_utc", "stations", "parks", "notes"],
  forecast: ["generated_utc", "runs", "labels", "mountain", "parks", "afd"],
  climo: ["stations"],
} as const;

function checkFields(raw: unknown, file: string, fields: readonly string[]): void {
  if (typeof raw !== "object" || raw === null) {
    throw new Error(`Reading ${file}: expected a JSON object, got ${typeof raw}`);
  }
  const missing = fields.filter((field) => !(field in raw));
  if (missing.length > 0) {
    throw new Error(`Reading ${file}: missing ${missing.join(", ")}`);
  }
}

// data.json alone, checked, then typed (the front door reads only it).
export function toSiteData(raw: unknown): SiteData {
  checkFields(raw, "data.json", REQUIRED_FIELDS.data);
  return raw as SiteData;
}

// The external boundary: the three fetched files, checked, then typed.
export function toPageData(raw: { data: unknown; forecast: unknown; climo: unknown }): PageData {
  checkFields(raw.data, "data.json", REQUIRED_FIELDS.data);
  checkFields(raw.forecast, "forecast.json", REQUIRED_FIELDS.forecast);
  checkFields(raw.climo, "climo.json", REQUIRED_FIELDS.climo);
  return {
    data: raw.data as SiteData,
    forecast: raw.forecast as ForecastData,
    climo: raw.climo as ClimoData,
  };
}

// The last item of a list the page cannot do without; fails loudly when empty.
export function lastOf<T>(items: readonly T[], what: string): T {
  const item = items.at(-1);
  if (item === undefined) {
    throw new Error(`Expected at least one ${what}, found none`);
  }
  return item;
}

export function firstOf<T>(items: readonly T[], what: string): T {
  const item = items[0];
  if (item === undefined) {
    throw new Error(`Expected at least one ${what}, found none`);
  }
  return item;
}

// One entry of a record keyed by the config's keys; fails loudly naming the
// file when the run's data lacks it.
export function keyed<T>(record: Readonly<Record<string, T>>, key: string, where: string): T {
  const value = record[key];
  if (value === undefined) throw new Error(`Reading ${where}: no "${key}"`);
  return value;
}
