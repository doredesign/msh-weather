// What one moment of a station's history says, for the page's readout box
// (plan 14): the depth, the temperature and that day's precipitation.

import type { Tip } from "./chartTip";
import { rowsTip } from "./chartTip";
import { DATE_STYLE, formatDate, formatMoment, MOMENT_STYLE } from "./format";
import type { StationSeries } from "./stationReadings";
import { dayOf, dayStart, readingNear } from "./stationReadings";
import type { StationRange } from "./stationSettings";
import { STATION_RANGE } from "./stationSettings";
import { degrees, inches, NO_READING, tenths } from "./stationText";

const MS_PER_HOUR = 3_600_000;
// How near a reading must be to speak for a moment: within the hour steps of
// the 7 day view, within the day for the longer ones.
const DEPTH_REACH_HOURS: Record<StationRange, number> = {
  [STATION_RANGE.WEEK]: 3,
  [STATION_RANGE.WEEKS]: 24,
  [STATION_RANGE.SEASON]: 24,
};
const TEMP_REACH_HOURS = 2;

export const TIP_ROW = {
  DEPTH: "Snow depth",
  TEMP: "Temperature",
  PRECIP: "Rain and melted snow",
} as const;

function temperature(series: StationSeries, moment: number, range: StationRange): string {
  if (range === STATION_RANGE.WEEK)
    return degrees(readingNear(series.temp, moment, TEMP_REACH_HOURS));
  const day = series.highLow.find((entry) => entry.date === dayOf(moment));
  if (day === undefined) return NO_READING;
  return `${String(Math.round(day.low))}° to ${String(Math.round(day.high))}°F`;
}

// The moment a daily view reads a depth at: the end of the day under the pointer.
const depthMoment = (moment: number, range: StationRange): number =>
  range === STATION_RANGE.WEEK ? moment : dayStart(dayOf(moment)) + 24 * MS_PER_HOUR;

export function stationHistoryTip(series: StationSeries, moment: number, range: StationRange): Tip {
  const date = dayOf(moment);
  const title =
    range === STATION_RANGE.WEEK
      ? formatMoment(moment, MOMENT_STYLE.WEEKDAY_HOUR)
      : formatDate(date, DATE_STYLE.SHORT_DAY);
  const rain = series.precip.find((entry) => entry.date === date);
  const depth = readingNear(series.depth, depthMoment(moment, range), DEPTH_REACH_HOURS[range]);
  return rowsTip(title, [
    { label: TIP_ROW.DEPTH, value: inches(depth) },
    { label: TIP_ROW.TEMP, value: temperature(series, moment, range) },
    {
      label: TIP_ROW.PRECIP,
      value: rain === undefined ? NO_READING : `${tenths(rain.inches)} that day`,
    },
  ]);
}
