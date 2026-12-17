// The header's moving parts: when the data was refreshed, the season switch
// and the two readouts (src/lib/readouts.ts picks the main page's).

import { estimateMark } from "../lib/estimateBasis";
import { problemLine } from "../lib/freshness";
import { PAGE_PART } from "../lib/pageParts";
import { parkShortName } from "../lib/pageText";
import { pickReadouts, readConditions } from "../lib/readouts";
import type { Mode, Readout } from "../lib/seasonView";
import { isHugeReadout, MODES, parkReadout, snowComingReadout } from "../lib/seasonView";
import { MAIN_PARK } from "../lib/settings";
import { toVerdict } from "../lib/verdict";
import { byId, make, replaceChildren, setPressed } from "./dom";
import { MARK_PLACE, markNodes } from "./estimateMarkView";
import type { EstimateState, PageActions, PageState, ReadParts } from "./state";

const MODE_ATTRIBUTE = "data-mode";

// The main page's readouts follow the season and the conditions (plan 05); a
// sno-park's own page shows its depth and the snow coming there. Without the
// forecast the header shows the sno-park's depth alone.
export function headerReadouts(state: EstimateState, read: ReadParts): Readout[] {
  const park = state.estimate.parks[state.park];
  const depth = parkReadout({
    shortName: parkShortName(park),
    now: park.now,
    verdict: toVerdict(park.verdict),
    mark: estimateMark(park),
  });
  const { forecast } = read;
  if (forecast === null) return [depth];
  if (state.park === MAIN_PARK) {
    const source = { estimate: state.estimate, forecast, bivouac: read.bivouac };
    return pickReadouts(state.mode, readConditions(source, state.today));
  }
  return [depth, snowComingReadout(forecast.parks[state.park].days, state.today)];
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
  const noteClass = `mt-2 text-[0.95rem] leading-snug font-medium sm:mt-3 sm:text-lg ${tone}`;
  const name = make("p", "font-display text-[0.95rem] leading-tight font-bold sm:text-xl", [
    readout.name,
  ]);
  if (readout.mark === null) {
    return make("div", "min-w-0", [name, figure, make("p", noteClass, [readout.note])]);
  }
  // The give or take chip sits beside the verdict; its panel follows it.
  const [chip, panel] = markNodes(readout.mark, MARK_PLACE.HEADER);
  const note = make("p", `flex flex-wrap items-center gap-x-2.5 gap-y-1 sm:gap-x-3 ${noteClass}`, [
    make("span", "", [readout.note]),
    chip,
  ]);
  return make("div", "min-w-0", [name, figure, note, panel]);
}

function renderReadouts(state: PageState, read: ReadParts): void {
  const estimate = state.parts[PAGE_PART.ESTIMATE];
  if (estimate.problem !== null) {
    replaceChildren(byId("readouts"), [
      make("p", "col-span-2 max-w-xl text-lg leading-snug", [problemLine(estimate)]),
    ]);
    return;
  }
  const readouts = headerReadouts({ ...state, estimate: estimate.part }, read);
  const isHuge = isHugeReadout(readouts);
  replaceChildren(
    byId("readouts"),
    readouts.map((readout) => readoutElement(readout, isHuge)),
  );
}

export function renderHeader(state: PageState, read: ReadParts): void {
  renderReadouts(state, read);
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
