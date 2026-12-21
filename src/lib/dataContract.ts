// The data contract (plan 11, ADR-0027): one schema per published part, each
// built field by field from the pipeline code that writes it. Every field that
// may be null or left out says what that means, here and in the exported JSON
// Schema (`npm run schemas` writes schemas/<part>.schema.json, which the
// refresh's msh-check validates each part against before it is published).
// The page parses every fetched file with these schemas and takes its types
// from them, so the refresh and the page cannot disagree about a shape.
//
// Unknown fields: the exported JSON Schema refuses them, so the refresh never
// publishes a field the contract does not name; the page drops them, so data
// with a field newer than the deployed page still draws (ADR-0027, decision
// 6). A new value in a fixed set (a verdict, a station, a model) is refused at
// both ends, so widening one ships the page first, as narrowing a field does.

import * as z from "zod/mini";

import { estimatePart } from "./contractEstimate";
import { forecastPart } from "./contractForecast";
import { calendarDate, forecasterNotes, moment, parkReports } from "./contractShared";
import { stationsPart } from "./contractStations";
import { BIVOUAC_ACCESS_KEY, OPEN_FIELD } from "./contractValues";
import { PART, type PartId } from "./dataParts";
import { SATELLITE_FIELD, SATELLITE_IMAGE_FILE, SATELLITE_MAP_FILE } from "./settings";

const refreshedUtc = moment.check(z.describe("when this refresh produced the part"));

// The notes part: state/notes.json and state/forecasters.json, as they are.
export const notesPart = z.object({
  refreshed_utc: refreshedUtc,
  reports: parkReports,
  forecasters: forecasterNotes,
});

// The Forest Service's Climbers Bivouac status, read off its page
// (pipeline/src/pipeline/bivouac.py, where each null's one meaning is set).
export const bivouacAccess = z.object({
  [OPEN_FIELD]: z
    .nullable(z.boolean())
    .check(z.describe("null exactly when badge is null: whether it is open is unknown")),
  badge: z
    .nullable(z.string())
    .check(z.describe("the page's status; null when it shows no status that could be read")),
  conditions: z
    .nullable(z.string())
    .check(
      z.describe(
        "the dated conditions line, from the Current Conditions box or else the line under the status; null when the page has no such line that could be read",
      ),
    ),
  closes: z
    .nullable(calendarDate)
    .check(z.describe("null when the conditions line names no gate or road closing date")),
  url: z.string(),
  checked_utc: moment,
});

// The Bivouac part: written only when the Forest Service's page was read.
export const bivouacPart = z.object({
  refreshed_utc: refreshedUtc,
  access: z.object({ [BIVOUAC_ACCESS_KEY]: bivouacAccess }),
});

const share = z.number().check(z.gte(0), z.lte(1));

// The satellite view (plan 02), published on its own by msh-satellite only
// when a new view is made; made_utc is its refreshed_utc.
export const satellitePart = z.object({
  [SATELLITE_FIELD.MADE_UTC]: moment.check(z.describe("when the refresh made this view")),
  [SATELLITE_FIELD.IMAGE]: z.literal(SATELLITE_IMAGE_FILE),
  [SATELLITE_FIELD.WIDTH]: z.number(),
  [SATELLITE_FIELD.HEIGHT]: z.number(),
  [SATELLITE_FIELD.DAYS_BACK]: z.number(),
  [SATELLITE_FIELD.PASSES]: z
    .array(z.object({ [SATELLITE_FIELD.DATE]: calendarDate, [SATELLITE_FIELD.SHARE]: share }))
    .check(z.minLength(1), z.describe("each pass's share of the ground in view")),
  [SATELLITE_FIELD.NEVER_CLEAR_SHARE]: share,
  [SATELLITE_FIELD.MAPS]: z
    .optional(
      z.array(
        z.object({
          [SATELLITE_FIELD.IMAGE]: z.enum(SATELLITE_MAP_FILE),
          [SATELLITE_FIELD.WIDTH]: z.number(),
          [SATELLITE_FIELD.HEIGHT]: z.number(),
        }),
      ),
    )
    .check(z.describe("the 3D view's top-down photos; absent from views made before plan 03")),
});

export { estimatePart, forecastPart, stationsPart };

export const PART_SCHEMA = {
  [PART.ESTIMATE]: estimatePart,
  [PART.FORECAST]: forecastPart,
  [PART.NOTES]: notesPart,
  [PART.BIVOUAC]: bivouacPart,
  [PART.SATELLITE]: satellitePart,
  [PART.STATIONS]: stationsPart,
} as const satisfies Record<PartId, z.ZodMiniType>;

export type EstimatePart = z.output<typeof estimatePart>;
export type ForecastPart = z.output<typeof forecastPart>;
export type NotesPart = z.output<typeof notesPart>;
export type BivouacPart = z.output<typeof bivouacPart>;
export type SatellitePart = z.output<typeof satellitePart>;
export type { StationsPart } from "./contractStations";
