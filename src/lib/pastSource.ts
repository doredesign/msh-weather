// What "This date in past seasons" and the calibration chart are about (plan
// 08, stage D): the base's own depth, or, for a base with none (ADR-0018),
// the station standing in for it, named as the station.

import { hasOwnDepth, openingDepthStation, stationDepthNow } from "./baseSnow";
import { pastSeasonValues, seasonDayIndex } from "./climo";
import type { CalibrationPoint, ClimoSeries, DatedValue, PageData } from "./dataShapes";
import { keyed, lastOf } from "./dataShapes";
import { DATE_STYLE, formatDate } from "./format";
import { SNOW_KIND } from "./mountainConfigShape";
import type { PageMountain, PagePark } from "./pageMountain";
import { ESTIMATED_PAST_LEAD, MEASURED_PAST_LEAD } from "./pageText";

export interface PastSource {
  climo: ClimoSeries;
  series: readonly DatedValue[];
  now: number | null;
  // Where the depths are: the sno-park's short name, or the station's name.
  place: string;
  // How the past seasons' sentence starts (pageText.ts, pastIntro).
  lead: string;
}

function ownPastSource(page: PageData, park: PagePark): PastSource {
  const data = keyed(page.data.parks, park.key, "data.json parks");
  const climo =
    page.climo.parks?.[park.key] ??
    (park.station === null ? undefined : page.climo.stations[park.station]);
  if (climo === undefined) throw new Error(`Reading climo.json: no past seasons for ${park.key}`);
  const lead = park.kind === SNOW_KIND.MEASURED ? MEASURED_PAST_LEAD : ESTIMATED_PAST_LEAD;
  return { climo, series: data.series, now: data.now, place: park.shortName, lead };
}

export function pastSourceOf(page: PageData, mountain: PageMountain, park: PagePark): PastSource {
  const standIn = openingDepthStation(mountain, park);
  if (hasOwnDepth(park)) return ownPastSource(page, park);
  if (standIn === null) throw new Error(`${mountain.id}: no snow depth to show past seasons of`);
  const station = keyed(page.data.stations, standIn, "data.json stations");
  const climo = page.climo.stations[standIn];
  if (climo === undefined) throw new Error(`Reading climo.json: no past seasons for ${standIn}`);
  return {
    climo,
    series: station.series,
    now: stationDepthNow(station),
    place: station.name,
    lead: `${MEASURED_PAST_LEAD} at ${station.name}`,
  };
}

// A fitted estimate's calibration against the reports; null for any other base.
export function calibrationOf(page: PageData, park: PagePark): CalibrationPoint[] | null {
  if (park.kind !== SNOW_KIND.ESTIMATE) return null;
  const climo = page.climo.parks?.[park.key];
  if (climo === undefined) throw new Error(`Reading climo.json: no calibration for ${park.key}`);
  return climo.calibration;
}

// The past seasons' depths around the source's latest reading, and that date.
export function pastValues(source: PastSource): {
  date: string;
  values: ReturnType<typeof pastSeasonValues>;
} {
  const today = lastOf(source.series, "snow depth reading")[0];
  const values = pastSeasonValues(source.climo, Math.max(0, seasonDayIndex(today)));
  return { date: formatDate(today, DATE_STYLE.SHORT), values };
}
