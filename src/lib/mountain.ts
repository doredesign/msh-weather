// Weather on the mountain: which levels the picker offers, the next 24 hours at
// each, and the words around the chart. Same figures as the old page's
// outlook panel, said once each (mockups/look-3/BRIEF.md, "Each fact once").

import type {
  BivouacAccess,
  ForecastData,
  LevelPeriod,
  ModelPeriod,
  MountainLevel,
} from "./dataShapes";
import { firstOf } from "./dataShapes";
import {
  formatFeet,
  formatMoment,
  formatNumber,
  formatSnow,
  mean,
  MOMENT_STYLE,
  present,
  sum,
} from "./format";
import type { PageMountain, UsuallyClosed } from "./pageMountain";
import type { Pick } from "./settings";
import { NEXT_DAY_PERIODS, NEXT_DAY_STEPS, PICK } from "./settings";

export const PERIOD_TYPE = { SNOW: "snow", MIX: "mix", RAIN: "rain", NONE: "none" } as const;
export const PERIOD_HALF = { DAY: "Day", NIGHT: "Night" } as const;
export const MODEL_FALLS = { SNOW: "snow", MIX: "mix", RAIN: "rain", DRY: "dry" } as const;
export type ModelFalls = (typeof MODEL_FALLS)[keyof typeof MODEL_FALLS];

export const PERIOD_TYPE_LABEL: Record<string, string> = {
  [PERIOD_TYPE.SNOW]: "Snow",
  [PERIOD_TYPE.MIX]: "Rain/snow mix",
  [PERIOD_TYPE.RAIN]: "Rain",
  [PERIOD_TYPE.NONE]: "Dry",
};
export const MODEL_FALLS_LABEL: Record<ModelFalls, string> = {
  [MODEL_FALLS.SNOW]: "Snow",
  [MODEL_FALLS.MIX]: "Mixed",
  [MODEL_FALLS.RAIN]: "Rain",
  [MODEL_FALLS.DRY]: "Dry",
};

// New snow under this much (inches) counts as none.
export const TRACE_IN = 0.05;

export function levelById(forecast: ForecastData, id: string): MountainLevel {
  const level = forecast.mountain.levels.find((candidate) => candidate.id === id);
  if (level === undefined) throw new Error(`Reading forecast.json: no mountain level "${id}"`);
  return level;
}

// The access page's status in this run, for a mountain that has one.
export function accessStatus(
  mountain: PageMountain,
  forecast: ForecastData,
): BivouacAccess | undefined {
  // As before plan 08, a run without the status falls back to the usual season.
  return mountain.access === null ? undefined : forecast.access?.[mountain.access.key];
}

// Closed from `from` to `to`, both days included, across the new year.
function isUsuallyClosed(closed: UsuallyClosed, today: string): boolean {
  const [, month = 1, day = 1] = today.split("-").map(Number);
  const { from, to } = closed;
  return (
    (month === from.month && day >= from.day) ||
    month < to.month ||
    (month === to.month && day <= to.day)
  );
}

// A mountain with one base uses it all year. St. Helens' base is Climbers
// Bivouac whenever the Forest Service lists it open and Marble Mountain
// Sno-Park otherwise; if the status couldn't be read, the usual season decides.
export function seasonBase(
  mountain: PageMountain,
  access: BivouacAccess | undefined,
  today: string,
): string {
  const { seasonal } = mountain;
  const [allYear] = mountain.baseLevels;
  if (seasonal === null || mountain.access === null) {
    if (allYear === undefined) throw new Error(`${mountain.id} has no base level`);
    return allYear;
  }
  if (access !== undefined && access.open !== null)
    return access.open ? seasonal.summer : seasonal.winter;
  return isUsuallyClosed(mountain.access.usuallyClosed, today) ? seasonal.winter : seasonal.summer;
}

// The other season's base, or null for a mountain with one base.
export function otherBase(mountain: PageMountain, base: string): string | null {
  const { seasonal } = mountain;
  if (seasonal === null) return null;
  return base === seasonal.winter ? seasonal.summer : seasonal.winter;
}

export function pickedLevelId(mountain: PageMountain, pick: Pick, base: string): string {
  if (pick === PICK.BASE) return base;
  return pick === PICK.SUMMIT ? mountain.summitLevel : mountain.midLevel;
}

// "Base" for every base level, the level's own name for the rest.
export function levelTitle(mountain: PageMountain, level: MountainLevel): string {
  return mountain.baseLevels.includes(level.id) ? "Base" : level.name;
}

export interface NextDay {
  low: number | null;
  high: number | null;
  wind: number | null;
  snow: number;
  snowLow: number;
  snowHigh: number;
  rain: number;
  freezing: number | null;
}

const extreme = (values: number[], pickBy: (...all: number[]) => number): number | null =>
  values.length === 0 ? null : Math.round(pickBy(...values));

