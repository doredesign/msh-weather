// Snow depth this season: the estimate since October 1, the rough projection
// through the 7-day forecast and its range across models, and the middle half
// and median of past seasons on the same dates. The data rules are the old
// page's (the projection starts from today's estimate); the drawing is the
// chosen look's.

import { CHART_COLOR } from "./chartColors";
import type { ClimoBandPoint } from "./climo";
import { climoBandPoint } from "./climo";
import type { ClimoSeries, DatedRange, DatedValue } from "./dataShapes";
import { firstOf, lastOf } from "./dataShapes";
import { addDays, calendarDate, DATE_STYLE, daysBetween, formatDate } from "./format";
import { VERDICT_THRESHOLD_IN } from "./settings";
import type { SvgNode } from "./svgNode";
import { bandPath, linePath, svg, svgText } from "./svgNode";

export interface SeasonChartInput {
  name: string;
  series: readonly DatedValue[];
  projection: readonly DatedValue[];
  projectionRange: readonly DatedRange[];
  climo: ClimoSeries | undefined;
}

const NARROW_BELOW = 500;
const TICKS_HIDE_MID_MONTH_BELOW = 420;
const MARGIN = { left: 34, right: 14, top: 18, bottom: 26 } as const;
const MIN_TOP_IN = 12;
const FONT = 11;

export interface SeasonScale {
  width: number;
  height: number;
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
  return { measured: input.series.map(([date, value]) => [date, value]), projected, range, climo };
}

export function seasonStep(highest: number): number {
  if (highest > 30) return 12;
  return highest > 15 ? 6 : 3;
}

export function seasonScale(lines: SeasonLines, width: number): SeasonScale {
  const highest = Math.max(
    MIN_TOP_IN,
    ...lines.measured.map(([, value]) => value),
    ...lines.projected.map(([, value]) => value),
    ...lines.range.map(([, , high]) => high),
    ...lines.climo.map((point) => point.hi),
  );
  const step = seasonStep(highest);
  const start = firstOf(lines.measured, "snow depth reading")[0];
  return {
    width,
    height: width < NARROW_BELOW ? 230 : 290,
    days: Math.max(1, daysBetween(start, lastOf(lines.projected, "projection day")[0])),
    start,
    top: Math.ceil(highest / step) * step,
    step,
  };
}

const xOf = (scale: SeasonScale, date: string): number =>
  MARGIN.left +
  (daysBetween(scale.start, date) / scale.days) * (scale.width - MARGIN.left - MARGIN.right);
const yOf = (scale: SeasonScale, inches: number): number =>
  scale.height - MARGIN.bottom - (inches / scale.top) * (scale.height - MARGIN.top - MARGIN.bottom);

function gridNodes(scale: SeasonScale): SvgNode[] {
  const nodes: SvgNode[] = [];
  for (let value = 0; value <= scale.top; value += scale.step) {
    const y = yOf(scale, value);
    nodes.push(
      svg("line", {
        x1: MARGIN.left,
        x2: scale.width - MARGIN.right,
        y1: y,
        y2: y,
        stroke: CHART_COLOR.GRID,
      }),
    );
    const label = value === scale.top ? `${String(value)} in` : String(value);
    nodes.push(
      svgText(
        {
          x: MARGIN.left - 6,
          y: y + 4,
          "text-anchor": "end",
          "font-size": FONT,
          fill: CHART_COLOR.MUTE,
        },
        label,
      ),
    );
  }
  return nodes;
}

// The 1st of each month, and the 15th when there is room.
function dateTicks(scale: SeasonScale): SvgNode[] {
  const nodes: SvgNode[] = [];
  for (let day = 0; day <= scale.days; day += 1) {
    const date = addDays(scale.start, day);
    const dayOfMonth = calendarDate(date).getUTCDate();
    const isMidMonth = dayOfMonth === 15 && scale.width >= TICKS_HIDE_MID_MONTH_BELOW;
    if (dayOfMonth !== 1 && !isMidMonth) continue;
    const attrs = {
      x: xOf(scale, date),
      y: scale.height - 8,
      "text-anchor": "middle",
      "font-size": FONT,
      fill: CHART_COLOR.MUTE,
    };
    nodes.push(svgText(attrs, formatDate(date, DATE_STYLE.SHORT)));
  }
  return nodes;
}

