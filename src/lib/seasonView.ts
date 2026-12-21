// The season view: winter leads with the sno-park, climbing season with
// Climbers Bivouac access and summit weather. The section order for each, the
// link fragment that picks one, and the header's two readouts.

import type { ParkModelDay } from "./dataShapes";
import type { EstimateMark } from "./estimateBasis";
import { formatInches, formatSnow, sum } from "./format";
import { LONE_BUTTE_HASH, SNOW_COMING_DAYS } from "./settings";
import type { Verdict } from "./verdict";
import { VERDICT_SHORT } from "./verdict";

export const MODE = { WINTER: "winter", CLIMBING: "climbing" } as const;
export type Mode = (typeof MODE)[keyof typeof MODE];
export const MODES: readonly Mode[] = [MODE.WINTER, MODE.CLIMBING];
export const MODE_LABEL: Record<Mode, string> = {
  [MODE.WINTER]: "Winter",
  [MODE.CLIMBING]: "Climbing season",
};

export const SECTION = {
  MOUNTAIN: "mountain",
  SEVEN_DAY: "fc",
  SNOW_DEPTH: "season",
  STATIONS: "stations",
  FORECASTERS: "fx",
  REPORTS: "reports",
  PARKS: "parks",
  MORE: "more",
} as const;
export type Section = (typeof SECTION)[keyof typeof SECTION];
export const SECTIONS: readonly Section[] = Object.values(SECTION);

export const SECTION_ORDER: Record<Mode, readonly Section[]> = {
  [MODE.WINTER]: [
    SECTION.MOUNTAIN,
    SECTION.SEVEN_DAY,
    SECTION.SNOW_DEPTH,
    SECTION.STATIONS,
    SECTION.FORECASTERS,
    SECTION.REPORTS,
    SECTION.MORE,
  ],
  [MODE.CLIMBING]: [
    SECTION.MOUNTAIN,
    SECTION.STATIONS,
    SECTION.FORECASTERS,
    SECTION.REPORTS,
    SECTION.PARKS,
    SECTION.MORE,
  ],
};

export interface SectionNames {
  title: string;
  tab: string;
}
export const SECTION_NAMES: Record<Section, SectionNames> = {
  [SECTION.MOUNTAIN]: { title: "Weather on the mountain", tab: "Mountain" },
  [SECTION.SEVEN_DAY]: { title: "7-day forecast", tab: "7-day" },
  [SECTION.SNOW_DEPTH]: { title: "Snow depth this season", tab: "Depth" },
  [SECTION.STATIONS]: { title: "Snow at the stations", tab: "Stations" },
  [SECTION.FORECASTERS]: { title: "What forecasters say", tab: "Forecasters" },
  [SECTION.REPORTS]: { title: "Latest reports", tab: "Reports" },
  [SECTION.PARKS]: { title: "The sno-parks", tab: "Sno-parks" },
  [SECTION.MORE]: { title: "More about this page", tab: "About" },
};

export const sectionAnchor = (section: Section): string => `sec-${section}`;

// The phone's bottom bar holds this many sections and More, which opens a
// sheet listing the rest. A section in NOT_A_MAIN_TAB never takes a place in
// the bar: the stations section (plan 14) sits in the sheet, so the bar's four
// stay the four readers know.
export const MAIN_TABS = 4;
const NOT_A_MAIN_TAB: readonly Section[] = [SECTION.STATIONS];

export function tabSplit(mode: Mode): { main: Section[]; more: Section[] } {
  const order = SECTION_ORDER[mode];
  const main = order.filter((section) => !NOT_A_MAIN_TAB.includes(section)).slice(0, MAIN_TABS);
  return { main, more: order.filter((section) => !main.includes(section)) };
}

const CLIMBING_HASH = `#${MODE.CLIMBING}`;

// "#climbing" opens the climbing-season view.
export function readHash(hash: string): Mode {
  return hash === CLIMBING_HASH ? MODE.CLIMBING : MODE.WINTER;
}

// The old page's "#lone-butte" now means Lone Butte's own page.
export function isLoneButteHash(hash: string): boolean {
  return hash === `#${LONE_BUTTE_HASH}`;
}

export function hashForMode(mode: Mode): string {
  return mode === MODE.CLIMBING ? CLIMBING_HASH : "";
}

export interface Readout {
  name: string;
  big: string;
  unit: string | null;
  note: string;
  isLoud: boolean;
  // How a sno-park's estimate was worked out, beside the note; null for any
  // other readout, and for data written before reported depths (plan 09).
  mark: EstimateMark | null;
}

export interface ParkReadoutInput {
  shortName: string;
  now: number | null;
  verdict: Verdict;
  mark: EstimateMark | null;
}

export function parkReadout(park: ParkReadoutInput): Readout {
  return {
    name: park.shortName,
    big: formatInches(park.now),
    unit: "in",
    note: VERDICT_SHORT[park.verdict],
    isLoud: false,
    mark: park.mark,
  };
}

// The middle forecast's new snow at a sno-park over the next few days.
export function snowComingInches(days: readonly ParkModelDay[], today: string): number {
  const ahead = days.filter((day) => day.date >= today).slice(0, SNOW_COMING_DAYS);
  return sum(ahead.map((day) => day.snow?.mid ?? 0));
}

export function snowComingReadout(days: readonly ParkModelDay[], today: string): Readout {
  return {
    name: "Snow coming",
    big: formatSnow(snowComingInches(days, today)),
    unit: "in",
    note: `Next ${String(SNOW_COMING_DAYS)} days`,
    isLoud: false,
    mark: null,
  };
}

// Both readouts share one size, set by the longer of the two.
export function isHugeReadout(readouts: readonly Readout[]): boolean {
  return readouts.every((readout) => readout.big.length <= 2);
}