// The next 24 hours at one level: coldest to warmest in any model, the strongest
// middle wind, new snow (middle and range) and rain over the first two periods.
export function nextDay(level: MountainLevel): NextDay {
  const steps = Math.min(level.series.times.length, NEXT_DAY_STEPS);
  const periods = level.periods.slice(0, NEXT_DAY_PERIODS);
  const snowBy = (key: "mid" | "lo" | "hi"): number =>
    sum(periods.map((period) => period.snow[key]));
  const isWet = (period: LevelPeriod): boolean =>
    period.type === PERIOD_TYPE.RAIN || period.type === PERIOD_TYPE.MIX;
  return {
    low: extreme(present(level.series.t.lo.slice(0, steps)), Math.min),
    high: extreme(present(level.series.t.hi.slice(0, steps)), Math.max),
    wind: extreme(present(level.series.wind.mid.slice(0, steps)), Math.max),
    snow: snowBy("mid"),
    snowLow: snowBy("lo"),
    snowHigh: snowBy("hi"),
    rain: sum(periods.filter(isWet).map((period) => period.precip.mid)),
    freezing: mean(present(periods.map((period) => period.frz?.mid ?? null))),
  };
}

export function temperatureRangeText(day: NextDay): string {
  return `${formatOrDash(day.low)}° to ${formatOrDash(day.high)}°F`;
}

const formatOrDash = (value: number | null): string => (value === null ? "–" : String(value));

export function windText(day: NextDay): string {
  return `Wind to ${formatOrDash(day.wind)} mph`;
}

export function newSnowText(day: NextDay): string {
  return day.snow >= TRACE_IN ? `${formatSnow(day.snow)} in new snow` : "No new snow";
}

// The freezing level is one number for the mountain: the summit's next 24 hours.
export function freezingText(summit: MountainLevel): string | null {
  const freezing = nextDay(summit).freezing;
  return freezing === null ? null : formatFeet(freezing);
}

export function chartHeading(
  mountain: PageMountain,
  level: MountainLevel,
): { title: string; detail: string } {
  const day = nextDay(level);
  const snow =
    day.snowHigh < TRACE_IN
      ? "no model has new snow"
      : `the models give ${formatSnow(day.snowLow)} to ${formatSnow(day.snowHigh)} in of new snow`;
  const rain = day.rain >= TRACE_IN ? `, plus about ${day.rain.toFixed(2)} in of rain` : "";
  return {
    title: `${levelTitle(mountain, level)}, ${formatNumber(level.elev_ft)} ft`,
    detail: `Next 24 hours: ${snow}${rain}.`,
  };
}

// Per-model precipitation type and rain, on the same thresholds as the period
// type: 75% or more of the water as snow is snow, 25% or less is rain.
export function modelFalls(model: ModelPeriod): ModelFalls {
  if (model.precip_in < 0.01) return MODEL_FALLS.DRY;
  const share = model.snow_share ?? 0;
  if (share >= 0.75) return MODEL_FALLS.SNOW;
  return share <= 0.25 ? MODEL_FALLS.RAIN : MODEL_FALLS.MIX;
}

export function modelRain(model: ModelPeriod): number {
  return Math.max(0, model.precip_in * (1 - Math.min(1, model.snow_share ?? 0)));
}

export function median(values: readonly number[]): number {
  const sorted = [...values].sort((first, second) => first - second);
  const count = sorted.length;
  if (count === 0) return 0;
  const upper = sorted[Math.floor(count / 2)] ?? 0;
  return count % 2 === 1 ? upper : ((sorted[count / 2 - 1] ?? 0) + upper) / 2;
}

export function rainSpread(period: LevelPeriod): { mid: number; lo: number; hi: number } {
  const rain = Object.values(period.models).map(modelRain);
  if (rain.length === 0) return { mid: 0, lo: 0, hi: 0 };
  return { mid: median(rain), lo: Math.min(...rain), hi: Math.max(...rain) };
}

// "1 rain, 3 snow": how many forecasts put each kind of weather in the period.
export function fallsCounts(period: LevelPeriod): string {
  const counts = new Map<ModelFalls, number>();
  for (const model of Object.values(period.models)) {
    const kind = modelFalls(model);
    counts.set(kind, (counts.get(kind) ?? 0) + 1);
  }
  const order = [MODEL_FALLS.RAIN, MODEL_FALLS.SNOW, MODEL_FALLS.MIX, MODEL_FALLS.DRY];
  return order
    .filter((kind) => counts.has(kind))
    .map((kind) => `${String(counts.get(kind))} ${kind === MODEL_FALLS.MIX ? "mixed" : kind}`)
    .join(", ");
}

export function periodBounds(
  period: LevelPeriod,
  atHour: (date: string, hour: number) => number,
): [number, number] {
  if (period.start !== undefined && period.end !== undefined) {
    return [Date.parse(period.start), Date.parse(period.end)];
  }
  return period.period === PERIOD_HALF.DAY
    ? [atHour(period.date, 6), atHour(period.date, 18)]
    : [atHour(period.date, 18), atHour(period.date, 30)];
}

export function periodSpan(period: LevelPeriod): string {
  if (period.start === undefined || period.end === undefined) {
    return period.period === PERIOD_HALF.DAY ? "6 AM to 6 PM" : "6 PM to 6 AM";
  }
  const clock = (moment: string): string => formatMoment(moment, MOMENT_STYLE.CLOCK);
  return `${clock(period.start)} to ${clock(period.end)}`;
}

export function periodName(period: LevelPeriod): string {
  return period.period === PERIOD_HALF.DAY ? "day" : "night";
}

export function firstPeriod(level: MountainLevel): LevelPeriod {
  return firstOf(level.periods, `period at ${level.id}`);
}
