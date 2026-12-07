// Snow depth this season (the sno-park's estimate or one SNOTEL station, the
// last 6 weeks or the whole season), this date in past seasons, and the
// calibration chart in "How the estimate works", each with its readout.

import {
  hasOwnDepth,
  hasSnowDepth,
  measuredDepthIntro,
  ownDepthLabel,
  standInLead,
} from "../lib/baseSnow";
import { calibrationChart, calibrationTip } from "../lib/calibrationChart";
import type { Tip } from "../lib/chartTip";
import { HIT_INDEX, READOUT_ROLE } from "../lib/chartTip";
import { pastSeasonValues, pastSummary, seasonDayIndex } from "../lib/climo";
import type { CalibrationPoint, ClimoSeries } from "../lib/dataShapes";
import { keyed, lastOf } from "../lib/dataShapes";
import { SNOW_KIND } from "../lib/mountainConfigShape";
import type { PagePark } from "../lib/pageMountain";
import {
  calibrationCaption,
  pastIntro,
  pastPeek,
  pastSeasonsText,
  snowDepthIntro,
  STATION_READINGS_LINK,
  stationDepthIntro,
  stationReportUrl,
} from "../lib/pageText";
import { pastChart, pastRows, pastTip } from "../lib/pastChart";
import type { PastSource } from "../lib/pastSource";
import { calibrationOf, pastSourceOf, pastValues } from "../lib/pastSource";
import type { SeasonChart } from "../lib/seasonChart";
import { seasonChart } from "../lib/seasonChart";
import { dateAt, scrollsBack, xOf, yOf } from "../lib/seasonLayout";
import type { SeasonSource } from "../lib/seasonSource";
import {
  DEPTH_LINE_LABEL,
  estimateOption,
  seasonSource,
  stationFromOption,
  stationOptions,
} from "../lib/seasonSource";
import { depthOn, seasonTip } from "../lib/seasonTip";
import { DEPTH_RANGE_LABEL, DEPTH_RANGES } from "../lib/settings";
import { DATA_ROLE } from "../lib/svgNode";
import {
  byId,
  byIdOf,
  externalLink,
  LINK_CLASS,
  make,
  PILL_CLASS,
  renderSvg,
  replaceChildren,
  setPressed,
  whenWidthChanges,
} from "./dom";
import type { DepthActions, PageState } from "./state";
import { currentState } from "./state";
import { isTouch, makeTooltip } from "./tooltip";

const HIDDEN = "hidden";
const VISIBLE = "visible";
const SCROLL_HINT = "Scroll the chart back for earlier in the season.";

const pastSource = (state: PageState): PastSource =>
  pastSourceOf(state.page, state.mountain, state.park);

const currentSource = (state: PageState): SeasonSource =>
  seasonSource(state.page, state.park, state.depthStation);

function pastSeasonCount(climo: ClimoSeries | undefined, today: string): number {
  if (climo === undefined) return 0;
  return pastSeasonValues(climo, Math.max(0, seasonDayIndex(today))).length;
}

// The chart's key names the same count of past seasons as the sentence above it.
function renderSeasonKeyCount(count: number): void {
  byId("season-key-count").textContent = pastSeasonsText(count);
}

function renderSeasonIntro(state: PageState, source: SeasonSource): void {
  const sub = byId("season-sub");
  if (source.station === null) {
    const park = keyed(state.page.data.parks, state.park.key, "data.json parks");
    const count = pastSummary(pastValues(pastSource(state)).values).count;
    renderSeasonKeyCount(count);
    sub.textContent =
      state.park.station === null
        ? snowDepthIntro(park, count)
        : measuredDepthIntro(state.park, park, stationName(state, state.park.station), count);
    return;
  }
  const today = lastOf(source.chart.series, "snow depth reading")[0];
  const station = keyed(state.page.data.stations, source.station, "data.json stations");
  const count = pastSeasonCount(source.chart.climo, today);
  renderSeasonKeyCount(count);
  replaceChildren(sub, [
    standInLead(state.park),
    `${stationDepthIntro(source.title, source.elev, count)} `,
    externalLink(stationReportUrl(station.triplet), STATION_READINGS_LINK, LINK_CLASS),
    ".",
  ]);
}

function optionOf(option: { value: string; label: string }): HTMLOptionElement {
  const element = make("option", "", [option.label]);
  element.value = option.value;
  return element;
}

