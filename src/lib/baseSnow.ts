// A base's snow by its kind (plan 08, stage D; ADR-0018, Q-0015): a fitted
// estimate as Marble Mountain has, a station at the base ("measured"), the
// nearest station, or none. The nearest station is never shown as the base's
// depth: the page names it, says how far and how much higher or lower it is,
// and gives its depth as the station's own, with no verdict for the base.

import type { ParkData, SiteData, StationData } from "./dataShapes";
import { keyed } from "./dataShapes";
import { baseNoun, formatInches } from "./format";
import { SNOW_KIND } from "./mountainConfigShape";
import { nearestWords } from "./mountainWords";
import type { PageMountain, PagePark } from "./pageMountain";
import type { ParkReadoutInput, Readout } from "./seasonView";
import { NO_FIGURE, parkReadout } from "./seasonView";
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

export const NO_STATION_NOTE = "No snow station close enough";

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
    return {
      name: park.shortName,
      big: NO_FIGURE,
      unit: null,
      note: NO_STATION_NOTE,
      isLoud: false,
    };
  }
  return parkReadout(baseReadoutInput(park, keyed(data.parks, park.key, "data.json parks")));
}

// Is there any snow depth to chart: the base's own, or a SNOTEL station's?
// Mount Shasta's Bunny Flat has neither, so its page has no snow depth section.
export function hasSnowDepth(mountain: PageMountain, park: PagePark): boolean {
  return hasOwnDepth(park) || mountain.stations.length > 0;
}

// The station the snow depth chart opens on: none (the base's own line) when
// the base has a depth of its own, else the nearest station, else the first.
// Null too when there is nothing to chart (hasSnowDepth).
export function openingDepthStation(mountain: PageMountain, park: PagePark): string | null {
  if (hasOwnDepth(park)) return null;
  return park.nearest?.key ?? mountain.stations[0]?.key ?? null;
}

// The words before the snow depth chart's intro when it shows a station
// standing in for a base with no depth of its own.
export function standInLead(park: PagePark): string {
  if (park.nearest !== null) {
    return `No station at ${park.name}; the nearest is ${park.nearest.name}, ${nearestWords(park.nearest)}. `;
  }
  return park.kind === SNOW_KIND.NONE ? `No SNOTEL station is close enough to ${park.name}. ` : "";
}

// The Show picker's group for the base's own line: "Sno-park estimate", or
// a measured base's, named for what the base is ("Base, measured" at Paradise).
export function ownDepthLabel(park: PagePark): string {
  if (park.kind !== SNOW_KIND.MEASURED) return "Sno-park estimate";
  const noun = baseNoun(park.name);
  return `${noun.charAt(0).toUpperCase()}${noun.slice(1)}, measured`;
}

// "Measured depth at Paradise now: 40 in, from Paradise SNOTEL, the station at Paradise."
export function measuredDepthIntro(
  park: PagePark,
  data: ParkData,
  stationName: string,
  pastSeasons: number,
): string {
  return `Measured depth at ${park.name} now: ${formatInches(data.now)} in, from ${stationName} SNOTEL, the station at ${park.shortName}. The chart runs from October 1, with a rough projection through the 7-day forecast and what the same dates looked like in ${String(pastSeasons)} past seasons. To see another SNOTEL station, pick it under Show.`;
}
