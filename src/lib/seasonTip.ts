// The snow depth chart's readout for one day, as the old page had it: the
// day's depth (estimated, measured or projected), any depth reported at the
// sno-park that day (plan 09), the models' range on a
// forecast day, past seasons' median and middle half, and what the estimate's
// stations measured that day.

import type { Tip, TipRow } from "./chartTip";
import { rowsTip } from "./chartTip";
import { lastOf } from "./dataShapes";
import { DATE_STYLE, formatDate, formatInches } from "./format";
import { REPORT_SOURCE_NAME } from "./reportSettings";
import type { SeasonLines } from "./seasonLayout";
import type { DepthKind, StationDepths } from "./seasonSource";
import { DEPTH_KIND, SNOTEL_SUFFIX } from "./seasonSource";

const READING_LABEL: Record<DepthKind, string> = {
  [DEPTH_KIND.ESTIMATE]: "Estimated",
  [DEPTH_KIND.MEASURED]: "Measured",
};
const PROJECTED_LABEL = "Projected";

const inchesText = (value: number | null | undefined): string => `${formatInches(value)} in`;
const rangeText = (low: number, high: number): string =>
  `${formatInches(low)} to ${formatInches(high)} in`;

const onDate = <T extends readonly [string, ...unknown[]]>(
  items: readonly T[],
  date: string,
): T | undefined => items.find((item) => item[0] === date);

// The depth the line shows on a date: the reading, or the projection after today.
export function depthOn(lines: SeasonLines, date: string): number | null {
  const reading = onDate(lines.measured, date) ?? onDate(lines.projected, date);
  return reading === undefined ? null : reading[1];
}

export function seasonTip(
  lines: SeasonLines,
  date: string,
  kind: DepthKind,
  stations: readonly StationDepths[],
): Tip {
  const today = lastOf(lines.measured, "snow depth reading")[0];
  const isForecast = date > today;
  const rows: TipRow[] = [
    {
      label: isForecast ? PROJECTED_LABEL : READING_LABEL[kind],
      value: inchesText(depthOn(lines, date)),
    },
  ];
  for (const report of lines.reported.filter((item) => item.date === date)) {
    rows.push({
      label: `${REPORT_SOURCE_NAME[report.source]} report`,
      value: inchesText(report.depth_in),
    });
  }
  const range = onDate(lines.range, date);
  if (isForecast && range !== undefined) {
    rows.push({ label: "Model range", value: rangeText(range[1], range[2]) });
  }
  const past = lines.climo.find((point) => point.date === date);
  if (past !== undefined) {
    rows.push({ label: "Past median", value: inchesText(past.mid) });
    rows.push({ label: "Middle half", value: rangeText(past.lo, past.hi) });
  }
  for (const station of stations) {
    const reading = onDate(station.series, date);
    if (reading !== undefined) {
      rows.push({ label: `${station.name}${SNOTEL_SUFFIX}`, value: inchesText(reading[1]) });
    }
  }
  return rowsTip(formatDate(date, DATE_STYLE.SHORT_DAY), rows);
}
