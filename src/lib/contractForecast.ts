// The forecast part of the data contract: the five models on the mountain and
// at each sno-park and station, and the NWS forecast discussion, each field
// read from the code that writes it (pipeline/src/pipeline/forecast.py). See
// dataContract.ts.

import * as z from "zod/mini";

import {
  calendarDate,
  modelKey,
  moment,
  nullableSeries,
  parkKey,
  spread,
  spreadOrNone,
  stationKey,
} from "./contractShared";
import {
  AGREEMENT,
  COMPASS_POINTS,
  DAILY_PERIOD,
  PERIOD_HALF,
  PERIOD_TYPE,
} from "./contractValues";
import { SEASON } from "./mountainConfig";
import { MODEL } from "./settings";
import { LEVEL } from "./settings";

const compassPoint = z.enum(COMPASS_POINTS);
const noWind =
  "absent when the model gave no wind for the period (the NWS gives only near-ground wind)";

// One model's numbers for one period (forecast.py's summarize).
export const modelPeriod = z.object({
  tmax_f: z.number(),
  tmin_f: z.number(),
  snow_share: z.number(),
  precip_in: z.number(),
  snow_in: z.number(),
  frz_ft: z.nullable(z.number()).check(z.describe("null when the model gave no freezing level")),
  wind_mph: z.optional(z.number()).check(z.describe(noWind)),
  wind_dir: z.optional(compassPoint).check(z.describe(noWind)),
  gust_mph: z.optional(z.number()).check(z.describe(noWind)),
});

const modelPeriods = z.partialRecord(modelKey, modelPeriod);
const windDirection = z
  .nullable(compassPoint)
  .check(z.describe("null when no model gave a wind for the period"));

// A sno-park's or station's day across the models (forecast.py's build over
// periods_daily). Every model may be missing for a day, so every spread may be null.
export const modelDay = z.object({
  date: calendarDate,
  period: z.literal(DAILY_PERIOD),
  start: moment,
  end: moment,
  tmax: spreadOrNone,
  tmin: spreadOrNone,
  wind: spreadOrNone,
  gust: spreadOrNone,
  precip: spreadOrNone,
  snow: spreadOrNone,
  frz: spreadOrNone,
  wind_dir: windDirection,
  agree: z.enum(AGREEMENT),
  models: modelPeriods.check(z.describe("empty when no model covered the day")),
});

// A mountain level's day or night. A period is kept only when at least two
// models cover it (forecast.py's mountain_level), so its temperatures,
// precipitation and snow are always there.
export const levelPeriod = z.object({
  date: calendarDate,
  period: z.enum(PERIOD_HALF),
  start: moment,
  end: moment,
  tmax: spread,
  tmin: spread,
  wind: spreadOrNone,
  gust: spreadOrNone,
  precip: spread,
  snow: spread,
  frz: spreadOrNone,
  wind_dir: windDirection,
  agree: z.enum(AGREEMENT),
  models: modelPeriods,
  type: z.enum(PERIOD_TYPE),
});

const spreadSeries = z.object({ mid: nullableSeries, lo: nullableSeries, hi: nullableSeries });

// A level's 3-hourly chart (forecast.py's build_timeseries).
export const levelSeries = z.object({
  times: z.array(moment),
  models: z
    .partialRecord(
      modelKey,
      z.object({ t: nullableSeries, wind: nullableSeries, frz: nullableSeries }),
    )
    .check(z.describe("each model with at least one temperature in the chart's time")),
  t: spreadSeries,
  wind: spreadSeries,
  frz: spreadSeries,
  dir: nullableSeries.check(
    z.describe("degrees the wind blows from; null where no model had wind"),
  ),
});

export const mountainLevel = z.object({
  id: z.enum(LEVEL),
  name: z.string(),
  place: z.string(),
  elev_ft: z.number(),
  season: z
    .optional(z.enum(SEASON))
    .check(z.describe("absent for a level used all year; a base is used in its season")),
  series: levelSeries,
  periods: z.array(levelPeriod),
});

// The NWS Portland Area Forecast Discussion's Cascades paragraphs (fetch_afd).
export const forecastDiscussion = z.object({
  issued: moment,
  synopsis: z.string(),
  cascades: z.array(z.string()),
  url: z.string(),
});

const placeDays = z.object({ elev_ft: z.number(), days: z.array(modelDay) });
const runTime = z
  .optional(moment)
  .check(z.describe("absent when that model's run could not be found"));

// The forecast part (plan 11): forecast.json's models, chart and discussion.
export const forecastPart = z.object({
  refreshed_utc: moment.check(z.describe("when this refresh produced the part")),
  runs: z.object({
    [MODEL.GFS]: runTime,
    [MODEL.IFS]: runTime,
    [MODEL.AIFS]: runTime,
    [MODEL.HRRR]: runTime,
    [MODEL.NWS]: z
      .optional(z.nullable(moment))
      .check(
        z.describe(
          "the NWS grid's update time: absent when the NWS failed, null when it gave none",
        ),
      ),
  }),
  labels: z.record(modelKey, z.string()),
  nws: z
    .record(
      z.string(),
      z.object({
        grid: z.string(),
        elev_ft: z.number(),
        updated: z.nullable(moment).check(z.describe("null when the NWS grid gave no update time")),
      }),
    )
    .check(z.describe("each place's NWS grid cell; empty when the NWS could not be fetched")),
  mountain: z.object({ levels: z.array(mountainLevel) }),
  stations: z
    .partialRecord(stationKey, placeDays)
    .check(z.describe("each SNOTEL station some model covers")),
  parks: z.record(parkKey, placeDays),
  afd: z
    .nullable(forecastDiscussion)
    .check(z.describe("null when the NWS forecast discussion could not be fetched this run")),
});
