// Snow depth this season (the sno-park's estimate or one SNOTEL station, the
// last 6 weeks or the whole season), this date in past seasons, and the
// calibration chart in "How the estimate works", each with its readout.

import { calibrationChart, calibrationTip } from "../lib/calibrationChart";
import type { Tip } from "../lib/chartTip";
import { HIT_INDEX, READOUT_ROLE } from "../lib/chartTip";
import { pastSeasonValues, pastSummary, seasonDayIndex } from "../lib/climo";
import type { ClimoSeries } from "../lib/dataShapes";
import { lastOf } from "../lib/dataShapes";
import { estimateMark } from "../lib/estimateBasis";
import { DATE_STYLE, formatDate } from "../lib/format";
import { projectionFrom } from "../lib/freshness";
import {
  calibrationCaption,
  pastIntro,
  pastPeek,
  snowDepthIntro,
  STATION_READINGS_LINK,
  stationDepthIntro,
  stationReportUrl,
} from "../lib/pageText";
import { pastChart, pastRows, pastTip } from "../lib/pastChart";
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
} from "./dom";
import { MARK_PLACE, markNodes } from "./estimateMarkView";
import type { DepthActions, EstimateState } from "./state";
import { isTouch, makeTooltip } from "./tooltip";

const HIDDEN = "hidden";
const VISIBLE = "visible";
const SCROLL_HINT = "Scroll the chart back for earlier in the season.";

function pastValues(state: EstimateState): {
  date: string;
  values: ReturnType<typeof pastSeasonValues>;
} {
  const park = state.estimate.parks[state.park];
  const today = lastOf(park.series, "snow depth reading")[0];
  const values = pastSeasonValues(
    state.climo.parks[state.park],
    Math.max(0, seasonDayIndex(today)),
  );
  return { date: formatDate(today, DATE_STYLE.SHORT), values };
}

const currentSource = (state: EstimateState): SeasonSource =>
  seasonSource(state, state.park, state.depthStation);

function pastSeasonCount(climo: ClimoSeries | undefined, today: string): number {
  if (climo === undefined) return 0;
  return pastSeasonValues(climo, Math.max(0, seasonDayIndex(today))).length;
}

function renderSeasonIntro(state: EstimateState, source: SeasonSource): void {
  const sub = byId("season-sub");
  if (source.station === null) {
    const park = state.estimate.parks[state.park];
    const pastCount = pastSummary(pastValues(state).values).count;
    const intro = snowDepthIntro(park, pastCount, projectionFrom(state.estimate));
    const mark = estimateMark(park);
    // With a mark, the sentence's own "give or take 8 in" is the chip.
    replaceChildren(
      sub,
      mark === null
        ? [`${intro.before}${intro.giveOrTake}${intro.after}`]
        : [intro.before, ...markNodes(mark, MARK_PLACE.SEASON, intro.giveOrTake), intro.after],
    );
    return;
  }
  const today = lastOf(source.chart.series, "snow depth reading")[0];
  const station = state.estimate.stations[source.station];
  replaceChildren(sub, [
    `${stationDepthIntro(source.title, source.elev, pastSeasonCount(source.chart.climo, today))} `,
    externalLink(stationReportUrl(station.triplet), STATION_READINGS_LINK, LINK_CLASS),
    ".",
  ]);
}

function optionOf(option: { value: string; label: string }): HTMLOptionElement {
  const element = make("option", "", [option.label]);
  element.value = option.value;
  return element;
}

function renderSeasonControls(state: EstimateState, actions: DepthActions): void {
  const picker = byIdOf("season-source", HTMLSelectElement);
  const estimate = make("optgroup");
  estimate.label = "Sno-park estimate";
  estimate.append(optionOf(estimateOption(state.estimate, state.park)));
  const stations = make("optgroup");
  stations.label = "SNOTEL station, measured";
  stations.append(...stationOptions(state.estimate).map(optionOf));
  replaceChildren(picker, [estimate, stations]);
  picker.value = estimateOption(state.estimate, state.park).value;
  if (state.depthStation !== null) picker.value = state.depthStation;
  picker.onchange = () => {
    actions.pickDepthStation(stationFromOption(picker.value));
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

export function renderSnowDepthText(state: EstimateState, actions: DepthActions): void {
  const park = state.estimate.parks[state.park];
  const source = currentSource(state);
  const { date, values } = pastValues(state);
  const summary = pastSummary(values);
  renderSeasonIntro(state, source);
  renderSeasonControls(state, actions);
  byId("season-key-line").textContent = DEPTH_LINE_LABEL[source.kind];
  byId("season-key-thin").hidden = !source.chart.hasThinLine;
  byId("season-key-reported").hidden = source.chart.reported.length === 0;
  byId("past-peek").textContent = pastPeek(summary.enough, summary.count, date, park);
  byId("past-sub").textContent = pastIntro(date, summary);
  const calibration = state.climo.parks[state.park].calibration;
  byId("cal-caption").textContent = calibrationCaption(park, calibration.length);
}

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

export function drawSeasonChart(state: EstimateState, width: number): void {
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

export function drawPastChart(state: EstimateState, width: number): void {
  const host = byId("past");
  const { date, values } = pastValues(state);
  const rows = pastRows(values, state.estimate.parks[state.park].now);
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

export function drawCalibrationChart(state: EstimateState, width: number): void {
  const host = byId("cal");
  const points = state.climo.parks[state.park].calibration;
  const chart = renderSvg(calibrationChart(points, width, state.estimate.parks[state.park].name));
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
