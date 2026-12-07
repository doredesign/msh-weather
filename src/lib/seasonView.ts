// The season view: winter leads with the sno-park, climbing season with
// Climbers Bivouac access and summit weather. The section order for each, the
// link fragment that picks one, and the header's two readouts.

import type { ParkModelDay } from "./dataShapes";
import { formatInches, formatSnow, sum } from "./format";
import type { PageMountain, PagePark } from "./pageMountain";
import { parkSlug } from "./peakPaths";
import { SNOW_COMING_DAYS } from "./settings";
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
    SECTION.FORECASTERS,
    SECTION.REPORTS,
    SECTION.MORE,
  ],
  [MODE.CLIMBING]: [
    SECTION.MOUNTAIN,
    SECTION.FORECASTERS,
    SECTION.REPORTS,
    SECTION.PARKS,
    SECTION.MORE,
  ],
};

// The season's order on one mountain's page: a page with no snow depth to
// chart (a base with no number and no SNOTEL station, Shasta's) has no snow
// depth section.
export function sectionOrder(mode: Mode, hasSnowDepth: boolean): readonly Section[] {
  const order = SECTION_ORDER[mode];
  return hasSnowDepth ? order : order.filter((section) => section !== SECTION.SNOW_DEPTH);
}

export interface SectionNames {
  title: string;
  tab: string;
}
export const SECTION_NAMES: Record<Section, SectionNames> = {
  [SECTION.MOUNTAIN]: { title: "Weather on the mountain", tab: "Mountain" },
  [SECTION.SEVEN_DAY]: { title: "7-day forecast", tab: "7-day" },
  [SECTION.SNOW_DEPTH]: { title: "Snow depth this season", tab: "Depth" },
  [SECTION.FORECASTERS]: { title: "What forecasters say", tab: "Forecasters" },
  [SECTION.REPORTS]: { title: "Latest reports", tab: "Reports" },
  [SECTION.PARKS]: { title: "The sno-parks", tab: "Sno-parks" },
  [SECTION.MORE]: { title: "More about this page", tab: "About" },
};

export const sectionAnchor = (section: Section): string => `sec-${section}`;

const CLIMBING_HASH = `#${MODE.CLIMBING}`;

// "#climbing" opens the climbing-season view, on a mountain that has one.
export function readHash(hash: string, mountain: PageMountain): Mode {
  return hash === CLIMBING_HASH && mountain.seasonal !== null ? MODE.CLIMBING : MODE.WINTER;
}

// The old page's "#lone-butte" now means Lone Butte's own page: a fragment
// naming a sno-park's slug is that sno-park's page, if it has one.
export function parkForHash(mountain: PageMountain, hash: string): PagePark | null {
  return (
    mountain.parks.find((park) => park.path !== null && hash === `#${parkSlug(park.name)}`) ?? null
  );
}

export function hashForMode(mode: Mode): string {
  return mode === MODE.CLIMBING ? CLIMBING_HASH : "";
}

// A readout with no number at all (a base with no station close enough): the
// header keeps the number's room, so the two readouts' notes line up.
export const NO_FIGURE = "";
// What holds that room, unseen and unread.
export const FIGURE_ROOM = "0";

export interface Readout {
  name: string;
  big: string;
  unit: string | null;
  note: string;
  isLoud: boolean;
}

export interface ParkReadoutInput {
  shortName: string;
  now: number | null;
  verdict: Verdict;
}

export function parkReadout(park: ParkReadoutInput): Readout {
  return {
    name: park.shortName,
    big: formatInches(park.now),
    unit: "in",
    note: VERDICT_SHORT[park.verdict],
    isLoud: false,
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
  };
}

// Both readouts share one size, set by the longer of the two.
export function isHugeReadout(readouts: readonly Readout[]): boolean {
  return readouts.every((readout) => readout.big.length <= 2);
}
