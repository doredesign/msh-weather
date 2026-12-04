// The mountain chart's precipitation panel: a dark strip with one bar per day
// or night for the middle forecast's new snow, a whisker for the model range,
// and rain marked in blue. Same rules as the old page.

import { CHART_COLOR } from "./chartColors";
import type { LevelPeriod } from "./dataShapes";
import { formatSnow } from "./format";
import type { MeteogramLayout, Span } from "./meteogramLayout";
import { plotRight, xAt } from "./meteogramLayout";
import { PERIOD_TYPE, periodBounds, rainSpread } from "./mountain";
import { pacificMoment } from "./sunAndClock";
import type { SvgNode } from "./svgNode";
import { DATA_ROLE, round, svg, svgText } from "./svgNode";

export const PERIOD_ROLE = "period";
export const PERIOD_INDEX = "data-period";
const LABEL_FROM_IN = 0.5;
const BAR_FROM_IN = 0.04;
const WHISKER_FROM_IN = 0.15;

interface SnowScale {
  top: number;
  yOf: (inches: number) => number;
}

function snowScale(layout: MeteogramLayout, periods: readonly LevelPeriod[]): SnowScale {
  const top = Math.max(2, Math.ceil(Math.max(...periods.map((period) => period.snow.hi))));
  // 14 px of headroom keeps the labels inside the dark panel.
  const yOf = (inches: number): number =>
    layout.snowTop + layout.snowHeight - (inches / top) * (layout.snowHeight - 14);
  return { top, yOf };
}

function stripNodes(layout: MeteogramLayout, nights: readonly Span[], scale: SnowScale): SvgNode[] {
  const top = layout.snowTop - 2;
  const height = layout.snowHeight + 9;
  const nodes: SvgNode[] = [
    svg("rect", {
      x: layout.left,
      y: top,
      width: plotRight(layout) - layout.left,
      height,
      fill: CHART_COLOR.PRECIP_BACKGROUND,
    }),
    ...nights.map(([from, to]) =>
      svg("rect", {
        x: xAt(layout, from),
        y: top,
        width: xAt(layout, to) - xAt(layout, from),
        height,
        fill: CHART_COLOR.PRECIP_NIGHT,
      }),
    ),
  ];
  for (const value of [0, scale.top / 2, scale.top]) {
    const y = scale.yOf(value);
    const label = `${Number.isInteger(value) ? String(value) : value.toFixed(1)}"`;
    nodes.push(
      svg("line", {
        x1: layout.left,
        x2: plotRight(layout),
        y1: y,
        y2: y,
        stroke: CHART_COLOR.PRECIP_GRID,
        "stroke-width": 1,
      }),
      svgText(
        {
          x: layout.left - 5,
          y: y + 4,
          "text-anchor": "end",
          "font-size": 10.5,
          fill: CHART_COLOR.MUTE,
        },
        label,
      ),
    );
  }
  return nodes;
}

interface Slot {
  left: number;
  right: number;
  center: number;
  barWidth: number;
}

function barNodes(period: LevelPeriod, slot: Slot, scale: SnowScale): SvgNode[] {
  const nodes: SvgNode[] = [];
  const snow = period.snow;
  const half = slot.barWidth / 2;
  const base = scale.yOf(0);
  if (snow.mid > BAR_FROM_IN) {
    const top = scale.yOf(snow.mid);
    const corner = Math.min(4, base - top);
    const [left, right] = [round(slot.center - half), round(slot.center + half)];
    const outline = `M${String(left)},${String(base)} V${String(top + corner)} Q${String(left)},${String(top)} ${String(left + corner)},${String(top)} H${String(right - corner)} Q${String(right)},${String(top)} ${String(right)},${String(top + corner)} V${String(base)} Z`;
    nodes.push(
      svg("path", {
        d: outline,
        fill: period.type === PERIOD_TYPE.MIX ? CHART_COLOR.PRECIP_MIX : CHART_COLOR.PRECIP_SNOW,
      }),
    );
  }
  const isRain = period.type === PERIOD_TYPE.RAIN;
  if (isRain || (period.type === PERIOD_TYPE.MIX && snow.mid <= BAR_FROM_IN)) {
    const fill = isRain ? CHART_COLOR.PRECIP_RAIN : CHART_COLOR.PRECIP_MIX;
    nodes.push(
      svg("rect", {
        x: slot.center - half,
        y: base - 4,
        width: slot.barWidth,
        height: 4,
        rx: 2,
        fill,
      }),
    );
  }
  return nodes;
}

