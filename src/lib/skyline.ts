// Mount St. Helens from USGS 3DEP elevation data (mountains/mt-st-helens/
// skyline.json, made by scripts/mountain-setup.py): the skyline a camera sees from about 22 km south-southeast, and
// where the forecast levels sit on it. The header draws the skyline as it is;
// the elevation picker crops it around the cone at one scale on both axes.

import stHelensSkyline from "../../mountains/mt-st-helens/skyline.json";
import { CHART_COLOR } from "./chartColors";
import { formatNumber } from "./format";
import type { BaseLevelId, Pick } from "./settings";
import { LEVEL_FT, PICK } from "./settings";
import type { SvgNode } from "./svgNode";
import { DATA_ROLE, round, svg, svgText } from "./svgNode";

export interface Landmark {
  x: number;
  y: number;
  ground_ft: number;
}

export const SKYLINE = {
  viewBox: stHelensSkyline.viewBox,
  path: stHelensSkyline.d,
  landmarks: stHelensSkyline.landmarks,
} as const;

const [, , VIEW_WIDTH = 1000, VIEW_HEIGHT = 156] = SKYLINE.viewBox.split(" ").map(Number);
// The cone's center on the drawing, and how much of the skyline the picker shows across.
const CONE_CENTER = 490;
const NARROW_BELOW = 520;
const PAD_TOP = 18;
export const SKYLINE_WIDTH = VIEW_WIDTH;

// The skyline's outline without its closing edges, for the stroke.
export function ridgeLine(path: string): string {
  return path.replace(/^M[\d.]+,[\d.]+ L/, "M").replace(/ L[\d.]+,[\d.]+ Z$/, "");
}

export interface ProfileMark {
  pick: Pick;
  name: string;
  feet: number;
  landmark: Landmark;
}

export function profileMarks(base: BaseLevelId, baseName: string): ProfileMark[] {
  const marks = SKYLINE.landmarks;
  return [
    { pick: PICK.SUMMIT, name: "Summit", feet: LEVEL_FT.summit, landmark: marks.summit },
    { pick: PICK.MID, name: "Mid-mountain", feet: LEVEL_FT.mid, landmark: marks.mid },
    { pick: PICK.BASE, name: baseName, feet: LEVEL_FT[base], landmark: marks[base] },
  ];
}

export const MARK_ROLE = "level-mark";
export const MARK_PICK = "data-level";

function markNodes(
  mark: ProfileMark,
  at: [number, number],
  isSelected: boolean,
  fontSize: number,
): { label: SvgNode; button: SvgNode } {
  const [centerX, centerY] = at;
  // The summit's label sits in the sky to its left; the others on the mountain's face to the right.
  const isLeft = mark.pick === PICK.SUMMIT;
  const label = `${mark.name} ${formatNumber(mark.feet)} ft`;
  const text = svgText(
    {
      x: round(isLeft ? centerX - 13 : centerX + 13),
      y: round(centerY + 4),
      "text-anchor": isLeft ? "end" : "start",
      "font-size": fontSize,
      fill: isSelected ? CHART_COLOR.INK : CHART_COLOR.INK_SOFT,
      "font-weight": isSelected ? 700 : 500,
    },
    label,
  );
  const button = svg(
    "g",
    {
      role: "button",
      tabindex: 0,
      class: "cursor-pointer outline-none [&:focus-visible>.ring]:stroke-cyan-dim",
      "aria-label": `${mark.name}, ${formatNumber(mark.feet)} ft`,
      "aria-pressed": String(isSelected),
      [DATA_ROLE]: MARK_ROLE,
      [MARK_PICK]: mark.pick,
    },
    [
      svg("circle", { cx: round(centerX), cy: round(centerY), r: 15, fill: "transparent" }),
      svg("circle", {
        class: "ring",
        cx: round(centerX),
        cy: round(centerY),
        r: isSelected ? 10.5 : 8.5,
        fill: "none",
        stroke: "transparent",
        "stroke-width": 2,
      }),
      svg("circle", {
        cx: round(centerX),
        cy: round(centerY),
        r: isSelected ? 6.5 : 4.5,
        fill: isSelected ? CHART_COLOR.SERIES : CHART_COLOR.SHEET,
        stroke: isSelected ? CHART_COLOR.SHEET : CHART_COLOR.MUTE,
        "stroke-width": 2,
      }),
    ],
  );
  return { label: text, button };
}

// The picker's drawing at a box width: the cone cropped from the skyline at
// one scale, with each level's marker where it is on the mountain.
export function profileChart(
  width: number,
  marks: readonly ProfileMark[],
  selected: Pick,
): SvgNode {
  const boxWidth = Math.max(260, width);
  const span = boxWidth < NARROW_BELOW ? 420 : 600;
  const left = CONE_CENTER - span / 2;
  const scale = boxWidth / span;
  const height = Math.ceil(PAD_TOP + VIEW_HEIGHT * scale);
  const fontSize = boxWidth < NARROW_BELOW ? 12 : 13;
  const place = (mark: ProfileMark): [number, number] => [
    (mark.landmark.x - left) * scale,
    PAD_TOP + mark.landmark.y * scale,
  ];
  const labels = marks.map((mark) =>
    markNodes(mark, place(mark), mark.pick === selected, fontSize),
  );
  return svg(
    "svg",
    {
      viewBox: `0 0 ${String(boxWidth)} ${String(height)}`,
      width: boxWidth,
      height,
      class: "block h-auto w-full overflow-visible",
      role: "group",
      "aria-label":
        "Mount St. Helens from the south-southeast with the three forecast elevations marked where they are on the mountain",
    },
    [
      ...mountainShape({ width: boxWidth, height }, left, scale),
      ...labels.map((pair) => pair.label),
      ...labels.map((pair) => pair.button),
    ],
  );
}

// The skyline filled and outlined, moved and scaled so the cone fills the box.
function mountainShape(
  box: { width: number; height: number },
  left: number,
  scale: number,
): SvgNode[] {
  const transform = `translate(${String(round(-left * scale))} ${String(PAD_TOP)}) scale(${String(round(scale * 1000) / 1000)})`;
  return [
    svg("defs", {}, [
      svg("linearGradient", { id: "peak-fill", x1: 0, y1: 0, x2: 0, y2: 1 }, [
        svg("stop", { offset: 0, "stop-color": CHART_COLOR.PEAK_TOP }),
        svg("stop", { offset: 1, "stop-color": CHART_COLOR.PEAK_FOOT }),
      ]),
      svg("clipPath", { id: "peak-clip" }, [svg("rect", { x: 0, y: 0, ...box })]),
    ]),
    svg("g", { "clip-path": "url(#peak-clip)" }, [
      svg("g", { transform }, [
        svg("path", { d: SKYLINE.path, fill: "url(#peak-fill)" }),
        svg("path", {
          d: ridgeLine(SKYLINE.path),
          fill: "none",
          stroke: CHART_COLOR.MUTE,
          "stroke-width": round(1.25 / scale),
          "stroke-linejoin": "round",
        }),
      ]),
    ]),
  ];
}
