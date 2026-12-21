// One station in full (plan 14): its four readings, then three strips on one
// time axis (snow depth, temperature, precipitation) for 7 days, 6 weeks or
// the whole season, read with the page's one readout box. The same view fills
// the wide layout's panel and the bottom sheet; both keep one size, so
// stepping to the next station moves nothing.

import { STATION_READINGS_LINK, stationReportUrl } from "../lib/pageText";
import type { History } from "../lib/stationHistory";
import { stationHistory } from "../lib/stationHistory";
import { momentAt, xOfMoment } from "../lib/stationHistoryFrame";
import { stationHistoryTip } from "../lib/stationHistoryTip";
import { dayOf, dayStart } from "../lib/stationReadings";
import { STATION_RANGE, STATION_RANGE_LABEL, STATION_RANGES } from "../lib/stationSettings";
import type { StationEntry } from "../lib/stationsModel";
import { stationOf, stepFrom } from "../lib/stationsModel";
import {
  elevationAndPlace,
  readingWords,
  restingValues,
  STEP_DOWN,
  STEP_UP,
  stripTitles,
} from "../lib/stationText";
import {
  externalLink,
  LINK_CLASS,
  make,
  PILL_CLASS,
  renderSvg,
  replaceChildren,
  setPressed,
  whenWidthChanges,
} from "./dom";
import type { StationsActions, StationsView } from "./stationsView";
import { changeChip } from "./stationsView";
import type { Tooltip } from "./tooltip";
import { isTouch, makeTooltip } from "./tooltip";

const MS_PER_HOUR = 3_600_000;
const STEP_PATH = { UP: "M2 9l5-5 5 5", DOWN: "M2 5l5 5 5-5" } as const;
const BACK_PATH = "M9 2L4 7l5 5";
const STROKE = {
  fill: "none",
  stroke: "currentColor",
  "stroke-linecap": "round",
  "stroke-linejoin": "round",
} as const;
const STEP_CLASS =
  "grid size-9 shrink-0 cursor-pointer place-items-center rounded-full border border-line hover:border-mute disabled:cursor-default disabled:opacity-35";
const VISIBLE = "opacity-35";
const HIDDEN = "opacity-0";

export interface FullView {
  show: (view: StationsView) => void;
}

function stepButton(label: string, path: string, onClick: () => void): HTMLButtonElement {
  const button = make("button", STEP_CLASS, [
    renderSvg({
      tag: "svg",
      attrs: { viewBox: "0 0 14 14", class: "size-3.5", "aria-hidden": "true" },
      children: [
        {
          tag: "path",
          attrs: {
            d: path,
            fill: "none",
            stroke: "currentColor",
            "stroke-width": 1.75,
            "stroke-linecap": "round",
            "stroke-linejoin": "round",
          },
          children: [],
        },
      ],
    }),
  ]);
  button.type = "button";
  button.setAttribute("aria-label", label);
  button.addEventListener("click", onClick);
  return button;
}

function readings(entry: StationEntry): HTMLElement {
  const now = entry.series.now;
  const chip = now.isDepthOld ? null : changeChip(now.change24);
  return make(
    "dl",
    "grid grid-cols-2 gap-x-4 gap-y-4 @lg:grid-cols-4",
    readingWords(now).map((reading, index) =>
      make("div", "min-w-0", [
        make("dt", "text-xs text-mute", [reading.label]),
        make("dd", "mt-0.5 font-display text-xl font-bold tabular-nums", [reading.value]),
        index === 0 && chip !== null
          ? make("dd", "mt-1", [chip])
          : make("dd", "mt-0.5 text-xs text-mute", [reading.note]),
      ]),
    ),
  );
}

function rangeSwitch(view: StationsView, actions: StationsActions): HTMLElement {
  const group = make(
    "div",
    "flex w-fit rounded-full border border-line bg-sheet p-1 text-sm",
    STATION_RANGES.map((range) => {
      const button = make("button", `cursor-pointer ${PILL_CLASS}`, [STATION_RANGE_LABEL[range]]);
      button.type = "button";
      setPressed(button, range === view.range);
      button.addEventListener("click", () => {
        actions.pickRange(range);
      });
      return button;
    }),
  );
  group.setAttribute("role", "group");
  group.setAttribute("aria-label", "Time range");
  return group;
}

function stripRow(title: string, value: string, strip: SVGElement): Element[] {
  return [
    make("div", "mt-2 flex items-baseline justify-between gap-3 text-xs first:mt-0", [
      make("span", "text-mute", [title]),
      make("span", "font-semibold tabular-nums", [value]),
    ]),
    strip,
  ];
}

// What the strips drew last: what a pointer over them reads from.
interface Drawn {
  history: History;
  view: StationsView;
  cross: HTMLElement;
  tip: Tooltip;
}

