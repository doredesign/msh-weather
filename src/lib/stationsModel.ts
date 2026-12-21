// "Snow at the stations" (plan 14) as one value the views draw from: every
// SNOTEL station in the stations part with its lines and numbers, highest
// first, and the sno-parks with their estimates, placed on the shared ground.

import type { EstimatePart } from "./dataShapes";
import type { ParkKey } from "./settings";
import { PARK_KEYS, PARK_STATIONS } from "./settings";
import type { MarksInput } from "./stationMarks";
import type { StationPartReadings, StationPartTimes, StationSeries } from "./stationReadings";
import { readingsAsOf, stationSeries } from "./stationReadings";
import type { GroundPlace } from "./stationsGround";
import { placeOf } from "./stationsGround";
import { stationLabel } from "./stationText";

// The stations part, as far as this section reads it (contractStations.ts).
export interface StationsInput extends StationPartTimes {
  stations: Readonly<Record<string, StationPartReadings>>;
}

export interface StationEntry {
  key: string;
  name: string;
  elevFt: number;
  triplet: string;
  place: GroundPlace;
  series: StationSeries;
}

export interface ParkEntry {
  key: ParkKey;
  name: string;
  elevFt: number;
  place: GroundPlace;
  estimate: number;
  giveOrTake: number | null;
}

export interface StationsModel {
  // The newest hour any station sent a reading for.
  asOf: number;
  firstDay: string;
  // Highest first.
  stations: StationEntry[];
  // Empty when the estimate could not be read, or a sno-park has no estimate now.
  parks: ParkEntry[];
}

function parkEntries(estimate: EstimatePart | null): ParkEntry[] {
  if (estimate === null) return [];
  return PARK_KEYS.flatMap((key) => {
    const park = estimate.parks[key];
    if (park.now === null) return [];
    return [
      {
        key,
        name: park.name,
        elevFt: park.elev,
        place: placeOf(key),
        estimate: park.now,
        giveOrTake: park.err,
      },
    ];
  });
}

export function stationsModel(part: StationsInput, estimate: EstimatePart | null): StationsModel {
  const readings = Object.values(part.stations);
  const asOf = readingsAsOf(part, readings);
  const stations = Object.entries(part.stations)
    .map(([key, station]) => ({
      key,
      name: station.name,
      elevFt: station.elev,
      triplet: station.triplet,
      place: placeOf(key),
      series: stationSeries(station, part, asOf),
    }))
    .sort((first, second) => second.elevFt - first.elevFt);
  return { asOf, firstDay: part.daily_from, stations, parks: parkEntries(estimate) };
}

export function stationOf(model: StationsModel, key: string): StationEntry {
  const station = model.stations.find((entry) => entry.key === key);
  if (station === undefined) {
    throw new Error(`Picking a station: the stations part has no "${key}"`);
  }
  return station;
}

// The station a page opens on: the first of its sno-park's own stations that
// the part holds, or else the highest.
export function defaultStation(model: StationsModel, park: ParkKey): string {
  const own = PARK_STATIONS[park].find((key) => model.stations.some((entry) => entry.key === key));
  const first = own ?? model.stations[0]?.key;
  if (first === undefined)
    throw new Error("Opening the stations section: the stations part is empty");
  return first;
}

// The next station up (-1) or down (+1) the list, or null at its end.
export function stepFrom(model: StationsModel, key: string, steps: -1 | 1): string | null {
  const index = model.stations.findIndex((entry) => entry.key === key);
  return model.stations[index + steps]?.key ?? null;
}

// What the map and the profile draw.
export function marksOf(model: StationsModel, width: number, selected: string): MarksInput {
  return {
    width,
    selected,
    stations: model.stations.map((entry) => ({
      key: entry.key,
      place: entry.place,
      elevFt: entry.elevFt,
      depth: entry.series.now.depth,
      isDepthOld: entry.series.now.isDepthOld,
      label: stationLabel(entry.name, entry.elevFt, entry.series.now),
    })),
    parks: model.parks,
  };
}

// The list's rows: stations and sno-parks together, highest first.
export type ListRow = { station: StationEntry; park: null } | { station: null; park: ParkEntry };

export function listRows(model: StationsModel): ListRow[] {
  const rows: ListRow[] = [
    ...model.stations.map((station): ListRow => ({ station, park: null })),
    ...model.parks.map((park): ListRow => ({ station: null, park })),
  ];
  const heightOf = (row: ListRow): number => (row.station ?? row.park).elevFt;
  return rows.sort((first, second) => heightOf(second) - heightOf(first));
}
