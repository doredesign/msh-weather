// The page's small drawings as data: the trail-map weather icons beside what
// falls on each 7-day card, and the bottom tab bar's section icons.

import { CHART_COLOR } from "./chartColors";
import type { Section } from "./seasonView";
import { SECTION } from "./seasonView";
import type { FallsAs } from "./sevenDay";
import { FALLS_AS } from "./sevenDay";
import type { SvgNode } from "./svgNode";
import { svg } from "./svgNode";

const ROUND = { "stroke-linecap": "round" } as const;

const fallsIcon = (children: SvgNode[]): SvgNode =>
  svg(
    "svg",
    { class: "shrink-0", width: 16, height: 16, viewBox: "0 0 18 18", "aria-hidden": "true" },
    children,
  );

const RAIN_DROP = "M9 2c3 4.2 4.5 6.6 4.5 8.6a4.5 4.5 0 0 1-9 0C4.5 8.6 6 6.2 9 2Z";

export const FALLS_ICON: Record<FallsAs, SvgNode> = {
  [FALLS_AS.DRY]: fallsIcon([
    svg("circle", { cx: 9, cy: 9, r: 4, fill: CHART_COLOR.SUN }),
    svg("g", { stroke: CHART_COLOR.SUN_RAY, "stroke-width": 1.6, ...ROUND }, [
      svg("path", {
        d: "M9 1.5v2M9 14.5v2M1.5 9h2M14.5 9h2M3.7 3.7l1.4 1.4M12.9 12.9l1.4 1.4M3.7 14.3l1.4-1.4M12.9 5.1l1.4-1.4",
      }),
    ]),
  ]),
  [FALLS_AS.SNOW]: fallsIcon([
    svg("g", { stroke: CHART_COLOR.SERIES, "stroke-width": 1.8, ...ROUND }, [
      svg("path", { d: "M9 2v14M2.9 5.5l12.2 7M2.9 12.5l12.2-7" }),
    ]),
  ]),
  [FALLS_AS.MIX]: fallsIcon([
    svg("g", { stroke: CHART_COLOR.SERIES, "stroke-width": 1.6, ...ROUND }, [
      svg("path", { d: "M5 2v7M2 3.8l6 3.4M2 7.2l6-3.4" }),
    ]),
    svg("path", {
      d: "M13 9c1.6 2.3 2.4 3.6 2.4 4.7a2.4 2.4 0 0 1-4.8 0c0-1.1.8-2.4 2.4-4.7Z",
      fill: CHART_COLOR.RAIN,
    }),
  ]),
  [FALLS_AS.RAIN]: fallsIcon([svg("path", { d: RAIN_DROP, fill: CHART_COLOR.RAIN })]),
};

// The chip each kind of weather sits in on a day card.
export const FALLS_CHIP: Record<FallsAs, string> = {
  [FALLS_AS.SNOW]: "bg-ice text-cyan-dim",
  [FALLS_AS.MIX]: "bg-mix-wash text-mix-ink",
  [FALLS_AS.RAIN]: "bg-rain-wash text-rain-ink",
  [FALLS_AS.DRY]: "text-mute pl-0",
};

export const MORE_ICON = "more-sections";
// Two peaks and a turn arrow: the bottom tab that switches mountain (ADR-0020).
export const SWITCH_MOUNTAIN_ICON = "switch-mountain";
type TabIconKey = Section | typeof MORE_ICON | typeof SWITCH_MOUNTAIN_ICON;

const TAB_ICON_PATHS: Record<TabIconKey, SvgNode[]> = {
  [SECTION.MOUNTAIN]: [
    svg("path", { d: "M2.5 19.5 9 8l3.2 5.2L14.5 10l7 9.5Z" }),
    svg("path", { d: "m7 11.6 2 1.4 1.6-1.6" }),
  ],
  [SECTION.SEVEN_DAY]: [
    svg("rect", { x: 3.5, y: 5, width: 17, height: 15, rx: 2 }),
    svg("path", { d: "M3.5 9.5h17M8 3v4M16 3v4M7.5 13h2M11 13h2M14.5 13h2M7.5 16.5h2M11 16.5h2" }),
  ],
  [SECTION.FORECASTERS]: [
    svg("path", { d: "M4 5.5h16v10H10l-4.5 3.5v-3.5H4Z" }),
    svg("path", { d: "M8 9.5h8M8 12.5h5" }),
  ],
  [SECTION.SNOW_DEPTH]: [
    svg("path", { d: "M9 3.5h6v17H9Z" }),
    svg("path", { d: "M9 7.5h3M9 11.5h3M9 15.5h3" }),
  ],
  [SECTION.REPORTS]: [
    svg("rect", { x: 5, y: 4.5, width: 14, height: 16, rx: 2 }),
    svg("path", { d: "M9 3.5h6v3H9ZM8.5 11h7M8.5 14.5h7M8.5 18h4" }),
  ],
  [SECTION.PARKS]: [
    svg("rect", { x: 4, y: 4, width: 16, height: 16, rx: 3 }),
    svg("path", { d: "M10 16.5v-9h3a2.6 2.6 0 0 1 0 5.2h-3" }),
  ],
  [SECTION.MORE]: [
    svg("circle", { cx: 12, cy: 12, r: 8.5 }),
    svg("path", { d: "M12 11v5.5" }),
    svg("circle", { cx: 12, cy: 7.8, r: 0.4 }),
  ],
  [SWITCH_MOUNTAIN_ICON]: [
    svg("path", { d: "M2.5 19.5 8 10l3 5" }),
    svg("path", { d: "M8.5 19.5 14.5 8.5l7 11Z" }),
    svg("path", { d: "M3.5 6.5a5 5 0 0 1 8-1.5M11.5 2.8V5h-2.3" }),
  ],
  [MORE_ICON]: [
    svg("circle", { cx: 6, cy: 12, r: 1.3 }),
    svg("circle", { cx: 12, cy: 12, r: 1.3 }),
    svg("circle", { cx: 18, cy: 12, r: 1.3 }),
  ],
};

export function tabIcon(key: TabIconKey): SvgNode {
  return svg(
    "svg",
    {
      width: 24,
      height: 24,
      viewBox: "0 0 24 24",
      fill: "none",
      stroke: "currentColor",
      "stroke-width": 1.7,
      "stroke-linecap": "round",
      "stroke-linejoin": "round",
      "aria-hidden": "true",
    },
    TAB_ICON_PATHS[key],
  );
}
