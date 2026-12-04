// This date in past seasons: one bar per season for the estimated depth around
// today's date, and this season's estimate now. Same values as the old page,
// and the same readout on each row.

import { CHART_COLOR } from "./chartColors";
import type { Tip } from "./chartTip";
import { HIT_INDEX, READOUT_ROLE, rowsTip } from "./chartTip";
import type { SeasonValue } from "./climo";
import { formatInches } from "./format";
import { SKIABLE_DEPTH_IN, VERDICT_THRESHOLD_IN } from "./settings";
import type { SvgNode } from "./svgNode";
import { DATA_ROLE, svg, svgText } from "./svgNode";

const ROW_HEIGHT = 19;
const MARGIN = { left: 62, right: 40, top: 4, bottom: 22 } as const;

export interface PastRow {
  label: string;
  inches: number;
  isNow: boolean;
}

export function pastRows(values: readonly SeasonValue[], now: number | null): PastRow[] {
  return [
    ...values.map((value) => ({ label: value.season, inches: value.inches, isNow: false })),
    { label: "Now", inches: now ?? 0, isNow: true },
  ];
}

function axisMax(rows: readonly PastRow[]): { top: number; step: number } {
  const highest = Math.max(VERDICT_THRESHOLD_IN.GOOD, ...rows.map((row) => row.inches));
  const step = highest > 60 ? 24 : 12;
  return { top: Math.ceil(highest / step) * step, step };
}

export function pastTip(row: PastRow): Tip {
  return rowsTip(row.isNow ? "This season, now" : `${row.label} season`, [
    { label: "Estimated depth", value: `${formatInches(row.inches)} in` },
  ]);
}

function rowNodes(
  row: PastRow,
  index: number,
  xOf: (inches: number) => number,
  width: number,
): SvgNode[] {
  const top = MARGIN.top + index * ROW_HEIGHT;
  const color = row.isNow ? CHART_COLOR.NOW_BAR : CHART_COLOR.PAST_BAR;
  const textColor = row.isNow ? CHART_COLOR.NOW_BAR : CHART_COLOR.MUTE;
  const weight = row.isNow ? 700 : 400;
  const barWidth = Math.max(2, xOf(row.inches) - xOf(0));
  const value = `${formatInches(row.inches)} in`;
  const bar = svg("rect", {
    x: xOf(0),
    y: top + 4,
    width: barWidth,
    height: ROW_HEIGHT - 8,
    rx: 3,
    fill: color,
  });
  return [
    svgText(
      {
        x: MARGIN.left - 8,
        y: top + ROW_HEIGHT / 2 + 4,
        "text-anchor": "end",
        "font-size": 11.5,
        fill: textColor,
        "font-weight": weight,
      },
      row.label,
    ),
    bar,
    svgText(
      {
        x: xOf(0) + barWidth + 5,
        y: top + ROW_HEIGHT / 2 + 4,
        "font-size": 11,
        fill: row.isNow ? color : CHART_COLOR.INK,
        "font-weight": weight,
      },
      value,
    ),
    svg("rect", {
      x: 0,
      y: top,
      width,
      height: ROW_HEIGHT,
      fill: "transparent",
      [DATA_ROLE]: READOUT_ROLE.HIT,
      [HIT_INDEX]: index,
    }),
  ];
}

export function pastChart(rows: readonly PastRow[], width: number, dateText: string): SvgNode {
  const height = MARGIN.top + MARGIN.bottom + rows.length * ROW_HEIGHT;
  const { top, step } = axisMax(rows);
  const xOf = (inches: number): number =>
    MARGIN.left + (inches / top) * (width - MARGIN.left - MARGIN.right);
  const grid: SvgNode[] = [];
  for (let value = 0; value <= top; value += step) {
    grid.push(
      svg("line", {
        x1: xOf(value),
        x2: xOf(value),
        y1: MARGIN.top,
        y2: height - MARGIN.bottom,
        stroke: CHART_COLOR.GRID,
      }),
    );
    grid.push(
      svgText(
        {
          x: xOf(value),
          y: height - 6,
          "text-anchor": "middle",
          "font-size": 11,
          fill: CHART_COLOR.MUTE,
        },
        `${String(value)} in`,
      ),
    );
  }
  const skiable = xOf(SKIABLE_DEPTH_IN);
  grid.push(
    svg("line", {
      x1: skiable,
      x2: skiable,
      y1: MARGIN.top,
      y2: height - MARGIN.bottom,
      stroke: CHART_COLOR.MEDIAN,
      "stroke-dasharray": "3 3",
    }),
  );
  return svg(
    "svg",
    {
      viewBox: `0 0 ${String(width)} ${String(height)}`,
      width,
      height,
      role: "img",
      "aria-label": `Estimated depth around ${dateText} in each past season, and now`,
      class: "block h-auto max-w-full overflow-visible",
    },
    [...grid, ...rows.flatMap((row, index) => rowNodes(row, index, xOf, width))],
  );
}
