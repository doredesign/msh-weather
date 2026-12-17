// The 7-day forecast at the picked sno-park: the old page's day cards with the
// trail-map icons, the NWS text, and the snow forecast from each model.

import { formatNumber } from "../lib/format";
import { FALLS_CHIP, FALLS_ICON } from "../lib/icons";
import { parkShortName, sevenDayIntro } from "../lib/pageText";
import type { DayCard, RangeBar } from "../lib/sevenDay";
import { dayCards, modelTable, sevenDayOutlook } from "../lib/sevenDay";
import { byId, make, renderSvg, replaceChildren } from "./dom";
import type { EstimateState, SevenDayState } from "./state";

function rangeBarElement(bar: RangeBar): HTMLElement {
  const band = make("span", "absolute top-px h-2 rounded-full bg-cyan/35");
  band.style.left = `${String(bar.left)}%`;
  band.style.width = `${String(bar.width)}%`;
  const middle = make("span", "absolute -top-px h-3 w-[3px] rounded-sm bg-cyan-dim");
  middle.style.left = `calc(${String(bar.middle)}% - 1.5px)`;
  const element = make("span", "relative mt-2 mb-1 block h-2.5", [
    make("span", "absolute inset-x-0 top-1 h-0.5 rounded-full bg-line"),
    band,
    middle,
  ]);
  element.setAttribute("aria-hidden", "true");
  return element;
}

const keyValue = (key: string, value: string): HTMLElement =>
  make("span", "flex justify-between gap-1.5 text-mute", [
    make("span", "", [key]),
    make("span", "whitespace-nowrap text-ink tabular-nums", [value]),
  ]);

function cardElement(card: DayCard): HTMLElement {
  const lead = make(
    "p",
    `mt-1.5 font-display text-[1.8rem] leading-none font-black tracking-tight ${card.hasSnow ? "text-cyan-dim" : ""}`,
    [
      card.snowLead,
      make("small", "ml-1 font-body text-xs font-medium tracking-normal text-mute", ["in snow"]),
    ],
  );
  const chip = make(
    "p",
    `mt-1.5 mb-2 inline-flex items-start gap-1.5 self-start rounded-md px-1.5 py-1 text-[0.72rem] leading-snug font-semibold ${FALLS_CHIP[card.fallsAs.kind]}`,
    [renderSvg(FALLS_ICON[card.fallsAs.kind]), make("span", "", [card.fallsAs.text])],
  );
  return make(
    "div",
    "flex snap-start flex-col rounded-xl border border-line bg-sheet p-3 text-[0.8rem]",
    [
      make("p", "text-sm font-semibold", [
        card.weekday,
        " ",
        make("span", "font-normal text-mute", [card.monthDay]),
      ]),
      lead,
      make("p", "mt-1.5 text-[0.72rem] leading-snug text-mute", [card.agreement]),
      ...(card.bar === null ? [] : [rangeBarElement(card.bar)]),
      chip,
      make("div", "mt-auto grid gap-0.5 border-t border-line pt-2", [
        keyValue("Precip", card.precip),
        keyValue("Hi, lo", card.highLow),
        keyValue("Chance", card.chance),
        keyValue("On ground", card.onGround),
      ]),
    ],
  );
}

function modelTableElement(state: SevenDayState): HTMLElement[] {
  const days = state.forecast.parks[state.park];
  const table = modelTable(days.days);
  const labels = state.forecast.labels;
  const cell = (text: string, extra = ""): HTMLElement =>
    make("td", `px-2 py-2 text-right ${extra}`, [text]);
  const rows = [
    ...table.rows.map((row) =>
      make("tr", "border-b border-line", [
        make("td", "py-2 pr-4", [labels[row.model]]),
        ...row.values.map((value) => cell(value)),
      ]),
    ),
    make("tr", "", [
      make("td", "py-2 pr-4 font-semibold", ["Middle"]),
      ...table.middle.map((value) => cell(value, "font-semibold text-cyan-dim")),
    ]),
  ];
  const scroller = make("div", "mt-3 overflow-x-auto", [
    make("table", "w-full min-w-[34rem] text-sm tabular-nums", [
      make("thead", "text-mute", [
        make("tr", "border-b border-line", [
          make("th", "py-2 pr-4 text-left font-medium", ["Model"]),
          ...table.head.map((day) => make("th", "px-2 py-2 text-right font-medium", [day])),
        ]),
      ]),
      make("tbody", "", rows),
    ]),
  ]);
  scroller.tabIndex = 0;
  scroller.setAttribute("aria-label", "Snow forecast from each model");
  return [
    make("p", "text-sm text-mute", [
      `New snow in inches at ${formatNumber(days.elev_ft)} ft for each day. A dash means that model doesn't reach that far ahead. Rain or snow is decided by each model's temperature at the sno-park.`,
    ]),
    scroller,
  ];
}

// The heading's sno-park, from the estimate, so it is named even when the
// forecast could not be read and the section shows why instead.
export function renderSevenDayHeading(state: EstimateState): void {
  byId("fc-park").textContent = parkShortName(state.estimate.parks[state.park]);
}

export function renderSevenDay(state: SevenDayState): void {
  const park = state.estimate.parks[state.park];
  byId("fc-outlook").textContent = sevenDayOutlook(park);
  byId("fc-sub").textContent = sevenDayIntro(park);
  replaceChildren(
    byId("fc"),
    dayCards(park, state.forecast.parks[state.park].days).map(cardElement),
  );
  const periods = park.forecast.periods;
  replaceChildren(
    byId("periods"),
    periods.length === 0
      ? [make("p", "", ["Not available."])]
      : periods.map((period) =>
          make("p", "", [
            make("b", "font-semibold text-ink", [`${period.name}.`]),
            ` ${period.detail}`,
          ]),
        ),
  );
  replaceChildren(byId("park-models"), modelTableElement(state));
}
