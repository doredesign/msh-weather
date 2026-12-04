// The header's moving parts: when the data was refreshed, the season switch
// and the two readouts (the sno-parks in winter; the Bivouac or the summit in
// climbing season).

import { bivouacStatus } from "../lib/bivouac";
import { levelById, nextDay } from "../lib/mountain";
import { parkShortName, refreshedText } from "../lib/pageText";
import type { Mode, Readout } from "../lib/seasonView";
import { climbingReadouts, isHugeReadout, MODE, MODES, winterReadouts } from "../lib/seasonView";
import { LEVEL, PARK_KEYS } from "../lib/settings";
import { toVerdict } from "../lib/verdict";
import { byId, make, replaceChildren, setPressed } from "./dom";
import type { PageActions, PageState } from "./state";

const MODE_ATTRIBUTE = "data-mode";

export function headerReadouts(state: PageState): Readout[] {
  const { data, forecast } = state.page;
  if (state.mode === MODE.WINTER) {
    return winterReadouts(
      PARK_KEYS.map((key) => {
        const park = data.parks[key];
        return { shortName: parkShortName(park), now: park.now, verdict: toVerdict(park.verdict) };
      }),
    );
  }
  const access = forecast.access.bivouac;
  const bivouac = access === undefined ? null : bivouacStatus(access, state.today);
  return climbingReadouts(nextDay(levelById(forecast, LEVEL.SUMMIT)), bivouac);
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