function stationName(state: PageState, key: string): string {
  return keyed(state.page.data.stations, key, "data.json stations").name;
}

// The sno-park's own line comes first when it has a depth of its own.
function parkOptions(state: PageState): HTMLOptGroupElement[] {
  if (!hasOwnDepth(state.park)) return [];
  const own = make("optgroup");
  own.label = ownDepthLabel(state.park);
  own.append(optionOf(estimateOption(state.page.data, state.park)));
  return [own];
}

function renderSeasonControls(state: PageState, actions: DepthActions): void {
  const picker = byIdOf("season-source", HTMLSelectElement);
  const stations = make("optgroup");
  stations.label = "SNOTEL station, measured";
  stations.append(...stationOptions(state.page.data, state.mountain).map(optionOf));
  replaceChildren(picker, [...parkOptions(state), stations]);
  picker.value = state.depthStation ?? estimateOption(state.page.data, state.park).value;
  picker.onchange = () => {
    actions.pickDepthStation(stationFromOption(state.mountain, picker.value));
  };
  const rangeSwitch = byId("season-range");
  const hadFocus = rangeSwitch.contains(document.activeElement);
  replaceChildren(
    rangeSwitch,
    DEPTH_RANGES.map((range) => {
      const button = make("button", PILL_CLASS, [DEPTH_RANGE_LABEL[range]]);
      button.type = "button";
      setPressed(button, range === state.depthRange);
      button.addEventListener("click", () => {
        actions.pickDepthRange(range);
      });
      return button;
    }),
  );
  if (hadFocus) rangeSwitch.querySelector<HTMLButtonElement>("[aria-pressed=true]")?.focus();
}

export function renderSnowDepthText(state: PageState, actions: DepthActions): void {
  if (!hasSnowDepth(state.mountain, state.park)) return;
  const source = currentSource(state);
  const past = pastSource(state);
  const { date, values } = pastValues(past);
  const summary = pastSummary(values);
  renderSeasonIntro(state, source);
  renderSeasonControls(state, actions);
  byId("season-key-line").textContent = DEPTH_LINE_LABEL[source.kind];
  byId("season-key-thin").hidden = !source.chart.hasThinLine;
  byId("past-peek").textContent = pastPeek(summary.enough, summary.count, date, past.place);
  byId("past-sub").textContent = pastIntro(date, summary, past.lead);
  const calibration = parkCalibration(state);
  if (calibration !== null) {
    const park = keyed(state.page.data.parks, state.park.key, "data.json parks");
    byId("cal-caption").textContent = calibrationCaption(park, calibration.length);
  }
}

const parkCalibration = (state: PageState): CalibrationPoint[] | null =>
  calibrationOf(state.page, state.park);

function role(chart: SVGElement, name: string): SVGElement {
  const element = chart.querySelector<SVGElement>(`[${DATA_ROLE}="${name}"]`);
  if (element === null) throw new Error(`The snow depth chart has no ${name}`);
  return element;
}

function wireSeasonReadout(
  plot: SVGElement,
  chart: SeasonChart,
  source: SeasonSource,
  tip: ReturnType<typeof makeTooltip>,
): void {
  const cross = role(plot, READOUT_ROLE.CROSS);
  const dot = role(plot, READOUT_ROLE.DOT);
  const move = (event: PointerEvent): void => {
    const box = plot.getBoundingClientRect();
    const date = dateAt(
      chart.frame,
      ((event.clientX - box.left) / box.width) * chart.frame.plotWidth,
    );
    const x = String(xOf(chart.frame, date));
    cross.setAttribute("x1", x);
    cross.setAttribute("x2", x);
    cross.setAttribute("visibility", VISIBLE);
    const depth = depthOn(chart.lines, date);
    dot.setAttribute("visibility", depth === null ? HIDDEN : VISIBLE);
    if (depth !== null) {
      dot.setAttribute("cx", x);
      dot.setAttribute("cy", String(yOf(chart.frame, depth)));
    }
    tip.show(seasonTip(chart.lines, date, source.kind, source.stations), event);
  };
  const hide = (event: PointerEvent): void => {
    if (isTouch(event)) return;
    tip.hide();
    cross.setAttribute("visibility", HIDDEN);
    dot.setAttribute("visibility", HIDDEN);
  };
  const area = role(plot, READOUT_ROLE.AREA);
  area.addEventListener("pointermove", move);
  area.addEventListener("pointerdown", move);
  area.addEventListener("pointerleave", hide);
}

