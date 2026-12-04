// The season view: winter leads with the sno-parks, climbing season with
// Climbers Bivouac access and summit weather. The section order for each, the
// link fragment that picks one, and the header's two readouts.

import type { BivouacStatus } from "./bivouac";
import { formatInches, formatNumber, formatSnow } from "./format";
import type { NextDay } from "./mountain";
import { TRACE_IN } from "./mountain";
import type { ParkKey } from "./settings";
import { LONE_BUTTE_HASH, PARK } from "./settings";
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

export interface HashChoice {
  mode: Mode;
  park: ParkKey;
}

// "#climbing" opens the climbing-season view; the old page's "#lone-butte" picks Lone Butte.
export function readHash(hash: string): HashChoice {
  return {
    mode: hash === CLIMBING_HASH ? MODE.CLIMBING : MODE.WINTER,
    park: hash === `#${LONE_BUTTE_HASH}` ? PARK.LONE_BUTTE : PARK.MARBLE,
  };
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
}

export interface ParkReadoutInput {
  shortName: string;
  now: number | null;
  verdict: Verdict;
}

export function winterReadouts(parks: readonly ParkReadoutInput[]): Readout[] {
  return parks.map((park) => ({
    name: park.shortName,
    big: formatInches(park.now),
    unit: "in",
    note: VERDICT_SHORT[park.verdict],
    isLoud: false,
  }));
}

// Climbing season: the Bivouac while it is news, then the summit's next 24 hours.
export function climbingReadouts(summit: NextDay, bivouac: BivouacStatus | null): Readout[] {
  const wind: Readout = {
    name: "Summit wind",
    big: summit.wind === null ? "–" : String(summit.wind),
    unit: "mph",
    note: "Next 24 hours",
    isLoud: false,
  };
  if (bivouac?.isNews === true) {
    return [
      {
        name: "Climbers Bivouac",
        big: bivouac.isOpen ? "Open" : "Closed",
        unit: null,
        note: bivouac.since === null ? "Forest Service" : `Since ${bivouac.since}`,
        isLoud: true,
      },
      wind,
    ];
  }
  const snow =
    summit.snow >= TRACE_IN
      ? `${formatSnow(summit.snow)} in new snow up top`
      : "No new snow up top";
  const freezing =
    summit.freezing === null ? "–" : formatNumber(Math.round(summit.freezing / 100) * 100);
  return [wind, { name: "Freezing level", big: freezing, unit: "ft", note: snow, isLoud: false }];
}

// Both readouts share one size, set by the longer of the two.
export function isHugeReadout(readouts: readonly Readout[]): boolean {
  return readouts.every((readout) => readout.big.length <= 2);
}