function whiskerAndLabels(period: LevelPeriod, slot: Slot, scale: SnowScale): SvgNode[] {
  const nodes: SvgNode[] = [];
  const snow = period.snow;
  const hasWhisker = snow.hi - snow.lo > WHISKER_FROM_IN;
  if (hasWhisker) {
    const whisker = { stroke: CHART_COLOR.PRECIP_TEXT, "stroke-width": 1.25, opacity: 0.75 };
    nodes.push(
      svg("line", {
        x1: slot.center,
        x2: slot.center,
        y1: scale.yOf(snow.lo),
        y2: scale.yOf(snow.hi),
        ...whisker,
      }),
      svg("line", {
        x1: slot.center - 4,
        x2: slot.center + 4,
        y1: scale.yOf(snow.hi),
        y2: scale.yOf(snow.hi),
        ...whisker,
      }),
    );
  }
  const label = { "text-anchor": "middle", "font-size": 10.5, "font-weight": 600 };
  if (snow.mid >= LABEL_FROM_IN) {
    const y = Math.min(scale.yOf(snow.mid), scale.yOf(snow.hi)) - 5;
    nodes.push(
      svgText({ x: slot.center, y, fill: CHART_COLOR.PRECIP_TEXT, ...label }, formatSnow(snow.mid)),
    );
  }
  // Rain periods: the middle rain amount (inches of water) in blue from half an inch.
  const rain = period.type === PERIOD_TYPE.RAIN ? rainSpread(period).mid : 0;
  if (rain >= LABEL_FROM_IN && snow.mid < LABEL_FROM_IN) {
    const y = Math.min(scale.yOf(0) - 4, hasWhisker ? scale.yOf(snow.hi) : scale.yOf(0)) - 5;
    nodes.push(
      svgText({ x: slot.center, y, fill: CHART_COLOR.PRECIP_RAIN_TEXT, ...label }, rain.toFixed(1)),
    );
  }
  return nodes;
}

function selectedNodes(layout: MeteogramLayout, slot: Slot, scale: SnowScale): SvgNode[] {
  return [
    svg("rect", {
      x: slot.left + 1,
      y: layout.snowTop - 2,
      width: slot.right - slot.left - 2,
      height: layout.snowHeight + 9,
      fill: CHART_COLOR.PRECIP_SELECTED,
      rx: 3,
    }),
    svg("rect", {
      x: slot.left + 3,
      y: scale.yOf(0) + 3,
      width: slot.right - slot.left - 6,
      height: 2,
      fill: CHART_COLOR.PRECIP_TEXT,
      rx: 1,
    }),
  ];
}

export interface SnowPanel {
  nodes: SvgNode[];
  hits: SvgNode[];
}

export function snowPanel(
  layout: MeteogramLayout,
  periods: readonly LevelPeriod[],
  nights: readonly Span[],
  selected: number,
): SnowPanel {
  const scale = snowScale(layout, periods);
  const nodes = stripNodes(layout, nights, scale);
  const hits: SvgNode[] = [];
  periods.forEach((period, index) => {
    const [from, to] = periodBounds(period, pacificMoment);
    const start = Math.max(from, layout.start);
    const end = Math.min(to, layout.end);
    if (end <= start) return;
    const left = xAt(layout, start);
    const right = xAt(layout, end);
    const slot = {
      left,
      right,
      center: (left + right) / 2,
      barWidth: Math.min(layout.isNarrow ? 16 : 22, right - left - 6),
    };
    if (index === selected) nodes.push(...selectedNodes(layout, slot, scale));
    nodes.push(...barNodes(period, slot, scale), ...whiskerAndLabels(period, slot, scale));
    hits.push(
      svg("rect", {
        x: left,
        y: layout.snowTop - 6,
        width: right - left,
        height: layout.snowHeight + 10,
        fill: "transparent",
        class: "cursor-pointer",
        [DATA_ROLE]: PERIOD_ROLE,
        [PERIOD_INDEX]: index,
      }),
    );
  });
  return { nodes, hits };
}
