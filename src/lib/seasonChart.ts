// Snow depth this season: the estimate (or one station's measured depth) since
// October 1, the rough projection through the 7-day forecast and its range
// across models, and the middle half and median of past seasons on the same
// dates, with each depth reported at the sno-park as a ring (plan 09). The
// data rules are the old page's (the projection starts from today's
// depth), and so are its two views: the last 6 weeks, scrolling back through
// the season, or the whole season at once. The drawing is the chosen look's.

import { CHART_COLOR } from "./chartColors";
import { READOUT_ROLE } from "./chartTip";
import type { ClimoBandPoint } from "./climo";
import { lastOf } from "./dataShapes";
import { addDays, calendarDate, DATE_STYLE, formatDate } from "./format";
import type { SeasonChartInput, SeasonFrame, SeasonLines } from "./seasonLayout";
import { AXIS_WIDTH, openingLeft, PAD, seasonFrame, seasonLines, xOf, yOf } from "./seasonLayout";
import type { DepthRange } from "./settings";
import { MID_MONTH_DAY_WIDTH_PX, VERDICT_THRESHOLD_IN } from "./settings";
import type { SvgNode } from "./svgNode";
import { bandPath, DATA_ROLE, linePath, svg, svgText } from "./svgNode";

const FONT = 11;
const EDGE_LABEL_ROOM = 22;
export const REPORTED_ROLE = "reported-depth";

function gridNodes(frame: SeasonFrame): SvgNode[] {
  const nodes: SvgNode[] = [];
  for (let value = 0; value <= frame.top; value += frame.step) {
    const y = yOf(frame, value);
    nodes.push(svg("line", { x1: 0, x2: frame.plotWidth, y1: y, y2: y, stroke: CHART_COLOR.GRID }));
  }
  return nodes;
}

function axisNodes(frame: SeasonFrame): SvgNode[] {
  const nodes: SvgNode[] = [];
  for (let value = 0; value <= frame.top; value += frame.step) {
    const label = value === frame.top ? `${String(value)} in` : String(value);
    const attrs = {
      x: AXIS_WIDTH - 6,
      y: yOf(frame, value) + 4,
      "text-anchor": "end",
      "font-size": FONT,
      fill: CHART_COLOR.MUTE,
    };
    nodes.push(svgText(attrs, label));
  }
  return nodes;
}

function tickAnchor(frame: SeasonFrame, x: number): string {
  if (x < EDGE_LABEL_ROOM) return "start";
  return x > frame.plotWidth - EDGE_LABEL_ROOM ? "end" : "middle";
}

// The 1st of each month, with a grid line as on the old page, and the 15th
// when the days are wide enough.
function dateTicks(frame: SeasonFrame): SvgNode[] {
  const nodes: SvgNode[] = [];
  const showsMidMonth = frame.dayWidth >= MID_MONTH_DAY_WIDTH_PX;
  for (let day = 0; day <= frame.days; day += 1) {
    const date = addDays(frame.start, day);
    const dayOfMonth = calendarDate(date).getUTCDate();
    if (dayOfMonth !== 1 && !(dayOfMonth === 15 && showsMidMonth)) continue;
    const x = xOf(frame, date);
    if (dayOfMonth === 1) {
      nodes.push(
        svg("line", {
          x1: x,
          x2: x,
          y1: PAD.top,
          y2: frame.height - PAD.bottom,
          stroke: CHART_COLOR.GRID,
        }),
      );
    }
    const attrs = {
      x,
      y: frame.height - 8,
      "text-anchor": tickAnchor(frame, x),
      "font-size": FONT,
      fill: CHART_COLOR.MUTE,
    };
    nodes.push(svgText(attrs, formatDate(date, DATE_STYLE.SHORT)));
  }
  return nodes;
}

function climoNodes(frame: SeasonFrame, climo: readonly ClimoBandPoint[]): SvgNode[] {
  if (climo.length < 2) return [];
  const edge = (pick: (point: ClimoBandPoint) => number): [number, number][] =>
    climo.map((point): [number, number] => [xOf(frame, point.date), yOf(frame, pick(point))]);
  return [
    svg("path", {
      d: bandPath(
        edge((point) => point.hi),
        edge((point) => point.lo),
      ),
      fill: CHART_COLOR.PAST_BAND,
      stroke: "none",
    }),
    svg("path", {
      d: linePath(edge((point) => point.mid)),
      fill: "none",
      stroke: CHART_COLOR.MEDIAN,
      "stroke-width": 1.25,
      "stroke-dasharray": "4 3",
    }),
  ];
}

