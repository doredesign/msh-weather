// The shapes of this run's JSON, taken from the data contract
// (dataContract.ts, plan 11), and the check of climo.json; each part is read
// through the contract in pageParts.ts. The contract is built from the code that writes
// each field, so every null or missing field here is one the refresh can
// really write, with its meaning written beside it in the contract.

import type * as z from "zod/mini";

import type {
  basisReport,
  basisStation,
  estimateBasis,
  nwsDay,
  nwsPeriod,
  parkData,
  parkForecast,
  reportedDepth,
  stationData,
} from "./contractEstimate";
import type {
  forecastDiscussion,
  levelPeriod,
  levelSeries,
  modelDay,
  modelPeriod,
  mountainLevel,
} from "./contractForecast";
import type { datedRange, datedValue, nullableSeries, spread, writtenNote } from "./contractShared";
import type { bivouacAccess } from "./dataContract";
import type { ParkKey, StationKey } from "./settings";
import { DATA_FILE } from "./settings";

export type DatedValue = z.output<typeof datedValue>;
export type DatedRange = z.output<typeof datedRange>;
export type Spread = z.output<typeof spread>;
export type NwsDay = z.output<typeof nwsDay>;
export type NwsPeriod = z.output<typeof nwsPeriod>;
export type NwsForecast = z.output<typeof parkForecast>;
export type WrittenNote = z.output<typeof writtenNote>;
export type ReportedDepth = z.output<typeof reportedDepth>;
export type BasisReport = z.output<typeof basisReport>;
export type BasisStation = z.output<typeof basisStation>;
export type EstimateBasis = z.output<typeof estimateBasis>;
export type ParkData = z.output<typeof parkData>;
export type StationData = z.output<typeof stationData>;
export type ModelPeriod = z.output<typeof modelPeriod>;
export type LevelPeriod = z.output<typeof levelPeriod>;
export type NullableSeries = z.output<typeof nullableSeries>;
export type LevelSeries = z.output<typeof levelSeries>;
export type SpreadSeries = LevelSeries["t"];
export type MountainLevel = z.output<typeof mountainLevel>;
export type ParkModelDay = z.output<typeof modelDay>;
export type BivouacAccess = z.output<typeof bivouacAccess>;
export type ForecastDiscussion = z.output<typeof forecastDiscussion>;
export type {
  BivouacPart,
  EstimatePart,
  ForecastPart,
  NotesPart,
  SatellitePart,
  StationsPart,
} from "./dataContract";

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

// climo.json is made once per mountain and checked before upload
// (plan 11, "Left out on purpose"), so only its top-level fields are checked here.
const CLIMO_FIELDS = ["parks", "stations"] as const;

// The external boundary for climo.json: checked, then typed.
export function toClimoData(raw: unknown): ClimoData {
  if (typeof raw !== "object" || raw === null) {
    throw new Error(`Reading ${DATA_FILE.CLIMO}: expected a JSON object, got ${typeof raw}`);
  }
  const missing = CLIMO_FIELDS.filter((field) => !(field in raw));
  if (missing.length > 0) {
    throw new Error(`Reading ${DATA_FILE.CLIMO}: missing ${missing.join(", ")}`);
  }
  return raw as ClimoData;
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
