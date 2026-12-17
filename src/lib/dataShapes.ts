// The shapes of this run's JSON, exactly as the pipeline writes them (the old
// page's shapes, reference/artifact-2026-12-02/*.json), and the check that a
// fetched file has them before the page uses it.

import type { EstimateWay, ReportSource, ReportStatus } from "./reportSettings";
import type { LevelId, ModelKey, ParkKey, StationKey } from "./settings";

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

// A depth at the sno-park that a source wrote on its page (plan 09).
export interface ReportedDepth {
  source: ReportSource;
  date: string;
  depth_in: number;
}

// A report the pipeline looked at for today's estimate, and what it decided.
// `phrase` is the source's own words, untrusted: shown only as text.
export interface BasisReport extends ReportedDepth {
  phrase: string;
  url: string;
  // The formula estimate on the report's date, and its change since; null
  // when the formula had no value that day (status no_formula).
  formula_then_in: number | null;
  change_in: number | null;
  status: ReportStatus;
}

// A station behind the formula, with its latest reading.
export interface BasisStation {
  key: StationKey;
  name: string;
  depth_in: number | null;
  time_utc: string;
}

// How today's number was worked out: from a report carried forward by the
// formula's change since, or by the formula alone.
export interface EstimateBasis {
  way: EstimateWay;
  formula_in: number | null;
  stations: BasisStation[];
  // Newest first, at most one per source.
  reports: BasisReport[];
}

export interface ParkData {
  name: string;
  elev: number;
  // The shown number: a carried forward report or the formula estimate.
  now: number | null;
  // The formula's typical error, method and history.
  err: number;
  method: string;
  verdict: string;
  series: DatedValue[];
  forecast: NwsForecast;
  projection: DatedValue[];
  projection_range: DatedRange[];
  // Plan 09; absent from data written before it.
  basis?: EstimateBasis;
  // This season's, in date order.
  reported_depths?: ReportedDepth[];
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

export interface SiteData {
  generated_utc: string;
  stations: Record<StationKey, StationData>;
  parks: Record<ParkKey, ParkData>;
  notes: { checked_utc: string } & Partial<Record<ParkKey, WrittenNote[]>>;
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
  id: LevelId;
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
  // The dated conditions line, or null when the page has none (as on
  // 2026-12-17, when it said only "Site Temporarily Closed").
  conditions: string | null;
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
  parks: Record<ParkKey, { elev_ft: number; days: ParkModelDay[] }>;
  access: { bivouac?: BivouacAccess };
  afd: ForecastDiscussion;
  forecasters: { checked_utc: string; items: WrittenNote[] };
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

export interface ClimoData {
  parks: Record<ParkKey, ClimoSeries & { calibration: CalibrationPoint[]; fit_mae: number }>;
  stations: Partial<Record<StationKey, ClimoSeries>>;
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
  forecast: ["generated_utc", "runs", "labels", "mountain", "parks", "access", "afd"],
  climo: ["parks", "stations"],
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
