// What the reader has chosen, and this run's data. One value, replaced whole
// on each change, so every view reads the same choices.

import type { PageData } from "../lib/dataShapes";
import type { Mode } from "../lib/seasonView";
import type { BaseLevelId, DepthRange, ParkKey, Pick, StationKey } from "../lib/settings";

export interface PageState {
  page: PageData;
  mode: Mode;
  park: ParkKey;
  pick: Pick;
  // The base the reader chose over the season's, if any.
  baseChoice: BaseLevelId | null;
  // The day or night picked in the mountain chart.
  period: number;
  // The snow depth chart: a SNOTEL station in place of the sno-park's
  // estimate (null for the estimate), and its time range.
  depthStation: StationKey | null;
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
  pickDepthStation: (station: StationKey | null) => void;
  pickDepthRange: (range: DepthRange) => void;
}

// What a view calls when the reader picks something.
export interface PageActions extends DepthActions {
  setMode: (mode: Mode) => void;
  pickLevel: (pick: Pick) => void;
  pickBase: (base: BaseLevelId) => void;
  pickPeriod: (period: number) => void;
}
