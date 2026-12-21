// One station's last days or weeks (plan 14): three strips on one time axis,
// snow depth, temperature against freezing, and each day's precipitation. A
// line is dashed across a stretch with no reading, so a gap never looks
// measured. The readout for a moment is stationHistoryTip.ts.

import { CHART_COLOR } from "./chartColors";
import type { HistoryFrame, HistoryInput } from "./stationHistoryFrame";
import {
  HISTORY_PAD,
  historyFrame,
  historyTicks,
  plotRight,
  xOfMoment,
} from "./stationHistoryFrame";
import type { DayAmount, DayRange, Point, StationSeries } from "./stationReadings";
import { dayStart } from "./stationReadings";
import { FREEZING_F, LINE_GAP_HOURS, STATION_RANGE } from "./stationSettings";
import type { SvgNode } from "./svgNode";
import { bandPath, linePath, svg, svgText } from "./svgNode";

const MS_PER_HOUR = 3_600_000;
const MS_PER_DAY = 24 * MS_PER_HOUR;
const FONT = 10.5;
const PAD = HISTORY_PAD;
const AXIS_ROOM = 18;
const STRIP_HEIGHT = { DEPTH: 132, TEMP: 84, PRECIP: 82 } as const;
const DEPTH_STEP_IN = 12;
const TEMP_STEP_F = 10;

export interface History {
  frame: HistoryFrame;
  depth: SvgNode;
  temp: SvgNode;
  precip: SvgNode;
}

interface Strip {
  frame: HistoryFrame;
  height: number;
  low: number;
  high: number;
  hasAxis: boolean;
}

const baseOf = (strip: Strip): number => strip.height - (strip.hasAxis ? AXIS_ROOM : 4);
const yOf = (strip: Strip, value: number): number =>
  PAD.top + (1 - (value - strip.low) / (strip.high - strip.low)) * (baseOf(strip) - PAD.top);

function grid(strip: Strip, values: readonly number[], unit: string): SvgNode[] {
  const right = plotRight(strip.frame);
  const nodes = historyTicks(strip.frame).map(({ moment }) => {
    const x = xOfMoment(strip.frame, moment);
    return svg("line", { x1: x, x2: x, y1: PAD.top, y2: baseOf(strip), stroke: CHART_COLOR.GRID });
  });
  for (const value of values) {
    const y = yOf(strip, value);
    nodes.push(
      svg("line", { x1: PAD.left, x2: right, y1: y, y2: y, stroke: CHART_COLOR.GRID }),
      svgText(
        { x: right + 6, y: y + 3.5, "font-size": FONT, fill: CHART_COLOR.MUTE },
        `${String(Math.round(value))}${unit}`,
      ),
    );
  }
  return nodes;
}

function axis(strip: Strip): SvgNode[] {
  const nodes: SvgNode[] = [];
  let lastRight = Number.NEGATIVE_INFINITY;
  for (const { moment, label } of historyTicks(strip.frame)) {
    const x = xOfMoment(strip.frame, moment) + 3;
    const width = label.length * 5.6;
    if (x < lastRight + 6 || x + width > plotRight(strip.frame)) continue;
    nodes.push(
      svgText({ x, y: strip.height - 4, "font-size": FONT, fill: CHART_COLOR.MUTE }, label),
    );
    lastRight = x + width;
  }
  return nodes;
}

// The points as a line: solid where readings follow each other, dashed across a gap.
function gapLine(
  strip: Strip,
  points: readonly Point[],
  stroke: { color: string; width: number },
): SvgNode[] {
  const gap = LINE_GAP_HOURS[strip.frame.range] * MS_PER_HOUR;
  const spot = (point: Point): [number, number] => [
    xOfMoment(strip.frame, point[0]),
    yOf(strip, point[1]),
  ];
  let solid = "";
  let dashed = "";
  let run: [number, number][] = [];
  points.forEach((point, index) => {
    const before = points[index - 1];
    if (before !== undefined && point[0] - before[0] > gap) {
      solid += linePath(run);
      dashed += linePath([spot(before), spot(point)]);
      run = [];
    }
    run.push(spot(point));
  });
  solid += linePath(run);
  const look = {
    fill: "none",
    stroke: stroke.color,
    "stroke-width": stroke.width,
    "stroke-linejoin": "round",
    "stroke-linecap": "round",
  };
  const nodes = [svg("path", { ...look, d: solid })];
  if (dashed !== "")
    nodes.push(svg("path", { ...look, d: dashed, "stroke-dasharray": "2 4", opacity: 0.75 }));
  return nodes;
}

// Everything a strip draws from its readings is clipped to its plot.
function stripNode(
  strip: Strip,
  id: string,
  parts: { back: SvgNode[]; plot: SvgNode[]; front: SvgNode[] },
): SvgNode {
  const { frame, height } = strip;
  const clip = svg("clipPath", { id }, [
    svg("rect", { x: PAD.left, y: 0, width: plotRight(frame) - PAD.left + 6, height }),
  ]);
  return svg(
    "svg",
    {
      width: frame.width,
      height,
      viewBox: `0 0 ${String(frame.width)} ${String(height)}`,
      class: "block",
    },
    [
      clip,
      ...parts.back,
      svg("g", { "clip-path": `url(#${id})` }, parts.plot),
      ...parts.front,
      ...(strip.hasAxis ? axis(strip) : []),
    ],
  );
}

// A point just before the strip's start is kept, so its line enters from the edge.
const inView = (frame: HistoryFrame, points: readonly Point[]): Point[] =>
  points.filter(([moment]) => moment >= frame.from - MS_PER_DAY && moment <= frame.to);