function climoNodes(scale: SeasonScale, climo: readonly ClimoBandPoint[]): SvgNode[] {
  if (climo.length < 2) return [];
  const upper = climo.map((point): [number, number] => [
    xOf(scale, point.date),
    yOf(scale, point.hi),
  ]);
  const lower = climo.map((point): [number, number] => [
    xOf(scale, point.date),
    yOf(scale, point.lo),
  ]);
  const middle = climo.map((point): [number, number] => [
    xOf(scale, point.date),
    yOf(scale, point.mid),
  ]);
  return [
    svg("path", { d: bandPath(upper, lower), fill: CHART_COLOR.PAST_BAND, stroke: "none" }),
    svg("path", {
      d: linePath(middle),
      fill: "none",
      stroke: CHART_COLOR.MEDIAN,
      "stroke-width": 1.25,
      "stroke-dasharray": "4 3",
    }),
  ];
}

function thresholdNodes(scale: SeasonScale): SvgNode[] {
  const y = yOf(scale, VERDICT_THRESHOLD_IN.THIN);
  return [
    svg("line", {
      x1: MARGIN.left,
      x2: scale.width - MARGIN.right,
      y1: y,
      y2: y,
      stroke: CHART_COLOR.THRESHOLD,
      "stroke-width": 1,
      "stroke-dasharray": "1 3",
      "stroke-linecap": "round",
    }),
    svgText(
      { x: MARGIN.left + 4, y: y - 5, "font-size": FONT, fill: CHART_COLOR.THRESHOLD_TEXT },
      `${String(VERDICT_THRESHOLD_IN.THIN)} in`,
    ),
  ];
}

function todayNodes(scale: SeasonScale, today: string): SvgNode[] {
  const x = xOf(scale, today);
  return [
    svg("line", {
      x1: x,
      x2: x,
      y1: MARGIN.top - 6,
      y2: scale.height - MARGIN.bottom,
      stroke: CHART_COLOR.TODAY,
      "stroke-width": 1,
    }),
    svgText(
      {
        x: x - 4,
        y: MARGIN.top - 8,
        "text-anchor": "end",
        "font-size": FONT,
        fill: CHART_COLOR.MUTE,
      },
      "Today",
    ),
  ];
}

function depthNodes(scale: SeasonScale, lines: SeasonLines): SvgNode[] {
  const point = ([date, value]: readonly [string, number]): [number, number] => [
    xOf(scale, date),
    yOf(scale, value),
  ];
  const upper = lines.range.map(([date, , high]) => point([date, high]));
  const lower = lines.range.map(([date, low]) => point([date, low]));
  const [centerX, centerY] = point(lastOf(lines.measured, "snow depth reading"));
  return [
    svg("path", { d: bandPath(upper, lower), fill: CHART_COLOR.BAND, stroke: "none" }),
    svg("path", {
      d: linePath(lines.projected.map(point)),
      fill: "none",
      stroke: CHART_COLOR.SERIES,
      "stroke-width": 2,
      "stroke-dasharray": "5 4",
    }),
    svg("path", {
      d: linePath(lines.measured.map(point)),
      fill: "none",
      stroke: CHART_COLOR.SERIES,
      "stroke-width": 2.5,
      "stroke-linejoin": "round",
    }),
    svg("circle", {
      cx: centerX,
      cy: centerY,
      r: 4.5,
      fill: CHART_COLOR.SERIES,
      stroke: CHART_COLOR.SHEET,
      "stroke-width": 2,
    }),
  ];
}

export function seasonChart(input: SeasonChartInput, width: number): SvgNode {
  const lines = seasonLines(input);
  const scale = seasonScale(lines, width);
  const today = lastOf(lines.measured, "snow depth reading")[0];
  return svg(
    "svg",
    {
      viewBox: `0 0 ${String(width)} ${String(scale.height)}`,
      width,
      height: scale.height,
      role: "img",
      "aria-label": `${input.name} snow depth since October 1, with the middle half of past seasons and a 7-day projection`,
      class: "block h-auto max-w-full overflow-visible",
    },
    [
      ...gridNodes(scale),
      ...dateTicks(scale),
      ...climoNodes(scale, lines.climo),
      ...thresholdNodes(scale),
      ...todayNodes(scale, today),
      ...depthNodes(scale, lines),
    ],
  );
}
