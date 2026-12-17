// The snow depth chart's layout: which lines it draws from the data (the old
// page's rules: the projection starts from today's depth) and where each day
// and depth sits, in the old page's two views: the last 6 weeks, scrolling back
// through the season, or the whole season at once. The drawing is seasonChart.ts.

import type { ClimoBandPoint } from "./climo";
import { climoBandPoint } from "./climo";
import type { ClimoSeries, DatedRange, DatedValue, ReportedDepth } from "./dataShapes";
import { firstOf, lastOf } from "./dataShapes";
import { addDays, daysBetween } from "./format";
import type { DepthRange } from "./settings";
import { DEPTH_RANGE, MIN_DAY_WIDTH_PX, RECENT_WINDOW_DAYS } from "./settings";

export interface SeasonChartInput {
  name: string;
  series: readonly DatedValue[];
  projection: readonly DatedValue[];
  projectionRange: readonly DatedRange[];
  climo: ClimoSeries | undefined;
  // The sno-park verdict's thin-cover line; a station's chart leaves it out.
  hasThinLine: boolean;
  // Depths reported at the sno-park, drawn as dots; none on a station's chart.
  reported: readonly ReportedDepth[];
}

const NARROW_BELOW = 500;
// The depth scale sits in its own drawing on the left, so it stays put while
// the plot scrolls back through the season.
export const AXIS_WIDTH = 34;
export const PAD = { left: 6, right: 14, top: 18, bottom: 26 } as const;
const MIN_TOP_IN = 12;

// How the season is laid out: the whole chart's width, the part of the plot in
// view at once, and the plot's full width, wider than the view when it scrolls.
export interface SeasonFrame {
  width: number;
  height: number;
  visibleWidth: number;
  plotWidth: number;
  dayWidth: number;
  days: number;
  start: string;
  top: number;
  step: number;
}

export interface SeasonLines {
  measured: [string, number][];
  projected: [string, number][];
  range: [string, number, number][];
  climo: ClimoBandPoint[];
  // The reported depths within the line's days.
  reported: ReportedDepth[];
}

// The projection and its range start at today's estimate and take only later days.
export function seasonLines(input: SeasonChartInput): SeasonLines {
  const [today, depth] = lastOf(input.series, "snow depth reading");
  const projected: [string, number][] = [
    [today, depth],
    ...input.projection
      .filter(([date]) => date > today)
      .map(([date, value]): [string, number] => [date, value]),
  ];
  const range: [string, number, number][] = [
    [today, depth, depth],
    ...input.projectionRange
      .filter(([date]) => date > today)
      .map(([date, low, high]): [string, number, number] => [date, low, high]),
  ];
  const start = firstOf(input.series, "snow depth reading")[0];
  const end = lastOf(projected, "projection day")[0];
  const climo: ClimoBandPoint[] = [];
  const climoSeries = input.climo;
  if (climoSeries !== undefined) {
    for (let day = 0; day <= daysBetween(start, end); day += 1) {
      const point = climoBandPoint(climoSeries, addDays(start, day));
      if (point !== null) climo.push(point);
    }
  }
  const reported = input.reported.filter((report) => report.date >= start && report.date <= today);
  return {
    measured: input.series.map(([date, value]) => [date, value]),
    projected,
    range,
    climo,
    reported,
  };
}

export function seasonStep(highest: number): number {
  if (highest > 30) return 12;
  return highest > 15 ? 6 : 3;
}

function highestDepth(lines: SeasonLines): number {
  return Math.max(
    MIN_TOP_IN,
    ...lines.measured.map(([, value]) => value),
    ...lines.projected.map(([, value]) => value),
    ...lines.range.map(([, , high]) => high),
    ...lines.climo.map((point) => point.hi),
    ...lines.reported.map((report) => report.depth_in),
  );
}

// The recent view fits RECENT_WINDOW_DAYS in the view and lets the rest scroll;
// the whole season fits the view.
export function seasonFrame(lines: SeasonLines, width: number, range: DepthRange): SeasonFrame {
  const step = seasonStep(highestDepth(lines));
  const start = firstOf(lines.measured, "snow depth reading")[0];
  const days = Math.max(1, daysBetween(start, lastOf(lines.projected, "projection day")[0]));
  const visibleWidth = width - AXIS_WIDTH;
  const usable = visibleWidth - PAD.left - PAD.right;
  const dayWidth =
    range === DEPTH_RANGE.SEASON
      ? usable / days
      : Math.max(usable / Math.min(days, RECENT_WINDOW_DAYS), MIN_DAY_WIDTH_PX);
  return {
    width,
    height: width < NARROW_BELOW ? 230 : 290,
    visibleWidth,
    plotWidth: Math.max(visibleWidth, days * dayWidth + PAD.left + PAD.right),
    dayWidth,
    days,
    start,
    top: Math.ceil(highestDepth(lines) / step) * step,
    step,
  };
}

// Whether the plot is wider than its view, so the reader can scroll back.
export function scrollsBack(frame: SeasonFrame): boolean {
  return frame.plotWidth > frame.visibleWidth + 1;
}

// Where the view opens: at the plot's right end, today and the forecast.
export const openingLeft = (frame: SeasonFrame): number => frame.plotWidth - frame.visibleWidth;

export const xOf = (frame: SeasonFrame, date: string): number =>
  PAD.left + daysBetween(frame.start, date) * frame.dayWidth;
export const yOf = (frame: SeasonFrame, inches: number): number =>
  frame.height - PAD.bottom - (inches / frame.top) * (frame.height - PAD.top - PAD.bottom);

// The date nearest a point on the plot, kept within the chart's days.
export function dateAt(frame: SeasonFrame, x: number): string {
  const day = Math.round((x - PAD.left) / frame.dayWidth);
  return addDays(frame.start, Math.min(frame.days, Math.max(0, day)));
}
