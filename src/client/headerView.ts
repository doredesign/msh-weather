// The header's moving parts: when the data was refreshed, the season switch
// and the two readouts (src/lib/readouts.ts picks the main page's).

import { parkShortName, refreshedText } from "../lib/pageText";
import { pickReadouts, readConditions } from "../lib/readouts";
import type { Mode, Readout } from "../lib/seasonView";
import { isHugeReadout, MODES, parkReadout, snowComingReadout } from "../lib/seasonView";
import { MAIN_PARK } from "../lib/settings";
import { toVerdict } from "../lib/verdict";
import { byId, make, replaceChildren, setPressed } from "./dom";
import type { PageActions, PageState } from "./state";

const MODE_ATTRIBUTE = "data-mode";

// The main page's readouts follow the season and the conditions (plan 05); a
// sno-park's own page shows its depth and the snow coming there.
export function headerReadouts(state: PageState): Readout[] {
  if (state.park === MAIN_PARK) {
    return pickReadouts(state.mode, readConditions(state.page, state.today));
  }
  const park = state.page.data.parks[state.park];
  return [
    parkReadout({
      shortName: parkShortName(park),
      now: park.now,
      verdict: toVerdict(park.verdict),
    }),
    snowComingReadout(state.page.forecast.parks[state.park].days, state.today),
  ];
}

function readoutElement(readout: Readout, isHuge: boolean): HTMLElement {
  const size = isHuge ? "text-7xl sm:text-9xl" : "text-[2.4rem] sm:text-7xl";
  const figure = make("p", "mt-1 flex items-baseline gap-x-1.5 whitespace-nowrap sm:mt-2", [
    make("span", `font-display font-black ${size} leading-[0.9] tracking-tight tabular-nums`, [
      readout.big,
    ]),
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
