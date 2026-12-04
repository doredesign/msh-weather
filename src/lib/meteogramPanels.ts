// The mountain chart's temperature (with the freezing level on its own scale)
// and wind panels. Same scales and rules as the old page.

import { CHART_COLOR } from "./chartColors";
import type { MountainLevel, NullableSeries, SpreadSeries } from "./dataShapes";
import { present } from "./format";
import type { MeteogramLayout } from "./meteogramLayout";
import { plotRight, xAt } from "./meteogramLayout";
import type { SvgNode } from "./svgNode";
import { DATA_ROLE, round, svg, svgText } from "./svgNode";

// The lines draw themselves in once, and the bands fade in, when motion is welcome.
export const DRAW_CLASS = "motion-safe:animate-draw";
export const FADE_CLASS = "motion-safe:animate-fade";
const FREEZING_SCALE = { LOW: 2000, HIGH: 10000, LABELS: [2000, 4000, 6000, 8000, 10000] } as const;
const FREEZING_F = 32;

export type YScale = (value: number) => number;

// A band between two series, broken wherever either has no value.
export function gappedBand(
  layout: MeteogramLayout,
  lower: NullableSeries,
  upper: NullableSeries,
  yOf: YScale,
): string {
  let path = "";
  let segment: number[] = [];
  const flush = (): void => {
    if (segment.length > 1) {
      const top = segment.map(
        (i) =>
          `${String(round(xAt(layout, layout.times[i] ?? 0)))},${String(round(yOf(upper[i] ?? 0)))}`,
      );
      const bottom = [...segment]
        .reverse()
        .map(
          (i) =>
            `${String(round(xAt(layout, layout.times[i] ?? 0)))},${String(round(yOf(lower[i] ?? 0)))}`,
        );
      path += `M${top.join("L")}L${bottom.join("L")}Z`;
    }
    segment = [];
  };
  layout.times.forEach((_, i) => {
    if (lower[i] == null || upper[i] == null) flush();
    else segment.push(i);
  });
  flush();
  return path;
}

// A line through a series, lifting the pen wherever it has no value.
export function gappedLine(layout: MeteogramLayout, values: NullableSeries, yOf: YScale): string {
  let path = "";
  let isPenDown = false;
  layout.times.forEach((moment, i) => {
    const value = values[i];
    if (value == null) {
      isPenDown = false;
      return;
    }
    path += `${isPenDown ? "L" : "M"}${String(round(xAt(layout, moment)))},${String(round(yOf(value)))}`;
    isPenDown = true;
  });
  return path;
}

const middleLine = (pathData: string, stroke: string, width: number): SvgNode =>
  svg("path", {
    d: pathData,
    fill: "none",
    stroke,
    "stroke-width": width,
    "stroke-linejoin": "round",
    "stroke-linecap": "round",
    pathLength: 1,
    class: DRAW_CLASS,
  });

const gridLine = (layout: MeteogramLayout, y: number): SvgNode =>
  svg("line", {
    x1: layout.left,
    x2: plotRight(layout),
    y1: y,
    y2: y,
    stroke: CHART_COLOR.GRID,
    "stroke-width": 1,
  });

const axisLabel = (x: number, y: number, text: string): SvgNode =>
  svgText({ x, y, "font-size": 10.5, fill: CHART_COLOR.MUTE, "text-anchor": "end" }, text);

export function temperatureRange(series: SpreadSeries): {
  low: number;
  high: number;
  step: number;
} {
  const values = present([...series.lo, ...series.hi]);
  let low = Math.floor((Math.min(...values) - 2) / 5) * 5;
  let high = Math.ceil((Math.max(...values) + 2) / 5) * 5;
  if (high - low < 15) {
    low = Math.floor(((high + low) / 2 - 7.5) / 5) * 5;
    high = low + 15;
  }
  return { low, high, step: high - low > 40 ? 10 : 5 };
}

export function temperatureScale(layout: MeteogramLayout, series: SpreadSeries): YScale {
  const { low, high } = temperatureRange(series);
  return (value) =>
    layout.tempTop + layout.tempHeight - ((value - low) / (high - low)) * layout.tempHeight;
}

function freezingNodes(layout: MeteogramLayout, level: MountainLevel): SvgNode[] {
  const freezing = level.series.frz;
  if (!freezing?.mid.some((value) => value != null)) return [];
  const yOf: YScale = (value) =>
    layout.tempTop +
    layout.tempHeight -
    ((Math.max(FREEZING_SCALE.LOW, Math.min(FREEZING_SCALE.HIGH, value)) - FREEZING_SCALE.LOW) /
      (FREEZING_SCALE.HIGH - FREEZING_SCALE.LOW)) *
      layout.tempHeight;
  const right = plotRight(layout);
  const elevationY = yOf(level.elev_ft);
  return [
    ...FREEZING_SCALE.LABELS.map((value) =>
      svgText(
        { x: right + 5, y: yOf(value) + 4, "font-size": 10.5, fill: CHART_COLOR.MUTE },
        `${String(value / 1000)}k`,
      ),
    ),
    svgText(
      {
        x: layout.width,
        y: 12,
        "text-anchor": "end",
        "font-size": 11.5,
        fill: CHART_COLOR.INK_SOFT,
        "font-weight": 500,
      },
      "Freezing level, ft",
    ),
    svg("path", {
      d: gappedBand(layout, freezing.lo, freezing.hi, yOf),
      fill: CHART_COLOR.FREEZING_BAND,
      class: FADE_CLASS,
    }),
    middleLine(gappedLine(layout, freezing.mid, yOf), CHART_COLOR.FREEZING, 1.5),
    svg("path", {
      d: `M${String(right + 1)},${String(round(elevationY))} l-6,-4.5 v9 Z`,
      fill: CHART_COLOR.FREEZING,
    }),
    svg("line", {
      x1: layout.left,
      x2: right,
      y1: elevationY,
      y2: elevationY,
      stroke: CHART_COLOR.FREEZING,
      "stroke-width": 1,
      opacity: 0.35,
    }),
  ];
}

