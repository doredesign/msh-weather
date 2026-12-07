// The header's moving parts: when the data was refreshed, the season switch
// and the two readouts (src/lib/readouts.ts picks the main page's).

import { baseReadout } from "../lib/baseSnow";
import { keyed } from "../lib/dataShapes";
import { mainPark } from "../lib/pageMountain";
import { refreshedText } from "../lib/pageText";
import { pickReadouts, readConditions } from "../lib/readouts";
import type { Mode, Readout } from "../lib/seasonView";
import { FIGURE_ROOM, isHugeReadout, MODES, NO_FIGURE, snowComingReadout } from "../lib/seasonView";
import { byId, make, replaceChildren, setPressed } from "./dom";
import type { PageActions, PageState } from "./state";

const MODE_ATTRIBUTE = "data-mode";

// The main page's readouts follow the season and the conditions (plan 05); a
// sno-park's own page shows its depth and the snow coming there.
export function headerReadouts(state: PageState): Readout[] {
  if (state.park.key === mainPark(state.mountain).key) {
    return pickReadouts(state.mode, readConditions(state.page, state.mountain, state.today));
  }
  const parkDays = keyed(state.page.forecast.parks, state.park.key, "forecast.json parks").days;
  return [baseReadout(state.park, state.page.data), snowComingReadout(parkDays, state.today)];
}

function readoutElement(readout: Readout, isHuge: boolean): HTMLElement {
  const size = isHuge ? "text-7xl sm:text-9xl" : "text-[2.4rem] sm:text-7xl";
  const hasFigure = readout.big !== NO_FIGURE;
  const number = make(
    "span",
    `font-display font-black ${size} leading-[0.9] tracking-tight tabular-nums`,
    [hasFigure ? readout.big : FIGURE_ROOM],
  );
  if (!hasFigure) {
    number.classList.add("invisible");
    number.setAttribute("aria-hidden", "true");
  }
  const figure = make("p", "mt-1 flex items-baseline gap-x-1.5 whitespace-nowrap sm:mt-2", [
    number,
  ]);
  if (readout.unit !== null) {
    figure.append(make("span", "font-display text-xl font-bold sm:text-3xl", [readout.unit]));
  }
  const tone = readout.isLoud ? "text-white" : "text-peach";
  return make("div", "min-w-0", [
    make("p", "font-display text-[0.95rem] leading-tight font-bold sm:text-xl", [readout.name]),
    figure,
    make("p", `mt-2 text-[0.95rem] leading-snug font-medium sm:mt-3 sm:text-lg ${tone}`, [
      readout.note,
    ]),
  ]);
}

export function renderHeader(state: PageState): void {
  byId("fresh").textContent = refreshedText(state.page.data.generated_utc, state.now);
  const readouts = headerReadouts(state);
  const isHuge = isHugeReadout(readouts);
  replaceChildren(
    byId("readouts"),
    readouts.map((readout) => readoutElement(readout, isHuge)),
  );
  for (const button of document.querySelectorAll(`[${MODE_ATTRIBUTE}]`)) {
    setPressed(button, button.getAttribute(MODE_ATTRIBUTE) === state.mode);
  }
}

export function wireModeSwitch(actions: PageActions): void {
  for (const button of document.querySelectorAll<HTMLButtonElement>(`[${MODE_ATTRIBUTE}]`)) {
    const mode = MODES.find((candidate: Mode) => candidate === button.getAttribute(MODE_ATTRIBUTE));
    if (mode === undefined) throw new Error("A season button names no season");
    button.addEventListener("click", () => {
      actions.setMode(mode);
    });
  }
}

export function renderLoadError(error: unknown): void {
  const reason = error instanceof Error ? error.message : String(error);
  replaceChildren(byId("readouts"), [
    make("p", "col-span-2 max-w-xl text-lg leading-snug", [
      "Couldn't load this run's data. Try reloading the page.",
    ]),
    make("p", "col-span-2 mt-2 text-sm text-white/70", [reason]),
  ]);
}
