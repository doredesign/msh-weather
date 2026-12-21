// "Snow at the stations", from the south (plan 14): the skyline west to east
// with no perspective, and each station a stake planted at its own elevation,
// as tall as its snow is deep. A sno-park's stake is hollow, since its depth
// is an estimate. Drawn to the map's width, so a stake sits straight under its
// dot. Heights are stretched, and `stretch` says by how much.

import { CHART_COLOR } from "./chartColors";
import { formatNumber } from "./format";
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
import { LABEL_SIDE, STAKE_NUMBER_SIDE } from "./stationSettings";
import { GROUND, KM_PER_FOOT, KM_PER_MILE } from "./stationsGround";
import { lookingNorth } from "./stationText";
import type { SvgAttributes, SvgNode } from "./svgNode";
import { linePath, svg, svgText } from "./svgNode";

export const PROFILE_HEIGHT = 210;
const PAD = { top: 30, bottom: 22 };
// The tallest stake, for the deepest snow drawn.
const TALLEST_STAKE_PX = 56;
const SHORTEST_STAKE_PX = 3;
const DEPTH_STEP_IN = 12;
const GRID_STEP_FT = 2000;
const FLOOR_STEP_FT = 500;
// Ground kept in view under the lowest station, and sky over the summit.
const ROOM_BELOW_FT = 1100;
const SKY_SHARE = 1.03;
const FILL_ID = "stations-skyline-fill";

export interface ProfileFrame {
  width: number;
  lowFt: number;
  highFt: number;
  perInch: number;
}

export interface Profile {
  node: SvgNode;
  // How many times taller a height is drawn than a distance of the same length.
  stretch: number;
}

const xOf = (frame: ProfileFrame, share: number): number => share * frame.width;
const yOf = (frame: ProfileFrame, ft: number): number =>
  PAD.top +
  (1 - (ft - frame.lowFt) / (frame.highFt - frame.lowFt)) * (PROFILE_HEIGHT - PAD.top - PAD.bottom);

export function profileFrame(input: MarksInput): ProfileFrame {
  const heights = [...input.stations, ...input.parks].map((mark) => mark.elevFt);
  const lowest = Math.min(GROUND.summit.elev_ft, ...heights);
  const depths = [
    ...input.stations.map((mark) => mark.depth ?? 0),
    ...input.parks.map((mark) => mark.estimate),
  ];
  const top = Math.max(
    DEPTH_STEP_IN,
    Math.ceil(Math.max(0, ...depths) / DEPTH_STEP_IN) * DEPTH_STEP_IN,
  );
  return {
    width: input.width,
    lowFt: Math.floor((lowest - ROOM_BELOW_FT) / FLOOR_STEP_FT) * FLOOR_STEP_FT,
    highFt: GROUND.summit.elev_ft * SKY_SHARE,
    perInch: TALLEST_STAKE_PX / top,
  };
}

function ground(frame: ProfileFrame): SvgNode[] {
  const base = PROFILE_HEIGHT - PAD.bottom;
  const ridge = GROUND.skyline.map(([share, ft]): [number, number] => [
    xOf(frame, share),
    yOf(frame, ft),
  ]);
  const nodes: SvgNode[] = [];
  for (
    let ft = Math.ceil(frame.lowFt / GRID_STEP_FT) * GRID_STEP_FT;
    ft < frame.highFt;
    ft += GRID_STEP_FT
  ) {
    if (ft <= frame.lowFt) continue;
    const y = yOf(frame, ft);
    nodes.push(
      svg("line", { x1: 0, x2: frame.width, y1: y, y2: y, stroke: CHART_COLOR.GRID }),
      svgText(
        {
          x: frame.width - 6,
          y: y - 4,
          "text-anchor": "end",
          "font-size": SMALL_FONT,
          fill: CHART_COLOR.MUTE,
        },
        `${formatNumber(ft)} ft`,
      ),
    );
  }
  nodes.push(
    svg("path", {
      d: `${linePath([[0, base], ...ridge, [frame.width, base]])}Z`,
      fill: `url(#${FILL_ID})`,
      stroke: CHART_COLOR.MEDIAN,
      "stroke-width": 1,
    }),
    svg("line", { x1: 0, x2: frame.width, y1: base, y2: base, stroke: CHART_COLOR.LINE }),
  );
  return nodes;
}

function captions(frame: ProfileFrame): SvgNode[] {
  const y = PROFILE_HEIGHT - 6;
  const quiet = { y, "font-size": SMALL_FONT, fill: CHART_COLOR.MUTE };
  const summitX = xOf(frame, GROUND.summit.fx);
  return [
    svgText({ ...quiet, x: 8 }, "West"),
    svgText({ ...quiet, x: frame.width - 8, "text-anchor": "end" }, "East"),
    svgText(
      { ...quiet, x: frame.width / 2, "text-anchor": "middle" },
      lookingNorth(GROUND.widthKm / KM_PER_MILE),
    ),
    svgText(
      {
        x: summitX + 26,
        y: yOf(frame, GROUND.summit.elev_ft) + 12,
        "font-size": FONT - 0.5,
        "font-weight": 600,
        fill: CHART_COLOR.INK,
      },
      `${formatNumber(GROUND.summit.elev_ft)} ft`,
    ),
  ];
}