// The line's label sits at the left of the view the chart opens on.
function thinLineNodes(frame: SeasonFrame): SvgNode[] {
  const y = yOf(frame, VERDICT_THRESHOLD_IN.THIN);
  return [
    svg("line", {
      x1: 0,
      x2: frame.plotWidth,
      y1: y,
      y2: y,
      stroke: CHART_COLOR.THRESHOLD,
      "stroke-width": 1,
      "stroke-dasharray": "1 3",
      "stroke-linecap": "round",
    }),
    svgText(
      {
        x: openingLeft(frame) + PAD.left,
        y: y - 5,
        "font-size": FONT,
        fill: CHART_COLOR.THRESHOLD_TEXT,
      },
      `${String(VERDICT_THRESHOLD_IN.THIN)} in`,
    ),
  ];
}

function todayNodes(frame: SeasonFrame, today: string): SvgNode[] {
  const x = xOf(frame, today);
  return [
    svg("line", {
      x1: x,
      x2: x,
      y1: PAD.top - 6,
      y2: frame.height - PAD.bottom,
      stroke: CHART_COLOR.TODAY,
      "stroke-width": 1,
    }),
    svgText(
      {
        x: x - 4,
        y: PAD.top - 8,
        "text-anchor": "end",
        "font-size": FONT,
        fill: CHART_COLOR.MUTE,
      },
      "Today",
    ),
  ];
}

function depthNodes(frame: SeasonFrame, lines: SeasonLines): SvgNode[] {
  const point = ([date, value]: readonly [string, number]): [number, number] => [
    xOf(frame, date),
    yOf(frame, value),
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

// Each depth reported at the sno-park, as a ring on or near the line, so a gap
// between the line and today's number has a visible reason (plan 09).
function reportedNodes(frame: SeasonFrame, lines: SeasonLines): SvgNode[] {
  return lines.reported.map((report) =>
    svg("circle", {
      cx: xOf(frame, report.date),
      cy: yOf(frame, report.depth_in),
      r: 4.5,
      fill: CHART_COLOR.SHEET,
      stroke: CHART_COLOR.INK,
      "stroke-width": 2,
      [DATA_ROLE]: REPORTED_ROLE,
    }),
  );
}

// The readout's line and dot (hidden until the pointer is on the chart), and
// the area that listens for the pointer.
function readoutNodes(frame: SeasonFrame): SvgNode[] {
  const bottom = frame.height - PAD.bottom;
  return [
    svg("line", {
      y1: PAD.top,
      y2: bottom,
      stroke: CHART_COLOR.MUTE,
      "stroke-width": 1,
      visibility: "hidden",
      [DATA_ROLE]: READOUT_ROLE.CROSS,
    }),
    svg("circle", {
      r: 4.5,
      fill: CHART_COLOR.SERIES,
      stroke: CHART_COLOR.SHEET,
      "stroke-width": 2,
      visibility: "hidden",
      [DATA_ROLE]: READOUT_ROLE.DOT,
    }),
    svg("rect", {
      x: 0,
      y: PAD.top,
      width: frame.plotWidth,
      height: bottom - PAD.top,
      fill: "transparent",
      [DATA_ROLE]: READOUT_ROLE.AREA,
    }),
  ];
}

export interface SeasonChart {
  frame: SeasonFrame;
  lines: SeasonLines;
  // The depth scale, which stays put, and the plot, which scrolls.
  axis: SvgNode;
  plot: SvgNode;
}

export function seasonChart(
  input: SeasonChartInput,
  width: number,
  range: DepthRange,
): SeasonChart {
  const lines = seasonLines(input);
  const frame = seasonFrame(lines, width, range);
  const today = lastOf(lines.measured, "snow depth reading")[0];
  const size = (drawingWidth: number): Record<string, string | number> => ({
    viewBox: `0 0 ${String(drawingWidth)} ${String(frame.height)}`,
    width: drawingWidth,
    height: frame.height,
    class: "block max-w-none shrink-0 overflow-visible",
  });
  const axis = svg("svg", { ...size(AXIS_WIDTH), "aria-hidden": "true" }, axisNodes(frame));
  const plot = svg(
    "svg",
    {
      ...size(frame.plotWidth),
      role: "img",
      "aria-label": `${input.name} snow depth since October 1, with the middle half of past seasons and a 7-day projection`,
    },
    [
      ...gridNodes(frame),
      ...dateTicks(frame),
      ...climoNodes(frame, lines.climo),
      ...(input.hasThinLine ? thinLineNodes(frame) : []),
      ...todayNodes(frame, today),
      ...depthNodes(frame, lines),
      ...reportedNodes(frame, lines),
      ...readoutNodes(frame),
    ],
  );
  return { frame, lines, axis, plot };
}
