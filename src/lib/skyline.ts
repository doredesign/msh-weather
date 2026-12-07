// The mountain from USGS 3DEP elevation data (mountains/<id>/skyline.json,
// made by scripts/mountain-setup.py, carried in pageMountain.ts): the skyline
// a camera sees from the config's viewpoint, and where the forecast levels sit
// on it. The header draws the skyline as it is; the elevation picker crops it
// around the summit at one scale on both axes.

import { CHART_COLOR } from "./chartColors";
import { formatNumber } from "./format";
import { profileLabel } from "./mountainWords";
import type { Landmark, PageMountain, SkylineDrawing } from "./pageMountain";
import { levelOf } from "./pageMountain";
import type { Pick } from "./settings";
import { PICK } from "./settings";
import type { SvgNode } from "./svgNode";
import { DATA_ROLE, round, svg, svgText } from "./svgNode";

// How much of the skyline the picker shows across, and the sky above it. The
// crop centers on the summit to the nearest CROP_STEP units of the drawing, so
// a skyline drawn again a little differently keeps its crop.
const NARROW_BELOW = 520;
const CROP_STEP = 10;
const PAD_TOP = 18;

function viewSize(skyline: SkylineDrawing): { width: number; height: number } {
  const [, , width = 1000, height = 156] = skyline.viewBox.split(" ").map(Number);
  return { width, height };
}

function landmarkOf(mountain: PageMountain, levelId: string): Landmark {
  const landmark = mountain.skyline.landmarks[levelId];
  if (landmark === undefined) throw new Error(`${mountain.id}'s skyline has no ${levelId} mark`);
  return landmark;
}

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

export function profileMarks(
  mountain: PageMountain,
  base: string,
  baseName: string,
): ProfileMark[] {
  const mark = (pick: Pick, name: string, levelId: string): ProfileMark => ({
    pick,
    name,
    feet: levelOf(mountain, levelId).elevFt,
    landmark: landmarkOf(mountain, levelId),
  });
  return [
    mark(PICK.SUMMIT, "Summit", mountain.summitLevel),
    mark(PICK.MID, "Mid-mountain", mountain.midLevel),
    mark(PICK.BASE, baseName, base),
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
  mountain: PageMountain,
): SvgNode {
  const boxWidth = Math.max(260, width);
  const span = boxWidth < NARROW_BELOW ? 420 : 600;
  const center = Math.round(landmarkOf(mountain, mountain.summitLevel).x / CROP_STEP) * CROP_STEP;
  const left = center - span / 2;
  const scale = boxWidth / span;
  const height = Math.ceil(PAD_TOP + viewSize(mountain.skyline).height * scale);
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
      "aria-label": profileLabel(mountain),
    },
    [
      ...mountainShape(mountain.skyline.path, { width: boxWidth, height }, left, scale),
      ...labels.map((pair) => pair.label),
      ...labels.map((pair) => pair.button),
    ],
  );
}

// The skyline filled and outlined, moved and scaled so the cone fills the box.
function mountainShape(
  path: string,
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
        svg("path", { d: path, fill: "url(#peak-fill)" }),
        svg("path", {
          d: ridgeLine(path),
          fill: "none",
          stroke: CHART_COLOR.MUTE,
          "stroke-width": round(1.25 / scale),
          "stroke-linejoin": "round",
        }),
      ]),
    ]),
  ];
}