// Where a stake's number sits: over the stake, or beside its top when a
// neighbor crowds that spot.
function numberSpot(key: string, x: number, top: number, foot: number): SvgAttributes {
  const side = STAKE_NUMBER_SIDE[key];
  const y = Math.min(top + 9, foot - 2);
  if (side === LABEL_SIDE.RIGHT) return { x: x + 9, y, "text-anchor": "start" };
  if (side === LABEL_SIDE.LEFT) return { x: x - 9, y, "text-anchor": "end" };
  return { x, y: top - 8, "text-anchor": "middle" };
}

function stakeNumber(
  spot: SvgAttributes,
  depth: number,
  fill: string,
  isSelected: boolean,
): SvgNode {
  return svgText(
    { ...spot, "font-size": isSelected ? FONT + 2 : FONT, "font-weight": 700, fill, ...HALO },
    wholeInches(depth),
  );
}

const stakeTop = (frame: ProfileFrame, foot: number, depth: number): number =>
  foot - Math.max(SHORTEST_STAKE_PX, depth * frame.perInch);

function parkStake(frame: ProfileFrame, park: ParkMark): SvgNode[] {
  const x = xOf(frame, park.place.fx);
  const foot = yOf(frame, park.elevFt);
  const top = stakeTop(frame, foot, park.estimate) - 3;
  return [
    svg("rect", {
      x: x - 3,
      y: top,
      width: 6,
      height: foot - top,
      rx: 3,
      fill: CHART_COLOR.SHEET,
      stroke: CHART_COLOR.INK_SOFT,
      "stroke-width": 1.5,
    }),
    diamond(x, foot, 9),
    svgText(
      {
        ...numberSpot(park.key, x, top, foot),
        "font-size": FONT,
        "font-weight": 500,
        "font-style": "italic",
        fill: CHART_COLOR.INK_SOFT,
        ...HALO,
      },
      wholeInches(park.estimate),
    ),
  ];
}

function stationStake(frame: ProfileFrame, mark: StationMark, isSelected: boolean): SvgNode {
  const x = xOf(frame, mark.place.fx);
  const foot = yOf(frame, mark.elevFt);
  const top = stakeTop(frame, foot, mark.depth ?? 0);
  const stroke = isSelected ? SELECTED_COLOR : CHART_COLOR.INK_SOFT;
  const line: SvgAttributes = {
    x1: x,
    x2: x,
    y1: foot,
    y2: top,
    stroke,
    "stroke-width": isSelected ? 6 : 4.5,
    "stroke-linecap": "round",
  };
  // An old depth is drawn dotted: it is not the depth now.
  if (mark.isDepthOld) line["stroke-dasharray"] = "1 8";
  const numberColor = mark.isDepthOld ? CHART_COLOR.MUTE : CHART_COLOR.INK;
  const children = [
    svg("rect", {
      x: x - 22,
      y: top - 22,
      width: 44,
      height: foot - top + 34,
      fill: "transparent",
    }),
    svg("line", line),
    svg("circle", {
      cx: x,
      cy: foot,
      r: isSelected ? 5.5 : 4.5,
      fill: CHART_COLOR.SHEET,
      stroke,
      "stroke-width": 2,
    }),
  ];
  if (isSelected) {
    // The dotted line up to the station's dot on the map above.
    children.unshift(
      svg("line", {
        x1: x,
        x2: x,
        y1: 0,
        y2: Math.max(0, top - 22),
        stroke: SELECTED_COLOR,
        "stroke-dasharray": "2 4",
        opacity: 0.7,
      }),
    );
  }
  if (mark.depth !== null) {
    const spot = numberSpot(mark.key, x, top, foot);
    children.push(
      stakeNumber(spot, mark.depth, isSelected ? SELECTED_COLOR : numberColor, isSelected),
    );
  }
  return pickable(mark, isSelected, children);
}

const fill = (): SvgNode =>
  svg("defs", {}, [
    svg("linearGradient", { id: FILL_ID, x1: 0, y1: 0, x2: 0, y2: 1 }, [
      svg("stop", { offset: 0, "stop-color": CHART_COLOR.PEAK_TOP }),
      svg("stop", { offset: 1, "stop-color": CHART_COLOR.PEAK_FOOT }),
    ]),
  ]);

export function stationProfile(input: MarksInput): Profile {
  const frame = profileFrame(input);
  const acrossPerKm = frame.width / GROUND.widthKm;
  const upPerKm =
    (PROFILE_HEIGHT - PAD.top - PAD.bottom) / ((frame.highFt - frame.lowFt) * KM_PER_FOOT);
  const node = svg(
    "svg",
    {
      width: frame.width,
      height: PROFILE_HEIGHT,
      viewBox: `0 0 ${String(frame.width)} ${String(PROFILE_HEIGHT)}`,
      class: "block",
    },
    [
      fill(),
      ...ground(frame),
      ...captions(frame),
      ...input.parks.flatMap((park) => parkStake(frame, park)),
      ...selectedLast(input.stations, input.selected).map((mark) =>
        stationStake(frame, mark, mark.key === input.selected),
      ),
    ],
  );
  return { node, stretch: upPerKm / acrossPerKm };
}

// For tests: where a station's stake stands.
export const stakeSpot = (frame: ProfileFrame, mark: StationMark): { x: number; foot: number } => ({
  x: xOf(frame, mark.place.fx),
  foot: yOf(frame, mark.elevFt),
});
