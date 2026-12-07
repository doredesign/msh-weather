// What the snow depth chart shows: the picked sno-park's estimate, or one
// SNOTEL station's measured depth, as on the old page's "Show" picker. The
// estimate's readout also lists what its stations measured that day.

import type { ClimoSeries, DatedValue, PageData, SiteData } from "./dataShapes";
import { keyed } from "./dataShapes";
import { formatNumber } from "./format";
import { SNOW_KIND } from "./mountainConfigShape";
import type { PageMountain, PagePark } from "./pageMountain";
import type { SeasonChartInput } from "./seasonLayout";

export const DEPTH_KIND = { ESTIMATE: "estimate", MEASURED: "measured" } as const;
export type DepthKind = (typeof DEPTH_KIND)[keyof typeof DEPTH_KIND];

// The chart key's name for the solid line.
export const DEPTH_LINE_LABEL: Record<DepthKind, string> = {
  [DEPTH_KIND.ESTIMATE]: "Estimated depth",
  [DEPTH_KIND.MEASURED]: "Measured depth",
};

export const SNOTEL_SUFFIX = " SNOTEL";

export interface StationDepths {
  name: string;
  series: readonly DatedValue[];
}

export interface SeasonSource {
  kind: DepthKind;
  station: string | null;
  // "Marble Mountain Sno-Park" or "June Lake SNOTEL".
  title: string;
  elev: number;
  chart: SeasonChartInput;
  // The stations behind the estimate; none for a station's own chart.
  stations: StationDepths[];
}

// The past seasons the base's own line is drawn against: its own (a fitted
// estimate's), else its station's (a measured base's).
function baseClimo(page: Pick<PageData, "climo">, park: PagePark): ClimoSeries | undefined {
  const own = page.climo.parks?.[park.key];
  if (own !== undefined || park.station === null) return own;
  return page.climo.stations[park.station];
}

export function seasonSource(
  page: Pick<PageData, "data" | "climo">,
  park: PagePark,
  station: string | null,
): SeasonSource {
  if (station === null) {
    const estimate = keyed(page.data.parks, park.key, "data.json parks");
    return {
      kind: park.kind === SNOW_KIND.MEASURED ? DEPTH_KIND.MEASURED : DEPTH_KIND.ESTIMATE,
      station,
      title: estimate.name,
      elev: estimate.elev,
      chart: {
        name: estimate.name,
        series: estimate.series,
        projection: estimate.projection,
        projectionRange: estimate.projection_range,
        climo: baseClimo(page, park),
        hasThinLine: true,
      },
      stations: park.estimateStations.map((key) => {
        const behind = keyed(page.data.stations, key, "data.json stations");
        return { name: behind.name, series: behind.series };
      }),
    };
  }
  const measured = keyed(page.data.stations, station, "data.json stations");
  const title = `${measured.name}${SNOTEL_SUFFIX}`;
  return {
    kind: DEPTH_KIND.MEASURED,
    station,
    title,
    elev: measured.elev,
    chart: {
      name: title,
      series: measured.series,
      projection: measured.projection,
      projectionRange: measured.projection_range,
      climo: page.climo.stations[station],
      hasThinLine: false,
    },
    stations: [],
  };
}

// The picker's value for the sno-park estimate; a station's value is its key.
export const ESTIMATE_OPTION = "";

export interface SourceOption {
  value: string;
  label: string;
}

export function estimateOption(data: SiteData, park: PagePark): SourceOption {
  const estimate = keyed(data.parks, park.key, "data.json parks");
  return {
    value: ESTIMATE_OPTION,
    label: `${park.shortName}, ${formatNumber(estimate.elev)} ft`,
  };
}

export function stationOptions(data: SiteData, mountain: PageMountain): SourceOption[] {
  return mountain.stations.map(({ key }) => {
    const station = keyed(data.stations, key, "data.json stations");
    return { value: key, label: `${station.name}, ${formatNumber(station.elev)} ft` };
  });
}

// The picker's value back to a station, or null for the estimate.
export function stationFromOption(mountain: PageMountain, value: string): string | null {
  if (value === ESTIMATE_OPTION) return null;
  const station = mountain.stations.find(({ key }) => key === value);
  if (station === undefined) throw new Error(`The depth picker has no station "${value}"`);
  return station.key;
}
