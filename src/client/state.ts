// What the reader has chosen, and this run's data. One value, replaced whole
// on each change, so every view reads the same choices.

import type { PageData } from "../lib/dataShapes";
import type { PageMountain, PagePark } from "../lib/pageMountain";
import type { Mode } from "../lib/seasonView";
import type { DepthRange, Pick } from "../lib/settings";

export interface PageState {
  page: PageData;
  // The page's mountain, from its JSON island.
  mountain: PageMountain;
  mode: Mode;
  park: PagePark;
  pick: Pick;
  // The base level the reader chose over the season's, if any.
  baseChoice: string | null;
  // The day or night picked in the mountain chart.
  period: number;
  // The snow depth chart: a SNOTEL station in place of the sno-park's
  // estimate (null for the estimate), and its time range.
  depthStation: string | null;
  depthRange: DepthRange;
  // The date the page compares against (YYYY-MM-DD), and the clock at load.
  today: string;
  now: Date;
}

let current: PageState | null = null;

export function currentState(): PageState {
  if (current === null) throw new Error("The page's data has not loaded yet");
  return current;
}

export function setState(next: PageState): void {
  current = next;
}

export function updateState(patch: Partial<PageState>): PageState {
  const next = { ...currentState(), ...patch };
  current = next;
  return next;
}

// What the snow depth chart's controls call; a sno-park's own page has only these.
export interface DepthActions {
  pickDepthStation: (station: string | null) => void;
  pickDepthRange: (range: DepthRange) => void;
}

// What a view calls when the reader picks something.
export interface PageActions extends DepthActions {
  setMode: (mode: Mode) => void;
  pickLevel: (pick: Pick) => void;
  pickBase: (base: string) => void;
  pickPeriod: (period: number) => void;
}
