import { describe, expect, it } from "vitest";

import type { ClimoData, EstimatePart } from "./dataShapes";
import { REPORT_SOURCE } from "./reportSettings";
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
import { PARK, STATION, STATION_ORDER } from "./settings";
import { park, station } from "./testing/fixtures";

const climo = {
  seasons: {
    "2008-09": [
      [30, 10],
      [31, 12],
      [32, 14],
    ] as [number, number][],
  },
};

function page(): { estimate: EstimatePart; climo: ClimoData } {
  const stations = Object.fromEntries(
    STATION_ORDER.map((key) => [key, station({ name: `Station ${key}` })]),
  ) as EstimatePart["stations"];
  stations[STATION.JUNE_LAKE] = station();
  return {
    estimate: {
      refreshed_utc: "2026-12-02T23:00:00Z",
      forecast_refreshed_utc: "2026-12-02T22:59:50Z",
      stations,
      parks: { [PARK.MARBLE]: park(), [PARK.LONE_BUTTE]: park({ name: "Lone Butte Sno-Park" }) },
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
    const source = seasonSource(page(), PARK.MARBLE, null);
    expect(source.kind).toBe(DEPTH_KIND.ESTIMATE);
    expect(source.chart.hasThinLine).toBe(true);
    expect(source.chart.reported).toEqual([]);
    expect(source.stations.map((item) => item.name)).toEqual(["June Lake", "Station pc"]);
  });

  it("shows a station's own measured depth and past seasons, without the sno-park line", () => {
    const source = seasonSource(page(), PARK.MARBLE, STATION.JUNE_LAKE);
    expect(source).toMatchObject({ kind: DEPTH_KIND.MEASURED, title: "June Lake SNOTEL" });
    expect(source.chart.series.at(-1)).toEqual(["2026-12-02", 5]);
    expect(source.chart.climo).toBe(climo);
    expect(source.chart.hasThinLine).toBe(false);
    expect(source.chart.reported).toEqual([]);
    expect(source.stations).toEqual([]);
  });

  it("carries the sno-park's reported depths to its chart, never to a station's", () => {
    const reported = [{ source: REPORT_SOURCE.FOREST_SERVICE, date: "2026-12-01", depth_in: 8 }];
    const withReports = page();
    withReports.estimate.parks[PARK.MARBLE] = park({ reported_depths: reported });
    expect(seasonSource(withReports, PARK.MARBLE, null).chart.reported).toEqual(reported);
    expect(seasonSource(withReports, PARK.MARBLE, STATION.JUNE_LAKE).chart.reported).toEqual([]);
  });

  it("offers the sno-park first, then every station, and reads the choice back", () => {
    expect(estimateOption(page().estimate, PARK.MARBLE)).toEqual({
      value: ESTIMATE_OPTION,
      label: "Marble Mountain, 2,700 ft",
    });
    expect(stationOptions(page().estimate).map((option) => option.value)).toEqual(STATION_ORDER);
    expect(stationFromOption(ESTIMATE_OPTION)).toBeNull();
    expect(stationFromOption(STATION.SURPRISE_LAKES)).toBe(STATION.SURPRISE_LAKES);
    expect(() => stationFromOption("nowhere")).toThrow('no station "nowhere"');
  });
});

describe("the snow depth chart's readout", () => {
  const source = seasonSource(page(), PARK.MARBLE, null);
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
    const measured = seasonSource(page(), PARK.MARBLE, STATION.JUNE_LAKE);
    const tip = seasonTip(seasonLines(measured.chart), "2026-12-02", measured.kind, []);
    expect(tip.rows[0]).toEqual({ label: "Measured", value: "5 in" });
  });

  it("lists a depth reported that day under the estimate, by source", () => {
    const reported = [
      { source: REPORT_SOURCE.FOREST_SERVICE, date: "2026-12-01", depth_in: 8 },
      { source: REPORT_SOURCE.MSHI, date: "2026-12-01", depth_in: 12 },
    ];
    const withReports = seasonLines({ ...source.chart, reported });
    const tip = seasonTip(withReports, "2026-12-01", source.kind, source.stations);
    expect(tip.rows.slice(0, 3)).toEqual([
      { label: "Estimated", value: "2 in" },
      { label: "Forest Service report", value: "8 in" },
      { label: "Mount St. Helens Institute report", value: "12 in" },
    ]);
    expect(seasonTip(withReports, "2026-12-02", source.kind, source.stations).rows[1]).toEqual({
      label: "Past median",
      value: "12 in",
    });
  });

  it("puts the dot on the reading, then on the projection", () => {
    expect(depthOn(lines, "2026-12-02")).toBe(1.5);
    expect(depthOn(lines, "2026-12-03")).toBe(0);
    expect(depthOn(lines, "2027-01-01")).toBeNull();
  });
});
