// The mountain's two drawings: the skyline picker with its level markers, and
// the old page's chart with its hover readout and tappable snow bars, plus the
// table of each forecast for the picked day or night.

import type { MountainLevel } from "../lib/dataShapes";
import { canDrawMeteogram, meteogram } from "../lib/meteogram";
import type { MeteogramLayout } from "../lib/meteogramLayout";
import { nearestStep, xAt } from "../lib/meteogramLayout";
import { HOVER_ROLE, temperatureScale, windScale } from "../lib/meteogramPanels";
import { PERIOD_INDEX, PERIOD_ROLE } from "../lib/meteogramSnow";
import { momentTip, periodTable, periodTip } from "../lib/meteogramTips";
import { levelById, levelTitle } from "../lib/mountain";
import { PICK } from "../lib/settings";
import { MARK_PICK, MARK_ROLE, profileChart, profileMarks } from "../lib/skyline";
import { DATA_ROLE } from "../lib/svgNode";
import { byId, make, renderSvg, replaceChildren } from "./dom";
import { baseLevel, currentLevel } from "./mountainView";
import type { PageActions, PageState } from "./state";
import type { Tooltip } from "./tooltip";
import { isTouch, makeTooltip } from "./tooltip";

const KEY_ENTER = "Enter";
const KEY_SPACE = " ";

export function drawPeak(state: PageState, actions: PageActions, width: number): void {
  const baseId = baseLevel(state);
  const base = levelById(state.page.forecast, baseId);
  const marks = profileMarks(state.mountain, baseId, levelTitle(state.mountain, base));
  const chart = renderSvg(profileChart(width, marks, state.pick, state.mountain));
  replaceChildren(byId("peak"), [chart]);
  for (const mark of chart.querySelectorAll<SVGGElement>(`[${DATA_ROLE}="${MARK_ROLE}"]`)) {
    const pick = Object.values(PICK).find(
      (candidate) => candidate === mark.getAttribute(MARK_PICK),
    );
    if (pick === undefined) throw new Error("A level marker names no level");
    mark.addEventListener("click", () => {
      actions.pickLevel(pick);
    });
    mark.addEventListener("keydown", (event) => {
      if (event.key !== KEY_ENTER && event.key !== KEY_SPACE) return;
      event.preventDefault();
      actions.pickLevel(pick);
      byId("peak").querySelector<SVGGElement>(`[${MARK_PICK}="${pick}"]`)?.focus();
    });
  }
}

function role(chart: SVGElement, name: string): SVGElement {
  const element = chart.querySelector<SVGElement>(`[${DATA_ROLE}="${name}"]`);
  if (element === null) throw new Error(`The mountain chart has no ${name}`);
  return element;
}

function chartPoint(chart: SVGElement, layout: MeteogramLayout, event: PointerEvent): number {
  const box = chart.getBoundingClientRect();
  return ((event.clientX - box.left) / box.width) * layout.width;
}

function placeDot(dot: SVGElement, x: number, y: number | null): void {
  dot.setAttribute("visibility", y === null ? "hidden" : "visible");
  if (y === null) return;
  dot.setAttribute("cx", String(x));
  dot.setAttribute("cy", String(y));
}

function wireHover(
  chart: SVGElement,
  drawn: { level: MountainLevel; layout: MeteogramLayout },
  tip: Tooltip,
  labels: PageState["page"]["forecast"]["labels"],
): void {
  const { level, layout } = drawn;
  const cross = role(chart, HOVER_ROLE.CROSS);
  const tempDot = role(chart, HOVER_ROLE.TEMP_DOT);
  const windDot = role(chart, HOVER_ROLE.WIND_DOT);
  const yTemp = temperatureScale(layout, level.series.t);
  const yWind = windScale(layout, level.series.wind);
  const move = (event: PointerEvent): void => {
    const step = nearestStep(layout, chartPoint(chart, layout, event));
    const x = xAt(layout, layout.times[step] ?? layout.start);
    cross.setAttribute("x1", String(x));
    cross.setAttribute("x2", String(x));
    cross.setAttribute("visibility", "visible");
    const temp = level.series.t.mid[step];
    const wind = level.series.wind.mid[step];
    placeDot(tempDot, x, temp == null ? null : yTemp(temp));
    placeDot(windDot, x, wind == null ? null : yWind(wind));
    tip.show(momentTip(level, step, labels), event);
  };
  const area = role(chart, HOVER_ROLE.AREA);
  area.addEventListener("pointermove", move);
  area.addEventListener("pointerdown", move);
  area.addEventListener("pointerleave", (event) => {
    if (isTouch(event)) return;
    tip.hide();
    for (const mark of [cross, tempDot, windDot]) mark.setAttribute("visibility", "hidden");
  });
}

function wirePeriods(
  chart: SVGElement,
  level: MountainLevel,
  tip: Tooltip,
  actions: PageActions,
): void {
  for (const hit of chart.querySelectorAll<SVGElement>(`[${DATA_ROLE}="${PERIOD_ROLE}"]`)) {
    const index = Number(hit.getAttribute(PERIOD_INDEX));
    const period = level.periods[index];
    if (period === undefined) throw new Error(`The mountain chart has no period ${String(index)}`);
    hit.addEventListener("pointermove", (event) => {
      tip.show(periodTip(period), event);
    });
    hit.addEventListener("pointerleave", (event) => {
      if (!isTouch(event)) tip.hide();
    });
    hit.addEventListener("click", () => {
      actions.pickPeriod(index);
      byId("per-detail").scrollIntoView({ block: "nearest", behavior: "smooth" });
    });
  }
}

export function drawMeteogram(state: PageState, actions: PageActions, width: number): void {
  const host = byId("meteo");
  const level = currentLevel(state);
  if (!canDrawMeteogram(level)) {
    replaceChildren(host, [make("p", "text-sm text-mute", ["Not enough model data."])]);
    return;
  }
  const { layout, tree } = meteogram(level, width, state.period, state.mountain.summit);
  const chart = renderSvg(tree);
  const tip = makeTooltip(host);
  replaceChildren(host, [chart, tip.element]);
  wireHover(chart, { level, layout }, tip, state.page.forecast.labels);
  wirePeriods(chart, level, tip, actions);
}

const CELL = "px-2 py-2 text-right tabular-nums";

export function renderPeriodTable(state: PageState): void {
  const period = currentLevel(state).periods[state.period];
  const host = byId("per-detail");
  if (period === undefined) {
    replaceChildren(host, []);
    return;
  }
  const table = periodTable(period);
  const labels = state.page.forecast.labels;
  const head = make("tr", "border-b border-line text-mute", [
    make("th"),
    ...table.models.map((model) => make("th", "px-2 py-2 text-right font-medium", [labels[model]])),
  ]);
  const rows = table.rows.map((row) =>
    make("tr", "border-b border-line last:border-0", [
      make("td", "py-2 pr-4 text-mute", [row.label]),
      ...row.values.map((value) => make("td", CELL, [value])),
    ]),
  );
  const scroller = make("div", "mt-3 overflow-x-auto", [
    make("table", "w-full min-w-[34rem] text-sm whitespace-nowrap", [
      make("thead", "", [head]),
      make("tbody", "", rows),
    ]),
  ]);
  scroller.tabIndex = 0;
  scroller.setAttribute("aria-label", "Each forecast for the picked day or night");
  replaceChildren(host, [
    make("p", "font-semibold", [table.heading]),
    make("p", "mt-0.5 text-sm text-mute", [
      "Tap a snow bar in the chart to pick another day or night.",
    ]),
    scroller,
  ]);
}
