// "Snow at the stations", from above (plan 14): the marks drawn over the
// relief map, north up. On a wide map each station is a pin with its depth
// inside; on a narrow one the stations crowd, so each is a dot with its depth
// beside it. A sno-park is a hollow diamond with its estimate in italics.

import { CHART_COLOR } from "./chartColors";
import type { MarksInput, ParkMark, StationMark } from "./stationMarks";
import {
  diamond,
  FONT,
  HALO,
  pickable,
  SELECTED_COLOR,
  selectedLast,
  SMALL_FONT,
  wholeInches,
} from "./stationMarks";
import { DOT_NUMBER_SIDE, LABEL_SIDE, MAP_PINS_FROM_PX } from "./stationSettings";
import { GROUND, KM_PER_MILE } from "./stationsGround";
import type { SvgAttributes, SvgNode } from "./svgNode";
import { svg, svgText } from "./svgNode";

const SCALE_BAR_MILES = 5;
const DOT_RADIUS = 5;
const PIN_RADIUS = 11.5;

interface MapFrame {
  width: number;
  height: number;
  hasPins: boolean;
}

export const mapHeight = (width: number): number => (width * GROUND.heightKm) / GROUND.widthKm;

// Beside a dot: left or right of it, by the station's setting.
function beside(key: string, x: number, y: number, reach: number): SvgAttributes {
  return DOT_NUMBER_SIDE[key] === LABEL_SIDE.LEFT
    ? { x: x - reach, y: y + 4, "text-anchor": "end" }
    : { x: x + reach, y: y + 4, "text-anchor": "start" };
}

function summit(frame: MapFrame): SvgNode[] {
  const x = GROUND.summit.fx * frame.width;
  const y = GROUND.summit.fy * frame.height;
  const peak = svg("path", {
    d: `M${String(x)},${String(y - 7)}l7,12h-14z`,
    fill: CHART_COLOR.INK,
    stroke: CHART_COLOR.SHEET,
    "stroke-width": 1.5,
  });
  if (!frame.hasPins) return [peak];
  return [
    peak,
    svgText(
      {
        x,
        y: y - 12,
        "text-anchor": "middle",
        "font-size": SMALL_FONT,
        "font-weight": 600,
        fill: CHART_COLOR.INK,
        ...HALO,
      },
      "Summit",
    ),
  ];
}

function parkMark(frame: MapFrame, park: ParkMark): SvgNode[] {
  const x = park.place.fx * frame.width;
  const y = park.place.fy * frame.height;
  const words = { "font-weight": 500, "font-style": "italic", fill: CHART_COLOR.INK };
  if (!frame.hasPins) {
    return [
      diamond(x, y, 8),
      svgText(
        { ...beside(park.key, x, y, 10), "font-size": FONT, ...words, ...HALO },
        wholeInches(park.estimate),
      ),
    ];
  }
  return [
    diamond(x, y, 19),
    svgText(
      { x, y: y + 4, "text-anchor": "middle", "font-size": FONT - 0.5, ...words },
      wholeInches(park.estimate),
    ),
  ];
}

function stationMark(frame: MapFrame, mark: StationMark, isSelected: boolean): SvgNode {
  const x = mark.place.fx * frame.width;
  const y = mark.place.fy * frame.height;
  const radius = (frame.hasPins ? PIN_RADIUS : DOT_RADIUS) + (isSelected ? 2 : 0);
  const disc: SvgAttributes = {
    cx: x,
    cy: y,
    r: radius,
    fill: isSelected ? SELECTED_COLOR : CHART_COLOR.SHEET,
    stroke: isSelected ? CHART_COLOR.SHEET : SELECTED_COLOR,
    "stroke-width": 2,
  };
  // An old depth is drawn with a dotted ring: it is not the depth now.
  if (mark.isDepthOld) disc["stroke-dasharray"] = "3 3";
  const children = [
    svg("circle", { cx: x, cy: y, r: frame.hasPins ? 22 : 14, fill: "transparent" }),
    svg("circle", disc),
  ];
  if (isSelected) {
    // The dotted line down to the station's stake in the profile below.
    children.unshift(
      svg("line", {
        x1: x,
        x2: x,
        y1: y + radius + 2,
        y2: frame.height,
        stroke: SELECTED_COLOR,
        "stroke-dasharray": "2 4",
        opacity: 0.85,
      }),
    );
  }
  if (mark.depth !== null) children.push(depthNumber(frame, mark, { x, y, radius, isSelected }));
  return pickable(mark, isSelected, children);
}

interface Spot {
  x: number;
  y: number;
  radius: number;
  isSelected: boolean;
}

function depthNumber(frame: MapFrame, mark: StationMark, spot: Spot): SvgNode {
  const size = spot.isSelected ? FONT + 1.5 : FONT;
  const text = wholeInches(mark.depth ?? 0);
  if (frame.hasPins) {
    const fill = spot.isSelected ? CHART_COLOR.SHEET : CHART_COLOR.INK;
    return svgText(
      {
        x: spot.x,
        y: spot.y + 4.5,
        "text-anchor": "middle",
        "font-size": size,
        "font-weight": 700,
        fill,
      },
      text,
    );
  }
  const quiet = mark.isDepthOld ? CHART_COLOR.MUTE : CHART_COLOR.INK;
  return svgText(
    {
      ...beside(mark.key, spot.x, spot.y, spot.radius + 4),
      "font-size": size,
      "font-weight": 700,
      fill: spot.isSelected ? SELECTED_COLOR : quiet,
      ...HALO,
    },
    text,
  );
}

function legend(frame: MapFrame): SvgNode[] {
  const bar = (SCALE_BAR_MILES * KM_PER_MILE * frame.width) / GROUND.widthKm;
  const y = frame.height - 14;
  const words = { "font-size": SMALL_FONT, fill: CHART_COLOR.INK, ...HALO };
  return [
    svg("path", {
      d: `M12,${String(y)}v4h${String(bar)}v-4`,
      fill: "none",
      stroke: CHART_COLOR.INK,
      "stroke-width": 1.5,
    }),
    svgText({ ...words, x: 12 + bar + 6, y: y + 5 }, `${String(SCALE_BAR_MILES)} mi`),
    svgText({ ...words, x: frame.width - 10, y: 16, "text-anchor": "end" }, "North is up"),
  ];
}

// The marks over the relief map: an SVG the size of the map, nothing behind it.
export function stationMap(input: MarksInput): SvgNode {
  const frame: MapFrame = {
    width: input.width,
    height: mapHeight(input.width),
    hasPins: input.width >= MAP_PINS_FROM_PX,
  };
  return svg(
    "svg",
    {
      width: frame.width,
      height: frame.height,
      viewBox: `0 0 ${String(frame.width)} ${String(frame.height)}`,
      class: "absolute inset-0 block",
    },
    [
      ...summit(frame),
      ...input.parks.flatMap((park) => parkMark(frame, park)),
      ...selectedLast(input.stations, input.selected).map((mark) =>
        stationMark(frame, mark, mark.key === input.selected),
      ),
      ...legend(frame),
    ],
  );
}
