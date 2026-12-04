// Past seasons: what the same date looked like in each season on record, and
// the middle half and median the snow depth chart shades. Same rules as the
// old page: readings within CLIMO_WINDOW_DAYS of the date, averaged per season.

import type { ClimoSeries } from "./dataShapes";
import { calendarDate, mean } from "./format";
import {
  CLIMO_LAST_DAY_INDEX,
  CLIMO_WINDOW_DAYS,
  SEASON_RECORD_START,
  SEASON_START_MONTH_INDEX,
  SKIABLE_DEPTH_IN,
  VERDICT_THRESHOLD_IN,
} from "./settings";

const MS_PER_DAY = 86_400_000;

// Days from November 1 of the season the date falls in (negative in October).
export function seasonDayIndex(date: string): number {
  const day = calendarDate(date);
  const startYear =
    day.getUTCMonth() >= SEASON_START_MONTH_INDEX ? day.getUTCFullYear() : day.getUTCFullYear() - 1;
  const recordStart = Date.UTC(startYear, SEASON_RECORD_START.MONTH_INDEX, SEASON_RECORD_START.DAY);
  return Math.round((day.getTime() - recordStart) / MS_PER_DAY);
}

export interface SeasonValue {
  season: string;
  inches: number;
}

export function pastSeasonValues(series: ClimoSeries, dayIndex: number): SeasonValue[] {
  const values: SeasonValue[] = [];
  for (const [season, readings] of Object.entries(series.seasons)) {
    const near = readings
      .filter(([index]) => Math.abs(index - dayIndex) <= CLIMO_WINDOW_DAYS)
      .map(([, inches]) => inches);
    const average = mean(near);
    if (average !== null) values.push({ season, inches: average });
  }
  return values;
}

// Linear interpolation between ranks, as the old page's pct().
export function percentile(values: readonly number[], fraction: number): number | null {
  if (values.length === 0) return null;
  const sorted = [...values].sort((first, second) => first - second);
  const rank = (sorted.length - 1) * fraction;
  const below = sorted[Math.floor(rank)] ?? 0;
  const above = sorted[Math.ceil(rank)] ?? below;
  return below + (above - below) * (rank - Math.floor(rank));
}

export interface PastSummary {
  count: number;
  skiable: number;
  good: number;
  enough: number;
}

export function pastSummary(values: readonly SeasonValue[]): PastSummary {
  const inches = values.map((value) => value.inches);
  return {
    count: inches.length,
    skiable: inches.filter((value) => value >= SKIABLE_DEPTH_IN).length,
    good: inches.filter((value) => value >= VERDICT_THRESHOLD_IN.GOOD).length,
    enough: inches.filter((value) => value >= VERDICT_THRESHOLD_IN.THIN).length,
  };
}

export interface ClimoBandPoint {
  date: string;
  lo: number;
  mid: number;
  hi: number;
}

// The middle half (25th to 75th percentile) and median of past seasons on one date.
export function climoBandPoint(series: ClimoSeries, date: string): ClimoBandPoint | null {
  const dayIndex = seasonDayIndex(date);
  if (dayIndex < 0 || dayIndex > CLIMO_LAST_DAY_INDEX) return null;
  const values = pastSeasonValues(series, dayIndex).map((value) => value.inches);
  const lower = percentile(values, 0.25);
  const mid = percentile(values, 0.5);
  const upper = percentile(values, 0.75);
  if (lower === null || mid === null || upper === null) return null;
  return { date, lo: lower, mid, hi: upper };
}
