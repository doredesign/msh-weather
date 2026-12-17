// The pieces more than one part of the data contract is built from: dates,
// dated values, the models' spread, and the written notes. See dataContract.ts
// for what the contract is and where it is enforced.

import * as z from "zod/mini";

import { ESTIMATE_WAY, REPORT_SOURCE, REPORT_STATUS } from "./reportSettings";
import { MODEL, PARK, STATION } from "./settings";
import { VERDICT } from "./verdict";

// A calendar date as the pipeline writes it (Python's date.isoformat()).
export const CALENDAR_DATE = /^\d{4}-(0[1-9]|1[0-2])-(0[1-9]|[12]\d|3[01])$/;

export const calendarDate = z.string().check(z.regex(CALENDAR_DATE));
// A moment in UTC, as ISO 8601 text with its offset (Python's isoformat()).
export const moment = z.string().check(z.minLength(1));

export const modelKey = z.enum(MODEL);
export const parkKey = z.enum(PARK);
export const stationKey = z.enum(STATION);
export const verdict = z.enum(VERDICT);
export const estimateWay = z.enum(ESTIMATE_WAY);
export const reportSource = z.enum(REPORT_SOURCE);
export const reportStatus = z.enum(REPORT_STATUS);

// [date, inches]: one day of a depth series or projection.
export const datedValue = z.tuple([calendarDate, z.number()]);
// [date, low, high]: one day of a projection's range.
export const datedRange = z.tuple([calendarDate, z.number(), z.number()]);

// One number across the models: their median, lowest, highest and count
// (forecast.py's combine).
export const spread = z.object({
  mid: z.number(),
  lo: z.number(),
  hi: z.number(),
  n: z.number(),
});

// A spread that is null when no model gave that number for the period.
export const spreadOrNone = z
  .nullable(spread)
  .check(z.describe("null when no model gave this number for the period"));

// A chart series, one value per time step: null where no model had a value.
export const nullableSeries = z.array(
  z.nullable(z.number()).check(z.describe("null at a step no model covered")),
);

// One written note: Claude's summary of a source, checked before it was stored
// (pipeline note_check.py), then copied unchanged into the published data.
export const writtenNote = z.object({
  source: z.string(),
  who: z.optional(z.string()).check(z.describe("absent for a sno-park report, which names no one")),
  date: calendarDate,
  url: z.string(),
  text: z.string(),
});

const checkedUtc = z
  .optional(moment)
  .check(z.describe("absent until the notes job has read the file's sources once"));

// state/notes.json: the written reports for each sno-park.
export const parkReports = z.object({
  checked_utc: checkedUtc,
  [PARK.MARBLE]: z.array(writtenNote),
  [PARK.LONE_BUTTE]: z.array(writtenNote),
});

// state/forecasters.json: the forecasters' notes.
export const forecasterNotes = z.object({
  checked_utc: checkedUtc,
  items: z.array(writtenNote),
});
