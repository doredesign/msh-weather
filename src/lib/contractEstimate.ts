// The estimate part of the data contract: SNOTEL stations and the sno-parks'
// estimates, each field read from the code that writes it
// (pipeline/src/pipeline/update.py, park_depth.py). See dataContract.ts.

import * as z from "zod/mini";

import {
  calendarDate,
  datedRange,
  datedValue,
  estimateWay,
  moment,
  parkKey,
  reportSource,
  reportStatus,
  stationKey,
  verdict,
} from "./contractShared";

// One day of the NWS gridpoint forecast at a place (update.py's daily_forecast).
export const nwsDay = z.object({
  date: calendarDate,
  snow_in: z.number(),
  precip_in: z.number(),
  tmax_f: z.number(),
  tmin_f: z.number(),
  tmean_f: z.number(),
  snowlevel_min_ft: z
    .nullable(z.number())
    .check(z.describe("null when the NWS grid gave no snow level that day")),
  snowlevel_max_ft: z
    .nullable(z.number())
    .check(z.describe("null when the NWS grid gave no snow level that day")),
  pop: z
    .nullable(z.number())
    .check(z.describe("null when the NWS grid gave no chance of precipitation that day")),
});

const gridUpdated = z
  .nullable(moment)
  .check(z.describe("null when the NWS grid gave no update time, or could not be fetched"));

// One written NWS period, such as "Tonight" (update.py's nws).
export const nwsPeriod = z.object({ name: z.string(), short: z.string(), detail: z.string() });

// The NWS forecast at a sno-park. When the NWS could not be fetched it is
// still written, empty: grid_elev_ft and updated null, no days, no periods.
export const parkForecast = z.object({
  grid: z.string(),
  grid_elev_ft: z
    .nullable(z.number())
    .check(z.describe("null when the NWS gridpoint forecast could not be fetched this run")),
  updated: gridUpdated,
  days: z.array(nwsDay).check(z.describe("empty when the NWS could not be fetched this run")),
  periods: z
    .array(nwsPeriod)
    .check(z.describe("empty when the NWS written forecast could not be fetched this run")),
});

// The NWS forecast at a SNOTEL station; the station's forecast is null when it failed.
const stationForecast = z.object({
  grid: z.string(),
  grid_elev_ft: z.number(),
  updated: gridUpdated,
  days: z.array(nwsDay),
});

export const stationData = z.object({
  name: z.string(),
  elev: z.number(),
  triplet: z.string(),
  lat: z.number(),
  lon: z.number(),
  latest: z
    .nullable(z.object({ depth: z.number(), time_utc: z.string() }))
    .check(z.describe("null when NRCS had no reading since the day before yesterday")),
  series: z.array(datedValue),
  forecast: z
    .nullable(stationForecast)
    .check(z.describe("null when the NWS gridpoint forecast could not be fetched this run")),
  projection: z
    .array(datedValue)
    .check(z.describe("empty when there is no reading or no forecast to project from")),
  projection_range: z
    .array(datedRange)
    .check(z.describe("empty when there is no reading, or no forecast models to range over")),
});

// A station behind the formula, with the latest reading the formula used.
export const basisStation = z.object({
  key: stationKey,
  name: z.string(),
  depth_in: z.number(),
  time_utc: z.string(),
});

// A depth at the sno-park that a source wrote on its page (plan 09).
export const reportedDepth = z.object({
  source: reportSource,
  date: calendarDate,
  depth_in: z.number(),
});

// A report the pipeline looked at for today's estimate, and what it decided.
// `phrase` is the source's own words, checked at the source and shown only as text.
export const basisReport = z.object({
  source: reportSource,
  date: calendarDate,
  depth_in: z.number(),
  phrase: z.string(),
  url: z.string(),
  formula_then_in: z
    .nullable(z.number())
    .check(z.describe("null when the formula had no value on the report's date")),
  change_in: z
    .nullable(z.number())
    .check(z.describe("null when the formula had no value on the report's date or today")),
  status: reportStatus,
});

// How today's number was worked out (park_depth.carry_forward).
export const estimateBasis = z.object({
  way: estimateWay,
  formula_in: z
    .nullable(z.number())
    .check(z.describe("null when no station behind the formula has a reading now")),
  reports: z.array(basisReport).check(z.describe("newest first, at most one per source")),
  stations: z.array(basisStation),
  left_out: z
    .optional(z.array(basisStation))
    .check(
      z.describe(
        "stations whose newest depth could not be right and was not used (ADR-0035); absent when there are none",
      ),
    ),
});

const noFormula = "null when no station behind the formula has a reading now";

export const parkData = z.object({
  name: z.string(),
  elev: z.number(),
  lat: z.number(),
  lon: z.number(),
  now: z
    .nullable(z.number())
    .check(z.describe(`the number shown: a report carried forward or the formula; ${noFormula}`)),
  err: z.nullable(z.number()).check(z.describe(`the formula's typical error; ${noFormula}`)),
  method: z.nullable(z.string()).check(z.describe(`the formula's stations in words; ${noFormula}`)),
  verdict,
  series: z.array(datedValue),
  forecast: parkForecast,
  projection: z
    .array(datedValue)
    .check(z.describe("empty when there is no estimate or no NWS days to project from")),
  projection_range: z
    .array(datedRange)
    .check(z.describe("empty when there is no estimate, no NWS days or no model ranges")),
  basis: z
    .optional(estimateBasis)
    .check(z.describe("absent from data written before plan 09 (2026-12-16)")),
  reported_depths: z
    .optional(z.array(reportedDepth))
    .check(z.describe("this season's, in date order; absent from data written before plan 09")),
});

// The estimate part (plan 11): data.json's stations and sno-parks.
export const estimatePart = z.object({
  refreshed_utc: moment.check(z.describe("when this refresh produced the part")),
  forecast_refreshed_utc: moment.check(
    z.describe("refreshed_utc of the forecast whose model ranges the projection ranges used"),
  ),
  stations: z.record(stationKey, stationData),
  parks: z.record(parkKey, parkData),
});
