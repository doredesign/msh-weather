// The mountain chart's frame: its size at a given width, the time axis, and the
// nights and day labels behind all three panels. Ported from the old page's
// drawMeteogram with the same measurements; only its colors changed (ADR-0003).

import { CHART_COLOR } from "./chartColors";
import type { LevelSeries } from "./dataShapes";
import { firstOf, lastOf } from "./dataShapes";
import { addDays, DATE_STYLE, formatDate } from "./format";
import { pacificDate, pacificMoment, sunTimes } from "./sunAndClock";
import type { SvgNode } from "./svgNode";
import { svg, svgText } from "./svgNode";

const NARROW_BELOW = 520;
const MIN_WIDTH = 320;
const MS_PER_HOUR = 3_600_000;
const MS_PER_DAY = 86_400_000;

export interface MeteogramLayout {
  // Where sunrise and sunset are worked out for the nights: the summit.
  sun: { lat: number; lon: number };
  width: number;
  height: number;
  isNarrow: boolean;
  left: number;
  right: number;
  times: number[];
  start: number;
  end: number;
  tempTop: number;
  tempHeight: number;
  windTop: number;
  windHeight: number;
  arrowY: number;
  snowTop: number;
  snowHeight: number;
}

export function meteogramLayout(
  series: LevelSeries,
  boxWidth: number,
  sun: MeteogramLayout["sun"],
): MeteogramLayout {
  const width = Math.max(MIN_WIDTH, boxWidth);
  const isNarrow = width < NARROW_BELOW;
  const times = series.times.map((time) => Date.parse(time));
  const tempHeight = isNarrow ? 118 : 150;
  const windHeight = isNarrow ? 64 : 84;
  const snowHeight = isNarrow ? 78 : 96;
  const gap = isNarrow ? 30 : 34;
  const tempTop = 48;
  const windTop = tempTop + tempHeight + gap + 34;
  const snowTop = windTop + windHeight + gap + 4;
  return {
    sun,
    width,
    height: snowTop + snowHeight + 8,
    isNarrow,
    left: isNarrow ? 30 : 38,
    right: isNarrow ? 30 : 40,
    times,
    start: firstOf(times, "forecast time"),
    end: lastOf(times, "forecast time"),
    tempTop,
    tempHeight,
    windTop,
    windHeight,
    arrowY: windTop - 14,
    snowTop,
    snowHeight,
  };
}

export function xAt(layout: MeteogramLayout, moment: number): number {
  return (
    layout.left +
    ((moment - layout.start) / (layout.end - layout.start)) *
      (layout.width - layout.left - layout.right)
  );
}

export function plotRight(layout: MeteogramLayout): number {
  return layout.width - layout.right;
}

export function forecastDays(layout: MeteogramLayout): number {
  return Math.round((layout.end - layout.start) / MS_PER_DAY);
}

// Pacific calendar days the chart covers, and the day after, for its last night.
function chartDates(layout: MeteogramLayout): string[] {
  const dates = [...new Set(layout.times.map(pacificDate))];
  return [...dates, addDays(lastOf(dates, "forecast day"), 1)];
}

export type Span = [number, number];

// Night runs from the previous day's sunset to this day's sunrise, then from this day's sunset on.
function nightsOf(layout: MeteogramLayout, date: string): Span[] {
  const noon = pacificMoment(date, 12);
  const { lat, lon } = layout.sun;
  const [rise, set] = sunTimes(noon, lat, lon);
  const previousSet = sunTimes(noon - MS_PER_DAY, lat, lon)[1];
  const candidates: Span[] = [
    [previousSet, rise],
    [set, pacificMoment(date, 24)],
  ];
  return candidates
    .map(([from, to]): Span => [Math.max(from, layout.start), Math.min(to, layout.end)])
    .filter(([from, to]) => to > from);
}

export interface Backdrop {
  nodes: SvgNode[];
  nights: Span[];
}

function dayMarks(layout: MeteogramLayout, date: string, top: number, bottom: number): SvgNode[] {
  const nodes: SvgNode[] = [];
  const midnight = pacificMoment(date, 0);
  if (midnight > layout.start && midnight < layout.end) {
    const x = xAt(layout, midnight);
    nodes.push(
      svg("line", {
        x1: x,
        x2: x,
        y1: top - 20,
        y2: bottom,
        stroke: CHART_COLOR.LINE,
        "stroke-width": 1,
      }),
    );
  }
  const noon = pacificMoment(date, 12);
  if (noon > layout.start + 3 * MS_PER_HOUR && noon < layout.end - 3 * MS_PER_HOUR) {
    const label = formatDate(date, DATE_STYLE.WEEKDAY_DATE).replace(/,/g, "");
    const attrs = {
      x: xAt(layout, noon),
      y: layout.tempTop - 11,
      "text-anchor": "middle",
      "font-size": layout.isNarrow ? 11 : 12,
      fill: CHART_COLOR.INK_SOFT,
      "font-weight": 600,
    };
    nodes.push(svgText(attrs, label));
  }
  return nodes;
}

export function backdrop(layout: MeteogramLayout): Backdrop {
  const top = layout.tempTop - 4;
  const bottom = layout.snowTop + layout.snowHeight;
  const nights: Span[] = [];
  const nodes: SvgNode[] = [];
  for (const date of chartDates(layout)) {
    for (const [from, to] of nightsOf(layout, date)) {
      nights.push([from, to]);
      const x = xAt(layout, from);
      nodes.push(
        svg("rect", {
          x,
          y: top,
          width: xAt(layout, to) - x,
          height: bottom - top,
          fill: CHART_COLOR.NIGHT_SHADE,
        }),
      );
    }
    nodes.push(...dayMarks(layout, date, top, bottom));
  }
  return { nodes, nights };
}

export function panelTitles(layout: MeteogramLayout): SvgNode[] {
  const titles: [string, number][] = [
    ["Temperature, °F", 12],
    [
      layout.isNarrow
        ? "Wind, mph; arrows show where it blows"
        : "Wind, mph; arrows point the way the wind is blowing",
      layout.windTop - 34,
    ],
    [
      layout.isNarrow
        ? "New snow by day and night, in; blue = rain"
        : "New snow by day (sunrise to sunset) and night, inches; blue numbers are inches of rain",
      layout.snowTop - 12,
    ],
  ];
  return titles.map(([text, y]) =>
    svgText({ x: 0, y, "font-size": 11.5, fill: CHART_COLOR.INK, "font-weight": 600 }, text),
  );
}

// The step nearest a point on the chart, for the hover readout.
export function nearestStep(layout: MeteogramLayout, x: number): number {
  let best = 0;
  let bestDistance = Number.POSITIVE_INFINITY;
  layout.times.forEach((moment, index) => {
    const distance = Math.abs(xAt(layout, moment) - x);
    if (distance < bestDistance) {
      bestDistance = distance;
      best = index;
    }
  });
  return best;
}
