// What the snow depth chart shows: the picked sno-park's estimate, or one
// SNOTEL station's measured depth, as on the old page's "Show" picker. The
// estimate's readout also lists what its stations measured that day.

import type { ClimoData, DatedValue, EstimatePart } from "./dataShapes";
import { formatNumber, shortParkName } from "./format";
import type { SeasonChartInput } from "./seasonLayout";
import type { ParkKey, StationKey } from "./settings";
import { PARK_STATIONS, SNO_PARK_SUFFIX, STATION_ORDER } from "./settings";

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
  station: StationKey | null;
  // "Marble Mountain Sno-Park" or "June Lake SNOTEL".
  title: string;
  elev: number;
  chart: SeasonChartInput;
  // The stations behind the estimate; none for a station's own chart.
  stations: StationDepths[];
}

export function seasonSource(
  page: { estimate: EstimatePart; climo: ClimoData },
  park: ParkKey,
  station: StationKey | null,
): SeasonSource {
  if (station === null) {
    const estimate = page.estimate.parks[park];
    return {
      kind: DEPTH_KIND.ESTIMATE,
      station,
      title: estimate.name,
      elev: estimate.elev,
      chart: {
        name: estimate.name,
        series: estimate.series,
        projection: estimate.projection,
        projectionRange: estimate.projection_range,
        climo: page.climo.parks[park],
        hasThinLine: true,
        reported: estimate.reported_depths ?? [],
      },
      stations: PARK_STATIONS[park].map((key) => ({
        name: page.estimate.stations[key].name,
        series: page.estimate.stations[key].series,
      })),
    };
  }
  const measured = page.estimate.stations[station];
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
      reported: [],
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

export function estimateOption(data: EstimatePart, park: ParkKey): SourceOption {
  const estimate = data.parks[park];
  return {
    value: ESTIMATE_OPTION,
    label: `${shortParkName(estimate.name, SNO_PARK_SUFFIX)}, ${formatNumber(estimate.elev)} ft`,
  };
}

export function stationOptions(data: EstimatePart): SourceOption[] {
  return STATION_ORDER.map((key) => ({
    value: key,
    label: `${data.stations[key].name}, ${formatNumber(data.stations[key].elev)} ft`,
  }));
}

// The picker's value back to a station, or null for the estimate.
export function stationFromOption(value: string): StationKey | null {
  if (value === ESTIMATE_OPTION) return null;
  const station = STATION_ORDER.find((key) => key === value);
  if (station === undefined) throw new Error(`The depth picker has no station "${value}"`);
  return station;
}
