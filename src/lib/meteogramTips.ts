// What the mountain chart's readouts say: the hover readout for a moment, the
// readout for a day or night's snow bar, and the table of each forecast for the
// picked period. As data; the browser script lays it out as text.

import type { ForecastData, LevelPeriod, MountainLevel } from "./dataShapes";
import {
  compassPoint,
  DATE_STYLE,
  formatDate,
  formatFeet,
  formatMoment,
  formatSnow,
  formatThousandsFeet,
  MOMENT_STYLE,
  roundOrDash,
} from "./format";
import {
  fallsCounts,
  MODEL_FALLS_LABEL,
  modelFalls,
  modelRain,
  PERIOD_TYPE,
  PERIOD_TYPE_LABEL,
  periodName,
  periodSpan,
  rainSpread,
  TRACE_IN,
} from "./mountain";
import type { ModelKey } from "./settings";
import { MODEL_ORDER } from "./settings";

export interface TipRow {
  label: string;
  value: string;
}

export interface Tip {
  title: string;
  notes: string[];
  rows: TipRow[];
  table: { head: string[]; rows: string[][] } | null;
}

const rangeOf = (low: number | null | undefined, high: number | null | undefined): string =>
  `${roundOrDash(low)} to ${roundOrDash(high)}`;

function windRow(level: MountainLevel, step: number): string {
  const wind = level.series.wind;
  const middle = wind.mid[step];
  if (middle == null) return "–";
  return `${roundOrDash(middle)} mph ${compassPoint(level.series.dir[step])} (${rangeOf(wind.lo[step], wind.hi[step])})`;
}

function freezingRow(level: MountainLevel, step: number): string {
  const freezing = level.series.frz;
  const middle = freezing?.mid[step];
  if (freezing === null || middle == null) return "–";
  return `${formatFeet(middle)} (${formatThousandsFeet(freezing.lo[step])} to ${formatThousandsFeet(freezing.hi[step])})`;
}

function modelRows(level: MountainLevel, step: number, labels: ForecastData["labels"]): string[][] {
  const rows: string[][] = [];
  for (const model of MODEL_ORDER) {
    const series = level.series.models[model];
    if (series === undefined) continue;
    const temperature = series.t[step];
    const wind = series.wind[step];
    if (temperature == null && wind == null) continue;
    rows.push([
      labels[model].replace(/ \(.*\)/, ""),
      temperature == null ? "–" : `${String(Math.round(temperature))}°`,
      wind == null ? "–" : String(wind),
      formatThousandsFeet(series.frz?.[step]),
    ]);
  }
  return rows;
}

export function momentTip(level: MountainLevel, step: number, labels: ForecastData["labels"]): Tip {
  const temps = level.series.t;
  return {
    title: formatMoment(level.series.times[step] ?? "", MOMENT_STYLE.WEEKDAY_HOUR),
    notes: [],
    rows: [
      {
        label: "Temperature",
        value: `${roundOrDash(temps.mid[step])}° (${rangeOf(temps.lo[step], temps.hi[step])})`,
      },
      { label: "Wind", value: windRow(level, step) },
      { label: "Freezing level", value: freezingRow(level, step) },
    ],
    table: { head: ["", "°F", "mph", "frz ft"], rows: modelRows(level, step, labels) },
  };
}

// Lead with the amount that matches the period's type; show the other when any model has some.
function amountRows(period: LevelPeriod): TipRow[] {
  const snow = period.snow;
  const rain = rainSpread(period);
  const snowRow = {
    label: "New snow",
    value: `${formatSnow(snow.mid)} in (${formatSnow(snow.lo)} to ${formatSnow(snow.hi)})`,
  };
  const rainRow = {
    label: "Rain",
    value: `${rain.mid.toFixed(2)} in (${rain.lo.toFixed(2)} to ${rain.hi.toFixed(2)})`,
  };
  const isRain = period.type === PERIOD_TYPE.RAIN;
  const showSnow = !isRain || snow.hi >= TRACE_IN;
  const showRain = isRain || period.type === PERIOD_TYPE.MIX || rain.hi >= TRACE_IN;
  const ordered: [TipRow, boolean][] = isRain
    ? [
        [rainRow, showRain],
        [snowRow, showSnow],
      ]
    : [
        [snowRow, showSnow],
        [rainRow, showRain],
      ];
  return ordered.filter(([, isShown]) => isShown).map(([row]) => row);
}

export function periodTip(period: LevelPeriod): Tip {
  return {
    title: `${formatDate(period.date, DATE_STYLE.WEEKDAY)} ${periodName(period)}`,
    notes: [
      periodSpan(period),
      `${PERIOD_TYPE_LABEL[period.type] ?? period.type}. Forecasts: ${fallsCounts(period)}`,
    ],
    rows: [
      ...amountRows(period),
      { label: "Total water", value: `${period.precip.mid.toFixed(2)} in` },
      { label: "Freezing level", value: formatFeet(period.frz?.mid) },
    ],
    table: null,
  };
}

export interface PeriodTable {
  heading: string;
  models: ModelKey[];
  rows: { label: string; values: string[] }[];
}

// Each forecast for the picked day or night, as the table under the chart.
export function periodTable(period: LevelPeriod): PeriodTable {
  const models = MODEL_ORDER.filter((model) => period.models[model] !== undefined);
  const forecasts = models.flatMap((model) => {
    const forecast = period.models[model];
    return forecast === undefined ? [] : [forecast];
  });
  const row = (
    label: string,
    value: (forecast: (typeof forecasts)[number]) => string,
  ): { label: string; values: string[] } => ({
    label,
    values: forecasts.map(value),
  });
  return {
    heading: `${formatDate(period.date, DATE_STYLE.LONG_DAY)} ${periodName(period)}, ${periodSpan(period)}: each forecast`,
    models,
    rows: [
      row("High, low", (forecast) => `${String(forecast.tmax_f)}°, ${String(forecast.tmin_f)}°`),
      row("Wind", (forecast) =>
        forecast.wind_mph == null ? "–" : `${String(forecast.wind_mph)} mph ${forecast.wind_dir}`,
      ),
      row("Falls as", (forecast) => MODEL_FALLS_LABEL[modelFalls(forecast)]),
      row("New snow", (forecast) => `${formatSnow(forecast.snow_in)} in`),
      row("Rain", (forecast) => `${modelRain(forecast).toFixed(2)} in`),
      row("Total water", (forecast) => `${forecast.precip_in.toFixed(2)} in`),
      row("Freezing level", (forecast) => formatFeet(forecast.frz_ft)),
    ],
  };
}
