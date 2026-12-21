// "Snow at the stations" (plan 14): what one SNOTEL station reads now and how
// that has changed, worked out from the stations part by fixed rules. Nothing
// here is smoothed or filled in: a missing reading stays missing.
//
// Times: an hourly reading sits at its own hour. A daily value dated d (depth,
// water, the precipitation total) is the reading at the END of day d, the same
// number as the hourly reading at 00:00 on d + 1 (recorded from NRCS's answers
// on 2026-12-20, and Q-0021); a day's high and low are that day's own.

import { addDays, calendarDate } from "./format";
import {
  CHANGE_REACH_HOURS,
  DEPTH_STALE_AFTER_HOURS,
  PRECIP_REACH_HOURS,
  STATION_DAY_START_UTC_HOUR,
  STATION_SPIKE_IN,
} from "./stationSettings";

const MS_PER_HOUR = 3_600_000;
const MS_PER_DAY = 24 * MS_PER_HOUR;

export type Reading = number | null;

// One station in the stations part (src/lib/contractStations.ts).
export interface StationPartReadings {
  name: string;
  elev: number;
  triplet: string;
  daily: {
    depth: readonly Reading[];
    water: readonly Reading[];
    precip_total: readonly Reading[];
    high: readonly Reading[];
    low: readonly Reading[];
  };
  hourly: {
    depth: readonly Reading[];
    water: readonly Reading[];
    precip_total: readonly Reading[];
    temp: readonly Reading[];
  };
}
export interface StationPartTimes {
  daily_from: string;
  hourly_from_utc: string;
}

// [moment in ms, value]: one reading on a line.
export type Point = readonly [number, number];

export interface DayRange {
  date: string;
  low: number;
  high: number;
}
export interface DayAmount {
  date: string;
  inches: number;
}

export interface StationNow {
  depth: number | null;
  depthAt: number | null;
  isDepthOld: boolean;
  change24: number | null;
  change7d: number | null;
  temp: number | null;
  low24: number | null;
  high24: number | null;
  water: number | null;
  precip24: number | null;
  precip7d: number | null;
}

export interface StationSeries {
  depth: Point[];
  temp: Point[];
  highLow: DayRange[];
  precip: DayAmount[];
  now: StationNow;
}

// The moment a reading's day starts, in ms.
export function dayStart(date: string): number {
  return calendarDate(date).getTime() + STATION_DAY_START_UTC_HOUR * MS_PER_HOUR;
}

// The reading's day a moment falls in.
export function dayOf(moment: number): string {
  return new Date(moment - STATION_DAY_START_UTC_HOUR * MS_PER_HOUR).toISOString().slice(0, 10);
}

function hourlyPoints(values: readonly Reading[], from: number): Point[] {
  const points: Point[] = [];
  values.forEach((value, index) => {
    if (value !== null) points.push([from + index * MS_PER_HOUR, value]);
  });
  return points;
}

// Daily values sit at the end of their day, where the next day's first hourly
// reading sits too.
function dailyPoints(values: readonly Reading[], firstDay: string): Point[] {
  const first = dayStart(firstDay) + MS_PER_DAY;
  const points: Point[] = [];
  values.forEach((value, index) => {
    if (value !== null) points.push([first + index * MS_PER_DAY, value]);
  });
  return points;
}

// The daily readings from before the hourly ones start, then the hourly ones.
function merged(daily: readonly Point[], hourly: readonly Point[]): Point[] {
  const firstHour = hourly[0]?.[0] ?? Number.POSITIVE_INFINITY;
  return [...daily.filter(([moment]) => moment < firstHour), ...hourly];
}

// A reading far above both its neighbors, or far below both, is a glitch.
export function withoutSpikes(points: readonly Point[]): Point[] {
  return points.filter((point, index) => {
    const before = points[index - 1];
    const after = points[index + 1];
    if (before === undefined || after === undefined) return true;
    const rise = point[1] - before[1];
    const fall = point[1] - after[1];
    const isSameWay = rise > 0 === fall > 0;
    return !(isSameWay && Math.abs(rise) > STATION_SPIKE_IN && Math.abs(fall) > STATION_SPIKE_IN);
  });
}

// The reading nearest a moment, if one is within reach.
export function readingNear(
  points: readonly Point[],
  moment: number,
  reachHours: number,
): number | null {
  let best: Point | null = null;
  for (const point of points) {
    const distance = Math.abs(point[0] - moment);
    if (distance > reachHours * MS_PER_HOUR) continue;
    if (best === null || distance < Math.abs(best[0] - moment)) best = point;
  }
  return best === null ? null : best[1];
}

// How far a line moved over a stretch ending at its newest reading.
function changeOver(points: readonly Point[], hours: number, reachHours: number): number | null {
  const newest = points.at(-1);
  if (newest === undefined) return null;
  const earlier = readingNear(points, newest[0] - hours * MS_PER_HOUR, reachHours);
  return earlier === null ? null : newest[1] - earlier;
}

