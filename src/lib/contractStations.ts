// The stations part of the data contract (plan 14): what each SNOTEL station
// sent, day by day this season and hour by hour for the last two weeks, each
// field read from the code that writes it
// (pipeline/src/pipeline/stations_part.py). See dataContract.ts.
//
// The lists are read by position: entry i of every daily list is the day
// daily_from + i, and entry i of every hourly list is the hour
// hourly_from_utc + i. Every daily list holds one entry for each day through
// the refresh's Pacific date, and every hourly list one for each hour through
// the newest hour any station sent. JSON Schema cannot say that the lists
// agree, so the refresh checks it (pipeline/src/pipeline/stations_check.py)
// before it writes the part and again before it publishes it.
//
// Values are as NRCS sent them, provisional and unchecked: nothing is
// smoothed, filled or dropped, so a spike or a plainly wrong depth is in here
// as it came, and the page's own rules decide how to show it.

import * as z from "zod/mini";

import { calendarDate, moment } from "./contractShared";
import { SHOWN_STATION } from "./shownStations";

export const shownStationKey = z.enum(SHOWN_STATION);

const NONE_SENT = "null when the station sent no value for that";

const dailyReadings = (what: string) =>
  z.array(z.nullable(z.number()).check(z.describe(`${what}; ${NONE_SENT} day`)));
const hourlyReadings = (what: string) =>
  z.array(z.nullable(z.number()).check(z.describe(`${what}; ${NONE_SENT} hour`)));

// A daily depth, water or precipitation total dated d is the reading at the
// END of day d: the hourly reading at 00:00 Pacific Standard Time on d + 1
// (recorded 2026-12-20, pipeline/src/pipeline/station_readings.py). A high or
// low dated d is that day's.
export const stationDaily = z.object({
  depth: dailyReadings("snow depth at the end of the day, in inches"),
  water: dailyReadings("the water in the snow at the end of the day, in inches"),
  precip_total: dailyReadings("precipitation since Oct 1 at the end of the day, in inches"),
  high: dailyReadings("the day's highest air temperature, in degrees F"),
  low: dailyReadings("the day's lowest air temperature, in degrees F"),
});

export const stationHourly = z.object({
  depth: hourlyReadings("snow depth, in inches"),
  water: hourlyReadings("the water in the snow, in inches"),
  precip_total: hourlyReadings("precipitation since Oct 1, in inches"),
  temp: hourlyReadings("air temperature, in degrees F"),
});

// One station: where it is (from the mountain's config) and what it sent.
export const stationReadings = z.object({
  name: z.string(),
  elev: z.number(),
  triplet: z.string(),
  lat: z.number(),
  lon: z.number(),
  daily: stationDaily,
  hourly: stationHourly,
});

export const stationsPart = z.object({
  refreshed_utc: moment.check(z.describe("when this refresh produced the part")),
  daily_from: calendarDate.check(
    z.describe("the calendar date of the first entry of every daily list"),
  ),
  hourly_from_utc: moment.check(
    z.describe("the hour of the first entry of every hourly list, in UTC"),
  ),
  // Every station the page shows, always all of them: a station that sent
  // nothing has lists of nulls.
  stations: z.record(shownStationKey, stationReadings),
});

export type StationsPart = z.output<typeof stationsPart>;
export type StationReadings = z.output<typeof stationReadings>;