export function drawSeasonChart(state: PageState, width: number): void {
  const host = byId("season");
  const source = currentSource(state);
  const chart = seasonChart(source.chart, width, state.depthRange);
  const plot = renderSvg(chart.plot);
  const scroller = make(
    "div",
    // Reversed, so the view opens at the right end (today and the forecast) and
    // stays there when the page moves the section, which resets a scroll position.
    "flex min-w-0 flex-1 flex-row-reverse overflow-x-auto overflow-y-hidden overscroll-x-contain",
    [plot],
  );
  const scrolls = scrollsBack(chart.frame);
  if (scrolls) {
    scroller.tabIndex = 0;
    scroller.setAttribute("role", "group");
    scroller.setAttribute("aria-label", `${source.title} snow depth, scrolls sideways`);
  }
  const tip = makeTooltip(host);
  const hint = make("p", "mt-2 text-xs text-mute", [scrolls ? SCROLL_HINT : ""]);
  replaceChildren(host, [
    make("div", "flex", [make("div", "shrink-0", [renderSvg(chart.axis)]), scroller]),
    tip.element,
    hint,
  ]);
  scroller.addEventListener(
    "scroll",
    () => {
      tip.hide();
    },
    { passive: true },
  );
  wireSeasonReadout(plot, chart, source, tip);
}

// A readout on each numbered shape (a past season's row, a calibration dot).
function wireHits(
  chart: SVGElement,
  tipFor: (index: number) => Tip | null,
  host: HTMLElement,
): void {
  const tip = makeTooltip(host);
  host.append(tip.element);
  for (const hit of chart.querySelectorAll<SVGElement>(`[${DATA_ROLE}="${READOUT_ROLE.HIT}"]`)) {
    const content = tipFor(Number(hit.getAttribute(HIT_INDEX)));
    if (content === null)
      throw new Error(`A chart readout names no item ${String(hit.getAttribute(HIT_INDEX))}`);
    const show = (event: PointerEvent): void => {
      tip.show(content, event);
    };
    hit.addEventListener("pointermove", show);
    hit.addEventListener("pointerdown", show);
    hit.addEventListener("pointerleave", (event) => {
      if (!isTouch(event)) tip.hide();
    });
  }
}

export function drawPastChart(state: PageState, width: number): void {
  const host = byId("past");
  const past = pastSource(state);
  const { date, values } = pastValues(past);
  const rows = pastRows(values, past.now);
  const chart = renderSvg(pastChart(rows, width, date));
  replaceChildren(host, [chart]);
  wireHits(
    chart,
    (index) => {
      const row = rows[index];
      return row === undefined ? null : pastTip(row);
    },
    host,
  );
}

function drawCalibrationChart(state: PageState, width: number): void {
  const host = byId("cal");
  const points = parkCalibration(state) ?? [];
  const name = keyed(state.page.data.parks, state.park.key, "data.json parks").name;
  const chart = renderSvg(calibrationChart(points, width, name));
  replaceChildren(host, [chart]);
  wireHits(
    chart,
    (index) => {
      const point = points[index];
      return point === undefined ? null : calibrationTip(point);
    },
    host,
  );
}

// The season and past-season charts' redraws: a page with no snow depth to
// chart (hasSnowDepth) has neither, so its redraws do nothing.
export function watchSnowDepth(state: PageState): { season: () => void; past: () => void } {
  if (!hasSnowDepth(state.mountain, state.park)) {
    return { season: () => undefined, past: () => undefined };
  }
  return {
    season: whenWidthChanges(byId("season"), (width) => {
      drawSeasonChart(currentState(), width);
    }),
    past: whenWidthChanges(byId("past"), (width) => {
      drawPastChart(currentState(), width);
    }),
  };
}

// The calibration chart's redraw: only a fitted estimate's page has the chart
// (MoreSection.astro), so any other base's redraw does nothing.
export function watchCalibration(park: PagePark): () => void {
  if (park.kind !== SNOW_KIND.ESTIMATE) return () => undefined;
  return whenWidthChanges(byId("cal"), (width) => {
    drawCalibrationChart(currentState(), width);
  });
}
