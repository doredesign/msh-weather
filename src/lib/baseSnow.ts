// A base's snow by its kind (plan 08, stage D; ADR-0018, Q-0015): a fitted
// estimate as Marble Mountain has, a station at the base ("measured"), the
// nearest station, or none. The nearest station is never shown as the base's
// depth: the page names it, says how far and how much higher or lower it is,
// and gives its depth as the station's own, with no verdict for the base.

import type { ParkData, SiteData, StationData } from "./dataShapes";
import { keyed } from "./dataShapes";
import { DASH, formatInches } from "./format";
import { SNOW_KIND } from "./mountainConfigShape";
import { nearestWords } from "./mountainWords";
import type { PageMountain, PagePark } from "./pageMountain";
import type { ParkReadoutInput, Readout } from "./seasonView";
import { parkReadout } from "./seasonView";
import { toVerdict } from "./verdict";

// A station's depth now: its latest hourly reading, else its last daily one.
export function stationDepthNow(station: StationData): number | null {
  return station.latest?.depth ?? station.series.at(-1)?.[1] ?? null;
}

// Does the base have a depth of its own, to chart and to give a verdict?
export function hasOwnDepth(park: PagePark): boolean {
  return park.kind === SNOW_KIND.ESTIMATE || park.kind === SNOW_KIND.MEASURED;
}

export function baseReadoutInput(park: PagePark, data: ParkData): ParkReadoutInput {
  return { shortName: park.shortName, now: data.now, verdict: toVerdict(data.verdict) };
}

export const NO_STATION_NOTE = "No station close enough";

// The winter view's first readout, and a sno-park page's.
export function baseReadout(park: PagePark, data: SiteData): Readout {
  if (park.nearest !== null) {
    const station = keyed(data.stations, park.nearest.key, "data.json stations");
    return {
      name: park.nearest.name,
      big: formatInches(stationDepthNow(station)),
      unit: "in",
      note: nearestWords(park.nearest),
      isLoud: false,
    };
  }
  if (!hasOwnDepth(park)) {
    return { name: park.shortName, big: DASH, unit: null, note: NO_STATION_NOTE, isLoud: false };
  }
  return parkReadout(baseReadoutInput(park, keyed(data.parks, park.key, "data.json parks")));
}

// The station the snow depth chart opens on: none (the base's own line) when
// the base has a depth of its own, else the nearest station, else the first.
export function openingDepthStation(mountain: PageMountain, park: PagePark): string | null {
  if (hasOwnDepth(park)) return null;
  const first = mountain.stations[0];
  if (park.nearest === null && first === undefined) {
    throw new Error(`${mountain.id} has no SNOTEL station to show`);
  }
  return park.nearest?.key ?? first?.key ?? null;
}

// The words before the snow depth chart's intro when it shows a station
// standing in for a base with no depth of its own.
export function standInLead(park: PagePark): string {
  if (park.nearest !== null) {
    return `No station at ${park.name}; the nearest is ${park.nearest.name}, ${nearestWords(park.nearest)}. `;
  }
  return park.kind === SNOW_KIND.NONE ? `No SNOTEL station is close enough to ${park.name}. ` : "";
}

export function measuredDepthIntro(
  park: ParkData,
  stationName: string,
  pastSeasons: number,
): string {
  return `Measured depth at ${park.name} now: ${formatInches(park.now)} in, from the ${stationName} SNOTEL station at the sno-park. The chart runs from October 1, with a rough projection through the 7-day forecast and what the same dates looked like in ${String(pastSeasons)} past seasons. To see another SNOTEL station, pick it under Show.`;
}
