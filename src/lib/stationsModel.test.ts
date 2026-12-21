import { describe, expect, it } from "vitest";

import type { EstimatePart } from "./dataShapes";
import { PARK, STATION } from "./settings";
import type { StationPartReadings } from "./stationReadings";
import type { StationsInput } from "./stationsModel";
import {
  defaultStation,
  listRows,
  marksOf,
  stationOf,
  stationsModel,
  stepFrom,
} from "./stationsModel";
import { park, station as estimateStation } from "./testing/fixtures";

function station(name: string, elev: number, depth: number | null): StationPartReadings {
  return {
    name,
    elev,
    triplet: `${name}:WA:SNTL`,
    daily: { depth: [null], water: [null], precip_total: [null], high: [null], low: [null] },
    hourly: {
      depth: [null, depth],
      water: [null, null],
      precip_total: [null, null],
      temp: [30, 31],
    },
  };
}

const PART: StationsInput = {
  daily_from: "2026-12-19",
  hourly_from_utc: "2026-12-20T15:00:00+00:00",
  stations: {
    [STATION.PEPPER_CREEK]: station("Pepper Creek", 2140, 9),
    [STATION.SWIFT_CREEK]: station("Swift Creek", 4440, 37),
    [STATION.JUNE_LAKE]: station("June Lake", 3440, null),
  },
};

const ESTIMATE: EstimatePart = {
  refreshed_utc: "2026-12-20T16:10:00Z",
  forecast_refreshed_utc: "2026-12-20T16:00:00Z",
  stations: {
    [STATION.JUNE_LAKE]: estimateStation(),
    [STATION.PEPPER_CREEK]: estimateStation(),
    [STATION.SWIFT_CREEK]: estimateStation(),
    [STATION.SPENCER_MEADOW]: estimateStation(),
    [STATION.SURPRISE_LAKES]: estimateStation(),
    [STATION.SHEEP_CANYON]: estimateStation(),
  },
  parks: {
    [PARK.MARBLE]: park({ now: 8.8, err: 8, elev: 2700 }),
    [PARK.LONE_BUTTE]: park({ name: "Lone Butte Sno-Park", now: null, err: null, elev: 3160 }),
  },
};

describe("stationsModel", () => {
  const model = stationsModel(PART, ESTIMATE);

  it("lists the stations highest first, read as of the newest hour", () => {
    expect(model.stations.map((entry) => entry.name)).toEqual([
      "Swift Creek",
      "June Lake",
      "Pepper Creek",
    ]);
    expect(new Date(model.asOf).toISOString()).toBe("2026-12-20T16:00:00.000Z");
    expect(stationOf(model, STATION.SWIFT_CREEK).series.now.depth).toBe(37);
  });

  it("keeps a sno-park only while it has an estimate, and none without the estimate part", () => {
    expect(model.parks.map((entry) => [entry.key, entry.estimate, entry.giveOrTake])).toEqual([
      [PARK.MARBLE, 8.8, 8],
    ]);
    expect(stationsModel(PART, null).parks).toEqual([]);
  });

  it("opens on the sno-park's own first station the part holds, else the highest", () => {
    expect(defaultStation(model, PARK.MARBLE)).toBe(STATION.JUNE_LAKE);
    // Lone Butte's first two stations are not in this part; Pepper Creek is its third.
    expect(defaultStation(model, PARK.LONE_BUTTE)).toBe(STATION.PEPPER_CREEK);
  });

  it("steps up and down the list and stops at its ends", () => {
    expect(stepFrom(model, STATION.JUNE_LAKE, -1)).toBe(STATION.SWIFT_CREEK);
    expect(stepFrom(model, STATION.JUNE_LAKE, 1)).toBe(STATION.PEPPER_CREEK);
    expect(stepFrom(model, STATION.SWIFT_CREEK, -1)).toBeNull();
    expect(stepFrom(model, STATION.PEPPER_CREEK, 1)).toBeNull();
  });

  it("puts the sno-parks among the stations by elevation in the list", () => {
    expect(listRows(model).map((row) => (row.station ?? row.park).name)).toEqual([
      "Swift Creek",
      "June Lake",
      "Marble Mountain Sno-Park",
      "Pepper Creek",
    ]);
  });

  it("hands the drawings each station's depth and what it says to a screen reader", () => {
    const marks = marksOf(model, 400, STATION.SWIFT_CREEK);
    expect(marks.stations[0]).toMatchObject({
      key: STATION.SWIFT_CREEK,
      depth: 37,
      label: "Swift Creek, 4,440 ft, 37 in",
    });
    expect(marks.stations[1]).toMatchObject({
      depth: null,
      label: "June Lake, 3,440 ft, no reading",
    });
    expect(marks.parks).toHaveLength(1);
  });

  it("fails loudly for a station the part does not hold", () => {
    expect(() => stationOf(model, STATION.SHEEP_CANYON)).toThrow(/the stations part has no "sc"/);
  });
});
