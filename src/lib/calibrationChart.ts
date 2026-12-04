// How the estimate works: each Forest Service report at a sno-park against the
// estimate for the same day, as the old page drew it. A dot on the dashed
// diagonal is a day the estimate matched the report.

import { CHART_COLOR } from "./chartColors";
import type { Tip } from "./chartTip";
import { HIT_INDEX, READOUT_ROLE, rowsTip } from "./chartTip";
import type { CalibrationPoint } from "./dataShapes";
import { DATE_STYLE, formatDate, formatInches } from "./format";
import type { SvgNode } from "./svgNode";
import { DATA_ROLE, svg, svgText } from "./svgNode";

const MARGIN = { left: 40, right: 12, top: 10, bottom: 36 } as const;
const STEP_IN = 24;
const HEIGHT_SHARE = 0.8;
const FONT = 11;

export function calibrationTop(points: readonly CalibrationPoint[]): number {
  const highest = Math.max(1, ...points.map((point) => Math.max(point.reported, point.est)));
  return Math.ceil(highest / STEP_IN) * STEP_IN;
}

export function calibrationTip(point: CalibrationPoint): Tip {
  return rowsTip(formatDate(point.date, DATE_STYLE.FULL), [
    { label: "Reported", value: `${String(point.reported)} in` },
    { label: "Estimated", value: `${formatInches(point.est)} in` },
  ]);
}

function gridNodes(
  top: number,
  xOf: (inches: number) => number,
  yOf: (inches: number) => number,
): SvgNode[] {
  const nodes: SvgNode[] = [];
  const label = { "font-size": FONT, fill: CHART_COLOR.MUTE };
  for (let value = 0; value <= top; value += STEP_IN) {
    const [x, y] = [xOf(value), yOf(value)];
    nodes.push(
      svg("line", { x1: xOf(0), x2: xOf(top), y1: y, y2: y, stroke: CHART_COLOR.GRID }),
      svg("line", { x1: x, x2: x, y1: yOf(top), y2: yOf(0), stroke: CHART_COLOR.GRID }),
      svgText({ ...label, x: xOf(0) - 6, y: y + 4, "text-anchor": "end" }, String(value)),
      svgText({ ...label, x, y: yOf(0) + 15, "text-anchor": "middle" }, String(value)),
    );
  }
  return nodes;
}

function pointNodes(
  points: readonly CalibrationPoint[],
  xOf: (inches: number) => number,
  yOf: (inches: number) => number,
): SvgNode[] {
  const dots = points.map((point) =>
    svg("circle", {
      cx: xOf(point.reported),
      cy: yOf(point.est),
      r: 5,
      fill: CHART_COLOR.SERIES,
      stroke: CHART_COLOR.SHEET,
      "stroke-width": 2,
    }),
  );
  // Wider than the dots, so a finger can find one; drawn last, so they are on top.
  const hits = points.map((point, index) =>
    svg("circle", {
      cx: xOf(point.reported),
      cy: yOf(point.est),
      r: 11,
      fill: "transparent",
      [DATA_ROLE]: READOUT_ROLE.HIT,
      [HIT_INDEX]: index,
    }),
  );
  return [...dots, ...hits];
}

export function calibrationChart(
  points: readonly CalibrationPoint[],
  width: number,
  parkName: string,
): SvgNode {
  const height = Math.round(width * HEIGHT_SHARE);
  const top = calibrationTop(points);
  const xOf = (inches: number): number =>
    MARGIN.left + (inches / top) * (width - MARGIN.left - MARGIN.right);
  const yOf = (inches: number): number =>
    height - MARGIN.bottom - (inches / top) * (height - MARGIN.top - MARGIN.bottom);
  const middle = (MARGIN.top + height - MARGIN.bottom) / 2;
  const title = { "font-size": FONT, fill: CHART_COLOR.INK_SOFT, "text-anchor": "middle" };
  return svg(
    "svg",
    {
      viewBox: `0 0 ${String(width)} ${String(height)}`,
      width,
      height,
      role: "img",
      "aria-label": `Depth reported at ${parkName} against the estimate for the same day, ${String(points.length)} reports`,
      class: "block h-auto max-w-full overflow-visible",
    },
    [
      ...gridNodes(top, xOf, yOf),
      svg("line", {
        x1: xOf(0),
        y1: yOf(0),
        x2: xOf(top),
        y2: yOf(top),
        stroke: CHART_COLOR.MEDIAN,
        "stroke-dasharray": "4 4",
      }),
      svgText(
        { ...title, x: (MARGIN.left + width - MARGIN.right) / 2, y: height - 4 },
        "Reported at the sno-park, in",
      ),
      svgText(
        { ...title, x: 12, y: middle, transform: `rotate(-90 12 ${String(middle)})` },
        "Estimated, in",
      ),
      ...pointNodes(points, xOf, yOf),
    ],
  );
}
