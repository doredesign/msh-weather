// What the stations map and profile draw (plan 14): one mark per SNOTEL
// station and one per sno-park, on the frame they share, and the pieces both
// drawings use.

import { CHART_COLOR } from "./chartColors";
import type { GroundPlace } from "./stationsGround";
import type { SvgAttributes, SvgNode } from "./svgNode";
import { svg } from "./svgNode";

export interface StationMark {
  key: string;
  place: GroundPlace;
  elevFt: number;
  // Null when the station has sent no depth this season.
  depth: number | null;
  isDepthOld: boolean;
  // What the mark says to a screen reader.
  label: string;
}

export interface ParkMark {
  key: string;
  place: GroundPlace;
  elevFt: number;
  estimate: number;
}

export interface MarksInput {
  width: number;
  stations: readonly StationMark[];
  parks: readonly ParkMark[];
  selected: string;
}

// The attribute naming the station a mark, row or button stands for.
export const STATION_KEY_ATTRIBUTE = "data-station";
export const SELECTED_COLOR = CHART_COLOR.SERIES;
export const FONT = 12;
export const SMALL_FONT = 10.5;

// White behind a number, so it reads over the relief and the skyline.
export const HALO: SvgAttributes = {
  stroke: CHART_COLOR.SHEET,
  "stroke-width": 3,
  "paint-order": "stroke",
  "stroke-linejoin": "round",
};

// The selected mark is drawn last, so it sits on top of its neighbors.
export function selectedLast<T extends { key: string }>(
  marks: readonly T[],
  selected: string,
): T[] {
  return [...marks].sort(
    (first, second) => Number(first.key === selected) - Number(second.key === selected),
  );
}

// A mark the reader can pick: a button in the drawing.
export function pickable(mark: StationMark, isSelected: boolean, children: SvgNode[]): SvgNode {
  return svg(
    "g",
    {
      [STATION_KEY_ATTRIBUTE]: mark.key,
      role: "button",
      tabindex: 0,
      "aria-label": mark.label,
      "aria-pressed": String(isSelected),
      class: "cursor-pointer",
    },
    children,
  );
}

// A sno-park's hollow diamond, centered on a point.
export function diamond(x: number, y: number, side: number): SvgNode {
  return svg("rect", {
    x: x - side / 2,
    y: y - side / 2,
    width: side,
    height: side,
    rx: side > 10 ? 3 : 1.5,
    fill: CHART_COLOR.SHEET,
    stroke: CHART_COLOR.INK,
    "stroke-width": 1.75,
    transform: `rotate(45 ${String(x)} ${String(y)})`,
  });
}

export const wholeInches = (value: number): string => String(Math.round(value));
