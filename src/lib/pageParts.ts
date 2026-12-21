// The parts this run's page draws from (plan 11, ADR-0027), each read on its
// own: fetched, parsed with its schema from the data contract, and kept with
// what went wrong when it could not be. One part the page cannot fetch, or
// cannot parse (data newer than the page, decision 6), never stops the rest.
// A forecast held back too long is read but not shown (ADR-0028, item 12).

import type * as z from "zod/mini";

import { parseContract } from "./contractParse";
import type {
  BivouacPart,
  EstimatePart,
  ForecastPart,
  NotesPart,
  StationsPart,
} from "./dataContract";
import { PART_SCHEMA } from "./dataContract";
import { FORECAST_HIDE_AFTER_MS, PART, PART_FILE } from "./dataParts";

// The parts each refresh publishes; the satellite view keeps its own line and
// its own reader (satelliteView.ts), so it is not one of these.
export const PAGE_PART = {
  ESTIMATE: PART.ESTIMATE,
  FORECAST: PART.FORECAST,
  NOTES: PART.NOTES,
  BIVOUAC: PART.BIVOUAC,
  // What each SNOTEL station sent (plan 14).
  STATIONS: PART.STATIONS,
} as const;
export type PagePartId = (typeof PAGE_PART)[keyof typeof PAGE_PART];
export const PAGE_PART_IDS: readonly PagePartId[] = Object.values(PAGE_PART);

export const PART_PROBLEM = {
  // The fetch failed, or the file was not JSON.
  MISSING: "missing",
  // The file does not fit the contract this page was built with: the data is newer.
  UNREADABLE: "unreadable",
  // The forecast, held back longer than FORECAST_HIDE_AFTER_MS.
  TOO_OLD: "too-old",
} as const;
export type PartProblem = (typeof PART_PROBLEM)[keyof typeof PART_PROBLEM];

export type PartRead<Part> =
  | { part: Part; problem: null; refreshedUtc: string }
  | {
      part: null;
      problem: typeof PART_PROBLEM.MISSING | typeof PART_PROBLEM.UNREADABLE;
      refreshedUtc: null;
      reason: string;
    }
  | { part: null; problem: typeof PART_PROBLEM.TOO_OLD; refreshedUtc: string };

// A part the page does not draw, and why.
export type UnreadPart = Exclude<PartRead<unknown>, { problem: null }>;

export interface PageParts {
  [PAGE_PART.ESTIMATE]: PartRead<EstimatePart>;
  [PAGE_PART.FORECAST]: PartRead<ForecastPart>;
  [PAGE_PART.NOTES]: PartRead<NotesPart>;
  [PAGE_PART.BIVOUAC]: PartRead<BivouacPart>;
  [PAGE_PART.STATIONS]: PartRead<StationsPart>;
}

// What fetching a part gave: its JSON, or why there is none.
export type FetchedPart =
  { isFetched: true; body: unknown } | { isFetched: false; failure: string };
export type FetchedParts = Record<PagePartId, FetchedPart>;

function readPart<Schema extends z.ZodMiniType<{ refreshed_utc: string }>>(
  schema: Schema,
  fetched: FetchedPart,
  file: string,
): PartRead<z.output<Schema>> {
  if (!fetched.isFetched) {
    return {
      part: null,
      problem: PART_PROBLEM.MISSING,
      refreshedUtc: null,
      reason: fetched.failure,
    };
  }
  try {
    const part = parseContract(schema, fetched.body, file);
    return { part, problem: null, refreshedUtc: part.refreshed_utc };
  } catch (error) {
    const reason = error instanceof Error ? error.message : String(error);
    return { part: null, problem: PART_PROBLEM.UNREADABLE, refreshedUtc: null, reason };
  }
}

// When each part that was read was refreshed; a part that was not has none.
export function partTimes(parts: PageParts): Partial<Record<PagePartId, string>> {
  const times: Partial<Record<PagePartId, string>> = {};
  for (const id of PAGE_PART_IDS) {
    const time = parts[id].refreshedUtc;
    if (time !== null) times[id] = time;
  }
  return times;
}

// The newest of the given times, or null when there are none.
export function newestTime(times: readonly string[]): string | null {
  return times.reduce<string | null>(
    (newest, time) => (newest === null || Date.parse(time) > Date.parse(newest) ? time : newest),
    null,
  );
}

// A forecast this much older than the newest part misleads more than it helps.
export function isForecastTooOld(forecastUtc: string, newestUtc: string): boolean {
  return Date.parse(newestUtc) - Date.parse(forecastUtc) > FORECAST_HIDE_AFTER_MS;
}

function hideOldForecast(parts: PageParts): PageParts {
  const forecast = parts[PAGE_PART.FORECAST];
  const newest = newestTime(Object.values(partTimes(parts)));
  if (forecast.problem !== null || newest === null) return parts;
  if (!isForecastTooOld(forecast.refreshedUtc, newest)) return parts;
  return {
    ...parts,
    [PAGE_PART.FORECAST]: {
      part: null,
      problem: PART_PROBLEM.TOO_OLD,
      refreshedUtc: forecast.refreshedUtc,
    },
  };
}

// The external boundary: each fetched part, checked by its schema.
export function readParts(fetched: FetchedParts): PageParts {
  return hideOldForecast({
    [PAGE_PART.ESTIMATE]: readPart(
      PART_SCHEMA[PART.ESTIMATE],
      fetched[PAGE_PART.ESTIMATE],
      PART_FILE[PART.ESTIMATE],
    ),
    [PAGE_PART.FORECAST]: readPart(
      PART_SCHEMA[PART.FORECAST],
      fetched[PAGE_PART.FORECAST],
      PART_FILE[PART.FORECAST],
    ),
    [PAGE_PART.NOTES]: readPart(
      PART_SCHEMA[PART.NOTES],
      fetched[PAGE_PART.NOTES],
      PART_FILE[PART.NOTES],
    ),
    [PAGE_PART.BIVOUAC]: readPart(
      PART_SCHEMA[PART.BIVOUAC],
      fetched[PAGE_PART.BIVOUAC],
      PART_FILE[PART.BIVOUAC],
    ),
    [PAGE_PART.STATIONS]: readPart(
      PART_SCHEMA[PART.STATIONS],
      fetched[PAGE_PART.STATIONS],
      PART_FILE[PART.STATIONS],
    ),
  });
}

// The reasons the page could not read some parts, for the browser's console.
export function partFailures(parts: PageParts): string[] {
  return PAGE_PART_IDS.flatMap((id) => {
    const read = parts[id];
    return read.problem === PART_PROBLEM.MISSING || read.problem === PART_PROBLEM.UNREADABLE
      ? [read.reason]
      : [];
  });
}

// The parts among `ids` the page could not draw, each with why.
export function unreadAmong(parts: PageParts, ids: readonly PagePartId[]): UnreadPart[] {
  return ids.flatMap((id) => {
    const read = parts[id];
    return read.problem === null ? [] : [read];
  });
}