// A precipitation total only climbs; a fall is the gauge, not the weather.
function amountOver(points: readonly Point[], hours: number, reachHours: number): number | null {
  const change = changeOver(points, hours, reachHours);
  return change === null || change < 0 ? null : change;
}

function highLow(station: StationPartReadings, firstDay: string): DayRange[] {
  const days: DayRange[] = [];
  station.daily.low.forEach((low, index) => {
    const high = station.daily.high[index] ?? null;
    if (low !== null && high !== null) days.push({ date: addDays(firstDay, index), low, high });
  });
  return days;
}

// Each day's precipitation: the total at the day's end less the total at its
// start, and for the day still going, the newest total less its start.
function dailyPrecip(totals: readonly Point[], firstDay: string, asOf: number): DayAmount[] {
  const totalAt = new Map(totals);
  const newest = totals.at(-1);
  const days: DayAmount[] = [];
  for (let date = firstDay; dayStart(date) < asOf; date = addDays(date, 1)) {
    const start = totalAt.get(dayStart(date));
    const isGoing = dayStart(date) + MS_PER_DAY > asOf;
    const end = isGoing ? newest?.[1] : totalAt.get(dayStart(date) + MS_PER_DAY);
    if (start !== undefined && end !== undefined && end >= start) {
      days.push({ date, inches: end - start });
    }
  }
  return days;
}

interface NowInput {
  depth: readonly Point[];
  temp: readonly Point[];
  water: readonly Point[];
  totals: readonly Point[];
}

// The depth now and how far it moved; an old depth has no change to show.
function depthNow(
  points: readonly Point[],
  asOf: number,
): Pick<StationNow, "depth" | "depthAt" | "isDepthOld" | "change24" | "change7d"> {
  const newest = points.at(-1);
  if (newest === undefined) {
    return { depth: null, depthAt: null, isDepthOld: false, change24: null, change7d: null };
  }
  const isDepthOld = asOf - newest[0] > DEPTH_STALE_AFTER_HOURS * MS_PER_HOUR;
  return {
    depth: newest[1],
    depthAt: newest[0],
    isDepthOld,
    change24: isDepthOld ? null : changeOver(points, 24, CHANGE_REACH_HOURS.DAY),
    change7d: isDepthOld ? null : changeOver(points, 7 * 24, CHANGE_REACH_HOURS.WEEK),
  };
}

function tempNow(
  points: readonly Point[],
  asOf: number,
): Pick<StationNow, "temp" | "low24" | "high24"> {
  const lastDay = points.filter(([moment]) => moment > asOf - MS_PER_DAY).map((point) => point[1]);
  const hasDay = lastDay.length > 0;
  return {
    temp: points.at(-1)?.[1] ?? null,
    low24: hasDay ? Math.min(...lastDay) : null,
    high24: hasDay ? Math.max(...lastDay) : null,
  };
}

function nowOf(lines: NowInput, asOf: number): StationNow {
  return {
    ...depthNow(lines.depth, asOf),
    ...tempNow(lines.temp, asOf),
    water: lines.water.at(-1)?.[1] ?? null,
    precip24: amountOver(lines.totals, 24, PRECIP_REACH_HOURS.DAY),
    precip7d: amountOver(lines.totals, 7 * 24, PRECIP_REACH_HOURS.WEEK),
  };
}

// The newest hour any station sent a reading for: what "now" means on the page.
export function readingsAsOf(
  times: StationPartTimes,
  stations: readonly StationPartReadings[],
): number {
  const hours = Math.max(0, ...stations.map((station) => station.hourly.temp.length));
  return Date.parse(times.hourly_from_utc) + Math.max(0, hours - 1) * MS_PER_HOUR;
}

export function stationSeries(
  station: StationPartReadings,
  times: StationPartTimes,
  asOf: number,
): StationSeries {
  const from = Date.parse(times.hourly_from_utc);
  if (Number.isNaN(from)) {
    throw new Error(
      `Reading ${station.name}'s hourly readings: "${times.hourly_from_utc}" is not a moment`,
    );
  }
  const both = (daily: readonly Reading[], hourly: readonly Reading[]): Point[] =>
    merged(dailyPoints(daily, times.daily_from), hourlyPoints(hourly, from));
  const lines = {
    depth: withoutSpikes(both(station.daily.depth, station.hourly.depth)),
    temp: hourlyPoints(station.hourly.temp, from),
  };
  const totals = both(station.daily.precip_total, station.hourly.precip_total);
  const water = both(station.daily.water, station.hourly.water);
  return {
    ...lines,
    highLow: highLow(station, times.daily_from),
    precip: dailyPrecip(totals, times.daily_from, asOf),
    now: nowOf({ ...lines, water, totals }, asOf),
  };
}
