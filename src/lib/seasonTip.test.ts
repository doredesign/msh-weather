import { describe, expect, it } from "vitest";

import type { PageData } from "./dataShapes";
import { seasonLines } from "./seasonLayout";
import {
  DEPTH_KIND,
  ESTIMATE_OPTION,
  estimateOption,
  seasonSource,
  stationFromOption,
  stationOptions,
} from "./seasonSource";
import { depthOn, seasonTip } from "./seasonTip";
import { park, station } from "./testing/fixtures";
import { MARBLE, MSH_PARK as PARK, MSH_STATION as STATION, ST_HELENS } from "./testing/mountains";

// St. Helens' stations in the order its page lists them (the old page's order).
const STATION_ORDER = [
  STATION.PEPPER_CREEK,
  STATION.JUNE_LAKE,
  STATION.SPENCER_MEADOW,
  STATION.SHEEP_CANYON,
  STATION.SURPRISE_LAKES,
  STATION.SWIFT_CREEK,
];

const climo = {
  seasons: {
    "2008-09": [
      [30, 10],
      [31, 12],
      [32, 14],
    ] as [number, number][],
  },
};

function page(): Pick<PageData, "data" | "climo"> {
  const stations = Object.fromEntries(
    STATION_ORDER.map((key) => [key, station({ name: `Station ${key}` })]),
  ) as PageData["data"]["stations"];
  stations[STATION.JUNE_LAKE] = station();
  return {
    data: {
      generated_utc: "2026-12-02T23:00:00Z",
      stations,
      parks: { [PARK.MARBLE]: park(), [PARK.LONE_BUTTE]: park({ name: "Lone Butte Sno-Park" }) },
      notes: { checked_utc: "2026-12-02T23:00:00Z" },
    },
    climo: {
      parks: {
        [PARK.MARBLE]: { ...climo, calibration: [], fit_mae: 8 },
        [PARK.LONE_BUTTE]: { ...climo, calibration: [], fit_mae: 6 },
      },
      stations: { [STATION.JUNE_LAKE]: climo },
    },
  };
}

// The old page's picker: the sno-park's estimate, or one station's measured depth.
describe("the snow depth chart's source", () => {
  it("shows the picked sno-park's estimate, with its stations for the readout", () => {
    const source = seasonSource(page(), MARBLE, null);
    expect(source.kind).toBe(DEPTH_KIND.ESTIMATE);
    expect(source.chart.hasThinLine).toBe(true);
    expect(source.stations.map((item) => item.name)).toEqual(["June Lake", "Station pc"]);
  });

  it("shows a station's own measured depth and past seasons, without the sno-park line", () => {
    const source = seasonSource(page(), MARBLE, STATION.JUNE_LAKE);
    expect(source).toMatchObject({ kind: DEPTH_KIND.MEASURED, title: "June Lake SNOTEL" });
    expect(source.chart.series.at(-1)).toEqual(["2026-12-02", 5]);
    expect(source.chart.climo).toBe(climo);
    expect(source.chart.hasThinLine).toBe(false);
    expect(source.stations).toEqual([]);
  });

  it("offers the sno-park first, then every station, and reads the choice back", () => {
    expect(estimateOption(page().data, MARBLE)).toEqual({
      value: ESTIMATE_OPTION,
      label: "Marble Mountain, 2,700 ft",
    });
    expect(stationOptions(page().data, ST_HELENS).map((option) => option.value)).toEqual(
      STATION_ORDER,
    );
    expect(stationFromOption(ST_HELENS, ESTIMATE_OPTION)).toBeNull();
    expect(stationFromOption(ST_HELENS, STATION.SURPRISE_LAKES)).toBe(STATION.SURPRISE_LAKES);
    expect(() => stationFromOption(ST_HELENS, "nowhere")).toThrow('no station "nowhere"');
  });
});

describe("the snow depth chart's readout", () => {
  const source = seasonSource(page(), MARBLE, null);
  const lines = seasonLines(source.chart);

  it("reads a past day's estimate, past seasons, and what the stations measured", () => {
    expect(seasonTip(lines, "2026-12-01", source.kind, source.stations)).toEqual({
      title: "Tue, Dec 1",
      notes: [],
      rows: [
        { label: "Estimated", value: "2 in" },
        { label: "Past median", value: "12 in" },
        { label: "Middle half", value: "12 to 12 in" },
        { label: "June Lake SNOTEL", value: "3 in" },
        { label: "Station pc SNOTEL", value: "3 in" },
      ],
      table: null,
    });
  });

  it("reads a forecast day as projected, with the models' range", () => {
    const tip = seasonTip(lines, "2026-12-03", source.kind, source.stations);
    expect(tip.rows.slice(0, 2)).toEqual([
      { label: "Projected", value: "0 in" },
      { label: "Model range", value: "0 to <1 in" },
    ]);
  });

  it("calls a station's reading measured", () => {
    const measured = seasonSource(page(), MARBLE, STATION.JUNE_LAKE);
    const tip = seasonTip(seasonLines(measured.chart), "2026-12-02", measured.kind, []);
    expect(tip.rows[0]).toEqual({ label: "Measured", value: "5 in" });
  });

  it("puts the dot on the reading, then on the projection", () => {
    expect(depthOn(lines, "2026-12-02")).toBe(1.5);
    expect(depthOn(lines, "2026-12-03")).toBe(0);
    expect(depthOn(lines, "2027-01-01")).toBeNull();
  });
});
