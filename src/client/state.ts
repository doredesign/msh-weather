// What the reader has chosen, and this run's data. One value, replaced whole
// on each change, so every view reads the same choices. The parts the page
// read are in `parts`, each with what went wrong when it could not be read;
// a view that draws from a part takes its state with that part read
// (EstimateState, ForecastState, StationsState), so it never meets a part that
// is not there.

import type {
  BivouacAccess,
  ClimoData,
  EstimatePart,
  ForecastPart,
  NotesPart,
  StationsPart,
} from "../lib/dataShapes";
import type { PageParts } from "../lib/pageParts";
import type { Mode } from "../lib/seasonView";
import type { BaseLevelId, DepthRange, ParkKey, Pick, StationKey } from "../lib/settings";

export interface PageState {
  parts: PageParts;
  climo: ClimoData;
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

// A view's state once the parts it draws from have been read.
export interface EstimateState extends PageState {
  estimate: EstimatePart;
}
export interface ForecastState extends PageState {
  forecast: ForecastPart;
  // The Forest Service's Bivouac status, null when the page has no Bivouac part.
  bivouac: BivouacAccess | null;
}
export interface SevenDayState extends EstimateState, ForecastState {}
// The stations section (plan 14): the station readings, and the estimate for
// the sno-parks it marks among them, null when the estimate could not be read.
export interface StationsState extends PageState {
  stations: StationsPart;
  estimate: EstimatePart | null;
}

// Each part the page drew from, or null when it could not be read.
export interface ReadParts {
  estimate: EstimatePart | null;
  forecast: ForecastPart | null;
  notes: NotesPart | null;
  bivouac: BivouacAccess | null;
  stations: StationsPart | null;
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