export function temperaturePanel(layout: MeteogramLayout, level: MountainLevel): SvgNode[] {
  const temps = level.series.t;
  const { low, high, step } = temperatureRange(temps);
  const yOf = temperatureScale(layout, temps);
  const nodes: SvgNode[] = [];
  for (let value = low; value <= high; value += step) {
    nodes.push(
      gridLine(layout, yOf(value)),
      axisLabel(layout.left - 5, yOf(value) + 4, `${String(value)}°`),
    );
  }
  if (FREEZING_F > low && FREEZING_F < high) {
    const y = yOf(FREEZING_F);
    nodes.push(
      svg("line", {
        x1: layout.left,
        x2: plotRight(layout),
        y1: y,
        y2: y,
        stroke: CHART_COLOR.SERIES,
        "stroke-width": 1,
        opacity: 0.55,
      }),
      svgText(
        {
          x: plotRight(layout) - 2,
          y: y - 4,
          "text-anchor": "end",
          "font-size": 10,
          fill: CHART_COLOR.INK_SOFT,
        },
        "32° freezing",
      ),
    );
  }
  return [
    ...nodes,
    ...freezingNodes(layout, level),
    svg("path", {
      d: gappedBand(layout, temps.lo, temps.hi, yOf),
      fill: CHART_COLOR.BAND,
      class: FADE_CLASS,
    }),
    middleLine(gappedLine(layout, temps.mid, yOf), CHART_COLOR.SERIES, 2),
  ];
}

export function windTop(series: SpreadSeries): number {
  const highs = present(series.hi);
  return Math.max(20, Math.ceil(Math.max(...(highs.length > 0 ? highs : [0])) / 10) * 10);
}

export function windScale(layout: MeteogramLayout, series: SpreadSeries): YScale {
  const top = windTop(series);
  return (value) => layout.windTop + layout.windHeight - (value / top) * layout.windHeight;
}

const ARROW = "M0,-10 L6.5,-1.5 L1.75,-1.5 L1.75,10 L-1.75,10 L-1.75,-1.5 L-6.5,-1.5 Z";

// Arrows point where the wind blows to: every 6 hours, every 12 on narrow screens.
function windArrows(layout: MeteogramLayout, level: MountainLevel): SvgNode[] {
  const every = layout.isNarrow ? 4 : 2;
  const arrows: SvgNode[] = [];
  for (let i = 0; i < layout.times.length; i += every) {
    const direction = level.series.dir[i];
    if (direction == null || level.series.wind.mid[i] == null) continue;
    const transform = `translate(${String(round(xAt(layout, layout.times[i] ?? 0)))},${String(layout.arrowY)}) rotate(${String(direction + 180)})`;
    arrows.push(
      svg("path", {
        d: ARROW,
        transform,
        fill: CHART_COLOR.INK,
        stroke: CHART_COLOR.SHEET,
        "stroke-width": 1,
        "stroke-linejoin": "round",
      }),
    );
  }
  return arrows;
}

export function windPanel(layout: MeteogramLayout, level: MountainLevel): SvgNode[] {
  const wind = level.series.wind;
  const top = windTop(wind);
  const yOf = windScale(layout, wind);
  const nodes = [0, top / 2, top].flatMap((value) => [
    gridLine(layout, yOf(value)),
    axisLabel(layout.left - 5, yOf(value) + 4, String(value)),
  ]);
  if (present(wind.hi).length === 0) {
    const message = "No wind from these models at this elevation";
    return [
      ...nodes,
      svgText(
        {
          x: layout.left + 6,
          y: layout.windTop + layout.windHeight / 2,
          "font-size": 11,
          fill: CHART_COLOR.MUTE,
        },
        message,
      ),
    ];
  }
  return [
    ...nodes,
    svg("path", {
      d: gappedBand(layout, wind.lo, wind.hi, yOf),
      fill: CHART_COLOR.BAND,
      class: FADE_CLASS,
    }),
    middleLine(gappedLine(layout, wind.mid, yOf), CHART_COLOR.SERIES, 2),
    ...windArrows(layout, level),
  ];
}

export const HOVER_ROLE = {
  AREA: "hover-area",
  CROSS: "hover-cross",
  TEMP_DOT: "hover-temp",
  WIND_DOT: "hover-wind",
} as const;

// The crosshair, its two dots and the area that answers the pointer.
export function hoverNodes(layout: MeteogramLayout): SvgNode[] {
  const bottom = layout.windTop + layout.windHeight;
  const dot = (role: string): SvgNode =>
    svg("circle", {
      r: 4.5,
      fill: CHART_COLOR.SERIES,
      stroke: CHART_COLOR.SHEET,
      "stroke-width": 2,
      visibility: "hidden",
      [DATA_ROLE]: role,
    });
  return [
    svg("line", {
      y1: layout.tempTop,
      y2: bottom,
      stroke: CHART_COLOR.MUTE,
      "stroke-width": 1,
      visibility: "hidden",
      [DATA_ROLE]: HOVER_ROLE.CROSS,
    }),
    dot(HOVER_ROLE.TEMP_DOT),
    dot(HOVER_ROLE.WIND_DOT),
    svg("rect", {
      x: layout.left,
      y: layout.tempTop,
      width: plotRight(layout) - layout.left,
      height: bottom - layout.tempTop,
      fill: "transparent",
      [DATA_ROLE]: HOVER_ROLE.AREA,
    }),
  ];
}