function depthStrip(frame: HistoryFrame, series: StationSeries): SvgNode {
  const points = inView(frame, series.depth);
  const deepest = Math.max(0, ...points.map((point) => point[1]));
  const high = Math.max(DEPTH_STEP_IN, Math.ceil((deepest * 1.08) / DEPTH_STEP_IN) * DEPTH_STEP_IN);
  const strip: Strip = { frame, height: STRIP_HEIGHT.DEPTH, low: 0, high, hasAxis: false };
  const base = baseOf(strip);
  const spots = points.map((point): [number, number] => [
    xOfMoment(frame, point[0]),
    yOf(strip, point[1]),
  ]);
  const plot: SvgNode[] = [];
  const first = spots[0];
  const last = spots.at(-1);
  if (first !== undefined && last !== undefined) {
    plot.push(
      svg("path", {
        d: `${linePath([...spots, [last[0], base], [first[0], base]])}Z`,
        fill: CHART_COLOR.BAND,
      }),
      ...gapLine(strip, points, { color: CHART_COLOR.SERIES, width: 2 }),
      svg("circle", {
        cx: last[0],
        cy: last[1],
        r: 4,
        fill: CHART_COLOR.SERIES,
        stroke: CHART_COLOR.SHEET,
        "stroke-width": 2,
      }),
    );
  }
  return stripNode(strip, "station-depth-plot", {
    back: grid(strip, [0, high / 2, high], ""),
    plot,
    front: [],
  });
}

function ribbon(strip: Strip, days: readonly DayRange[]): SvgNode[] {
  const at = (day: DayRange, value: number): [number, number] => [
    xOfMoment(strip.frame, dayStart(day.date) + MS_PER_DAY / 2),
    yOf(strip, value),
  ];
  const highs = days.map((day) => at(day, day.high));
  const lows = days.map((day) => at(day, day.low));
  if (highs.length < 2) return [];
  const edge = { fill: "none", stroke: CHART_COLOR.INK_SOFT, "stroke-width": 1.25 };
  return [
    svg("path", { d: bandPath(highs, lows), fill: CHART_COLOR.INK_SOFT, opacity: 0.22 }),
    svg("path", { ...edge, d: linePath(highs) }),
    svg("path", { ...edge, d: linePath(lows) }),
  ];
}

function tempStrip(frame: HistoryFrame, series: StationSeries): SvgNode {
  const isHourly = frame.range === STATION_RANGE.WEEK;
  const line = inView(frame, series.temp);
  const days = series.highLow.filter((day) => dayStart(day.date) >= frame.from - MS_PER_DAY);
  const values = isHourly
    ? line.map((point) => point[1])
    : days.flatMap((day) => [day.low, day.high]);
  const low = Math.floor((Math.min(FREEZING_F - 2, ...values) - 2) / TEMP_STEP_F) * TEMP_STEP_F;
  const high = Math.ceil((Math.max(FREEZING_F + 2, ...values) + 2) / TEMP_STEP_F) * TEMP_STEP_F;
  const strip: Strip = { frame, height: STRIP_HEIGHT.TEMP, low, high, hasAxis: false };
  const freezing = yOf(strip, FREEZING_F);
  const plot = isHourly
    ? gapLine(strip, line, { color: CHART_COLOR.INK_SOFT, width: 1.75 })
    : ribbon(strip, days);
  plot.push(
    svg("line", {
      x1: PAD.left,
      x2: plotRight(frame),
      y1: freezing,
      y2: freezing,
      stroke: CHART_COLOR.FREEZING,
      "stroke-width": 1.25,
      "stroke-dasharray": "5 4",
    }),
  );
  const label = svgText(
    {
      x: plotRight(frame) + 6,
      y: freezing + 3.5,
      "font-size": FONT,
      "font-weight": 600,
      fill: CHART_COLOR.FREEZING,
    },
    `${String(FREEZING_F)}°`,
  );
  return stripNode(strip, "station-temp-plot", {
    back: grid(strip, [low, high], "°"),
    plot,
    front: [label],
  });
}

function precipStrip(frame: HistoryFrame, days: readonly DayAmount[]): SvgNode {
  const shown = days.filter((day) => dayStart(day.date) + MS_PER_DAY > frame.from);
  const high = Math.max(1, Math.ceil(Math.max(0, ...shown.map((day) => day.inches))));
  const strip: Strip = { frame, height: STRIP_HEIGHT.PRECIP, low: 0, high, hasAxis: true };
  const base = baseOf(strip);
  const dayWidth = xOfMoment(frame, frame.from + MS_PER_DAY) - xOfMoment(frame, frame.from);
  const barWidth = Math.max(1.5, Math.min(22, dayWidth * 0.62));
  const plot = shown
    .filter((day) => day.inches > 0)
    .map((day) => {
      const x = xOfMoment(frame, dayStart(day.date) + MS_PER_DAY / 2);
      const y = yOf(strip, day.inches);
      return svg("rect", {
        x: x - barWidth / 2,
        y,
        width: barWidth,
        height: base - y,
        rx: Math.min(3, barWidth / 2),
        fill: CHART_COLOR.RAIN,
      });
    });
  return stripNode(strip, "station-precip-plot", {
    back: grid(strip, [0, high], ""),
    plot,
    front: [],
  });
}

export function stationHistory(input: HistoryInput): History {
  const frame = historyFrame(input);
  return {
    frame,
    depth: depthStrip(frame, input.series),
    temp: tempStrip(frame, input.series),
    precip: precipStrip(frame, input.series.precip),
  };
}
