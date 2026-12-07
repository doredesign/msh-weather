// The mountain chart, whole: temperature with the freezing level, wind, and
// new snow by day and night for one level, as one SVG tree.

import type { MountainLevel } from "./dataShapes";
import type { MeteogramLayout } from "./meteogramLayout";
import { backdrop, forecastDays, meteogramLayout, panelTitles } from "./meteogramLayout";
import { hoverNodes, temperaturePanel, windPanel } from "./meteogramPanels";
import { snowPanel } from "./meteogramSnow";
import type { SvgNode } from "./svgNode";
import { svg } from "./svgNode";

export interface Meteogram {
  layout: MeteogramLayout;
  tree: SvgNode;
}

// At least two forecast times are needed to draw a line.
export function canDrawMeteogram(level: MountainLevel): boolean {
  return level.series.times.length >= 2;
}

export function meteogram(
  level: MountainLevel,
  boxWidth: number,
  selectedPeriod: number,
  sun: MeteogramLayout["sun"],
): Meteogram {
  const layout = meteogramLayout(level.series, boxWidth, sun);
  const behind = backdrop(layout);
  const snow = snowPanel(layout, level.periods, behind.nights, selectedPeriod);
  const tree = svg(
    "svg",
    {
      viewBox: `0 0 ${String(layout.width)} ${String(layout.height)}`,
      role: "img",
      "aria-label": `${level.name} forecast chart: temperature, wind and snow for the next ${String(forecastDays(layout))} days`,
      class: "block h-auto w-full touch-pan-y overflow-visible",
    },
    [
      svg("g", {}, [
        ...behind.nodes,
        ...temperaturePanel(layout, level),
        ...windPanel(layout, level),
        ...snow.nodes,
        ...panelTitles(layout),
      ]),
      ...snow.hits,
      ...hoverNodes(layout),
    ],
  );
  return { layout, tree };
}