// The line and the readout that follow a pointer or a finger across the
// strips. Wired once; `drawn` gives whatever the strips show now.
function wireReadout(host: HTMLElement, drawn: () => Drawn | null): void {
  const move = (event: PointerEvent): void => {
    const now = drawn();
    if (now === null) return;
    const { history, view, cross, tip } = now;
    const moment = momentAt(history.frame, event.clientX - host.getBoundingClientRect().left);
    // The longer views read whole days, so the line stands at the day's middle.
    const middle = dayStart(dayOf(moment)) + 12 * MS_PER_HOUR;
    const spot = view.range === STATION_RANGE.WEEK ? moment : middle;
    cross.style.left = `${String(xOfMoment(history.frame, spot))}px`;
    cross.classList.replace(HIDDEN, VISIBLE);
    tip.show(
      stationHistoryTip(stationOf(view.model, view.selected).series, moment, view.range),
      event,
    );
  };
  host.addEventListener("pointermove", move);
  host.addEventListener("pointerdown", move);
  host.addEventListener("pointerleave", (event) => {
    const now = drawn();
    if (now === null || isTouch(event)) return;
    now.tip.hide();
    now.cross.classList.replace(VISIBLE, HIDDEN);
  });
}

function drawStrips(host: HTMLElement, view: StationsView, width: number): Drawn {
  const entry = stationOf(view.model, view.selected);
  const history = stationHistory({
    series: entry.series,
    firstDay: view.model.firstDay,
    asOf: view.model.asOf,
    range: view.range,
    width,
  });
  const titles = stripTitles(view.range);
  const resting = restingValues(entry.series.now);
  const cross = make("div", `pointer-events-none absolute top-0 bottom-5 w-px bg-ink ${HIDDEN}`);
  const tip = makeTooltip(host);
  replaceChildren(host, [
    ...stripRow(titles.depth, resting.depth, renderSvg(history.depth)),
    ...stripRow(titles.temp, resting.temp, renderSvg(history.temp)),
    ...stripRow(titles.precip, resting.precip, renderSvg(history.precip)),
    cross,
    tip.element,
  ]);
  return { history, view, cross, tip };
}

// "All stations": the way back from the wide layout's panel to the list.
function backButton(label: string, actions: StationsActions): HTMLElement {
  const button = make(
    "button",
    "mb-2 flex cursor-pointer items-center gap-1.5 text-sm font-medium text-cyan-dim hover:underline",
    [
      renderSvg({
        tag: "svg",
        attrs: { viewBox: "0 0 14 14", class: "size-3", "aria-hidden": "true" },
        children: [
          { tag: "path", attrs: { d: BACK_PATH, ...STROKE, "stroke-width": 2 }, children: [] },
        ],
      }),
      label,
    ],
  );
  button.type = "button";
  button.addEventListener("click", actions.close);
  return button;
}

// Builds the view inside its host once; `show` fills it for the picked
// station. Its head (the name, the steps and, with a `backLabel`, the way
// back) stays in view while the rest scrolls under it.
export function makeFullView(
  host: HTMLElement,
  actions: StationsActions,
  backLabel: string | null,
): FullView {
  const name = make("h3", "truncate font-display text-xl font-bold");
  const place = make("p", "truncate text-sm text-mute");
  const stepUp = stepButton(STEP_UP, STEP_PATH.UP, () => {
    actions.step(-1);
  });
  const stepDown = stepButton(STEP_DOWN, STEP_PATH.DOWN, () => {
    actions.step(1);
  });
  const numbers = make("div", "@container mt-1");
  const range = make("div", "mt-5 border-t border-line pt-4");
  const strips = make("div", "relative mt-3 w-full touch-pan-y overflow-hidden select-none");
  const link = make("p", "mt-3 text-sm");
  replaceChildren(host, [
    make("div", "sticky top-0 z-10 -mx-5 bg-sheet px-5 pt-4 pb-3", [
      ...(backLabel === null ? [] : [backButton(backLabel, actions)]),
      make("div", "flex items-center gap-2", [
        make("div", "min-w-0 flex-1", [name, place]),
        stepUp,
        stepDown,
      ]),
    ]),
    numbers,
    range,
    strips,
    link,
  ]);
  let shown: StationsView | null = null;
  let drawn: Drawn | null = null;
  wireReadout(strips, () => drawn);
  const redraw = whenWidthChanges(strips, (width) => {
    if (shown !== null) drawn = drawStrips(strips, shown, width);
  });
  return {
    show(view) {
      shown = view;
      const entry = stationOf(view.model, view.selected);
      name.textContent = entry.name;
      place.textContent = elevationAndPlace(entry.elevFt, entry.place);
      stepUp.disabled = stepFrom(view.model, entry.key, -1) === null;
      stepDown.disabled = stepFrom(view.model, entry.key, 1) === null;
      replaceChildren(numbers, [readings(entry)]);
      replaceChildren(range, [rangeSwitch(view, actions)]);
      replaceChildren(link, [
        externalLink(stationReportUrl(entry.triplet), STATION_READINGS_LINK, LINK_CLASS),
      ]);
      redraw();
    },
  };
}
