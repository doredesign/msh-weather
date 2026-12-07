// The 7-day forecast at a sno-park: one card a day, the 7-day snow total, and
// the per-model table. Same rules as the old page's day cards.

import type { NwsDay, ParkData, ParkModelDay, Spread } from "./dataShapes";
import { lastOf } from "./dataShapes";
import {
  baseNoun,
  DASH,
  DATE_STYLE,
  formatDate,
  formatInches,
  formatNumber,
  formatSnow,
  sum,
} from "./format";
import type { ModelKey } from "./settings";
import { MODEL_ORDER } from "./settings";

export const FALLS_AS = { SNOW: "snow", MIX: "mix", RAIN: "rain", DRY: "dry" } as const;
export type FallsAs = (typeof FALLS_AS)[keyof typeof FALLS_AS];

// Precipitation under this much water (inches) reads as mostly dry.
const WET_DAY_IN = 0.02;
// A snow level up to this far above the sno-park still brings mixed rain and snow.
const MIX_MARGIN_FT = 300;
// A range bar's scale never shrinks below this many inches.
const RANGE_BAR_MIN_IN = 2;

export interface FallsAsText {
  kind: FallsAs;
  text: string;
}

const levelText = (feet: number | null): string => (feet == null ? DASH : formatNumber(feet));

export function fallsAs(day: NwsDay, parkElevationFt: number): FallsAsText {
  if (day.precip_in < WET_DAY_IN) return { kind: FALLS_AS.DRY, text: "Mostly dry" };
  if (day.snowlevel_max_ft != null && day.snowlevel_max_ft <= parkElevationFt) {
    return { kind: FALLS_AS.SNOW, text: `Snow, level ${levelText(day.snowlevel_max_ft)} ft` };
  }
  if (day.snowlevel_min_ft != null && day.snowlevel_min_ft <= parkElevationFt + MIX_MARGIN_FT) {
    return {
      kind: FALLS_AS.MIX,
      text: `Rain and snow, level ${levelText(day.snowlevel_min_ft)} to ${levelText(day.snowlevel_max_ft)} ft`,
    };
  }
  return { kind: FALLS_AS.RAIN, text: `Rain, level ${levelText(day.snowlevel_min_ft)} ft and up` };
}

// How far the forecasts agree on a day's snow.
export function agreementText(snow: Spread | null): string {
  if (snow === null) return "NWS forecast";
  if (snow.n < 2) return "NWS only this far out";
  if (formatSnow(snow.lo) === formatSnow(snow.hi)) return `All ${String(snow.n)} forecasts agree`;
  return `${formatSnow(snow.lo)} to ${formatSnow(snow.hi)} in, ${String(snow.n)} forecasts`;
}

export interface RangeBar {
  // Percentages of the bar's width.
  left: number;
  width: number;
  middle: number;
}

export function rangeBar(snow: Spread, scaleIn: number): RangeBar {
  const percent = (value: number): number => Math.min(100, Math.max(0, (value / scaleIn) * 100));
  return {
    left: percent(snow.lo),
    width: Math.max(2, percent(snow.hi) - percent(snow.lo)),
    middle: percent(snow.mid),
  };
}

export interface DayCard {
  date: string;
  weekday: string;
  monthDay: string;
  snowLead: string;
  hasSnow: boolean;
  agreement: string;
  bar: RangeBar | null;
  fallsAs: FallsAsText;
  precip: string;
  highLow: string;
  chance: string;
  onGround: string;
}

function snowLead(day: NwsDay, snow: Spread | null): string {
  return snow === null ? day.snow_in.toFixed(1) : formatSnow(snow.mid);
}

export function dayCards(park: ParkData, modelDays: readonly ParkModelDay[]): DayCard[] {
  const projected = new Map(park.projection);
  const scale = Math.max(RANGE_BAR_MIN_IN, ...modelDays.map((day) => day.snow?.hi ?? 0));
  return park.forecast.days.map((day) => {
    const snow = modelDays.find((model) => model.date === day.date)?.snow ?? null;
    const ground = projected.get(day.date);
    return {
      date: day.date,
      weekday: formatDate(day.date, DATE_STYLE.WEEKDAY),
      monthDay: formatDate(day.date, DATE_STYLE.SHORT),
      snowLead: snowLead(day, snow),
      hasSnow: snow !== null && snow.mid >= 0.05,
      agreement: agreementText(snow),
      bar: snow === null ? null : rangeBar(snow, scale),
      fallsAs: fallsAs(day, park.elev),
      precip: `${day.precip_in.toFixed(2)} in`,
      highLow: `${String(day.tmax_f)}°, ${String(day.tmin_f)}°`,
      chance: `${String(day.pop ?? 0)}%`,
      onGround: ground === undefined ? DASH : `${formatInches(ground)} in`,
    };
  });
}

// The old page's 7-day line: new snow summed from the NWS forecast at the
// sno-park, and where the projection ends up.
export function sevenDayOutlook(park: ParkData): string {
  const newSnow = sum(park.forecast.days.map((day) => day.snow_in));
  const lead = `Next 7 days: ${newSnow.toFixed(1)} in new snow forecast at the ${baseNoun(park.name)}'s elevation`;
  if (park.projection.length === 0) return `${lead}.`;
  const [endDate, endDepth] = lastOf(park.projection, "projection day");
  return `${lead}, roughly ${formatInches(endDepth)} in on the ground by ${formatDate(endDate, DATE_STYLE.WEEKDAY)}.`;
}

export interface ModelTable {
  head: string[];
  rows: { model: ModelKey; values: string[] }[];
  middle: string[];
}

export function modelTable(days: readonly ParkModelDay[]): ModelTable {
  const models = MODEL_ORDER.filter((model) => days.some((day) => day.models[model]));
  return {
    head: days.map((day) => formatDate(day.date, DATE_STYLE.WEEKDAY)),
    rows: models.map((model) => ({
      model,
      values: days.map((day) => formatSnow(day.models[model]?.snow_in)),
    })),
    middle: days.map((day) => formatSnow(day.snow?.mid)),
  };
}
