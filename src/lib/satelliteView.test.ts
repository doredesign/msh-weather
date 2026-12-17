import { describe, expect, it } from "vitest";

import {
  copernicusNotice,
  satelliteCredit,
  satelliteDateLine,
  type SatellitePass,
  satelliteStaleNote,
  type SatelliteSummary,
  toSatelliteSummary,
} from "./satelliteView";
import { SATELLITE_FIELD, SATELLITE_IMAGE_FILE, SATELLITE_MAP_FILE } from "./settings";

// satellite.json as the pipeline wrote it on 2026-12-04.
const LIVE_FILE = {
  made_utc: "2026-12-04T06:14+00:00",
  image: SATELLITE_IMAGE_FILE,
  width: 1600,
  height: 302,
  days_back: 30,
  passes: [
    { date: "2026-12-02", share: 0.92 },
    { date: "2026-11-20", share: 0.009 },
    { date: "2026-11-05", share: 0.016 },
    { date: "2026-11-04", share: 0.044 },
  ],
  never_clear_share: 0.011,
};
// The same with the top-down photos plan 03 adds.
const LARGE_MAP = { image: SATELLITE_MAP_FILE.LARGE, width: 1920, height: 1920 };
const MAPS = [LARGE_MAP, { image: SATELLITE_MAP_FILE.SMALL, width: 960, height: 960 }];
const FILE_WITH_MAPS = { ...LIVE_FILE, maps: MAPS };

function summary(passes: SatellitePass[], neverClearShare = 0): SatelliteSummary {
  return {
    madeUtc: "2026-12-04T06:14+00:00",
    width: 1600,
    height: 302,
    daysBack: 30,
    passes,
    neverClearShare,
    maps: [],
  };
}

describe("reading satellite.json", () => {
  it("reads the pipeline's file", () => {
    const read = toSatelliteSummary(LIVE_FILE);
    expect(read.width).toBe(1600);
    expect(read.passes).toHaveLength(4);
    expect(read.neverClearShare).toBe(0.011);
  });

  it("refuses an image the Worker does not serve", () => {
    expect(() => toSatelliteSummary({ ...LIVE_FILE, image: "other.webp" })).toThrow(
      'Reading satellite.json: image: expected one of "satellite.webp", got "other.webp"',
    );
  });

  it("refuses a file with no passes", () => {
    expect(() => toSatelliteSummary({ ...LIVE_FILE, passes: [] })).toThrow(
      "Reading satellite.json: passes: expected at least 1, got []",
    );
  });

  it("refuses a share outside 0 to 1, and a pass with no date", () => {
    expect(() =>
      toSatelliteSummary({ ...LIVE_FILE, passes: [{ date: "2026-12-02", share: 92 }] }),
    ).toThrow("passes[0].share: expected at most 1, got 92");
    expect(() =>
      toSatelliteSummary({ ...LIVE_FILE, passes: [{ date: "soon", share: 0.5 }] }),
    ).toThrow("passes[0].date: expected the format");
  });

  it("reads the top-down photos' names and sizes", () => {
    expect(toSatelliteSummary(FILE_WITH_MAPS).maps).toEqual(MAPS);
  });

  // The bucket keeps a view published before plan 03 until the next refresh
  // replaces it; the still must keep showing, with no photos for the 3D view.
  it("reads a file from before the top-down photos as having none", () => {
    expect(toSatelliteSummary(LIVE_FILE).maps).toEqual([]);
  });

  it("refuses a top-down photo the Worker does not serve, or one with no size", () => {
    expect(() =>
      toSatelliteSummary({ ...LIVE_FILE, maps: [{ ...LARGE_MAP, image: "other.webp" }] }),
    ).toThrow(
      'maps[0].image: expected one of "satellite-map-1920.webp", "satellite-map-960.webp", got "other.webp"',
    );
    expect(() =>
      toSatelliteSummary({ ...LIVE_FILE, maps: [{ image: SATELLITE_MAP_FILE.SMALL }] }),
    ).toThrow("maps[0].width: missing");
    expect(() => toSatelliteSummary({ ...LIVE_FILE, maps: {} })).toThrow(
      "maps: expected array, got {}",
    );
  });

  it("refuses a missing number and something that is not an object", () => {
    const noWidth = Object.fromEntries(
      Object.entries(LIVE_FILE).filter(([field]) => field !== SATELLITE_FIELD.WIDTH),
    );
    expect(() => toSatelliteSummary(noWidth)).toThrow("width: missing");
    expect(() => toSatelliteSummary([])).toThrow("the file: expected object, got []");
  });
});

describe("the satellite view's date line", () => {
  it("names the one pass when the others add almost nothing", () => {
    const line = satelliteDateLine(
      summary([
        { date: "2026-12-02", share: 0.98 },
        { date: "2026-11-20", share: 0.01 },
      ]),
    );
    expect(line).toBe("From the satellite pass on Dec 2.");
  });

  it("says mostly one pass, and how far back the rest go", () => {
    expect(satelliteDateLine(toSatelliteSummary(LIVE_FILE))).toBe(
      "Mostly from the satellite pass on Dec 2. Each spot shows its latest clear view, so some date from Nov 4 to Nov 20.",
    );
  });

  it("names a single other pass by its date", () => {
    const line = satelliteDateLine(
      summary([
        { date: "2026-12-02", share: 0.8 },
        { date: "2026-11-28", share: 0.2 },
      ]),
    );
    expect(line).toBe(
      "Mostly from the satellite pass on Dec 2. Each spot shows its latest clear view, so some date from Nov 28.",
    );
  });

  it("gives the span when no pass covers most of the view", () => {
    const line = satelliteDateLine(
      summary([
        { date: "2026-12-02", share: 0.4 },
        { date: "2026-11-28", share: 0.35 },
        { date: "2026-11-10", share: 0.25 },
      ]),
    );
    expect(line).toBe(
      "Each spot shows its latest clear view, from satellite passes Nov 10 to Dec 2.",
    );
  });

  it("says where gray patches come from when they are big enough to notice", () => {
    const line = satelliteDateLine(summary([{ date: "2026-12-02", share: 0.9 }], 0.1));
    expect(line).toBe(
      "From the satellite pass on Dec 2. Gray patches had no clear view in the last 30 days.",
    );
  });
});

describe("the satellite view's credit", () => {
  it("carries the Copernicus wording with the year of the passes", () => {
    expect(satelliteCredit(toSatelliteSummary(LIVE_FILE))).toBe(
      "Contains modified Copernicus Sentinel data 2026. Terrain: U.S. Geological Survey 3DEP.",
    );
  });

  it("names both years when the passes cross New Year", () => {
    const credit = satelliteCredit(
      summary([
        { date: "2027-01-03", share: 0.7 },
        { date: "2026-12-20", share: 0.3 },
      ]),
    );
    expect(credit).toContain("Copernicus Sentinel data 2026 and 2027.");
  });
});

describe("the Copernicus notice alone, as the share image carries it", () => {
  it("names the year of the passes and leaves out the terrain", () => {
    expect(copernicusNotice(toSatelliteSummary(LIVE_FILE))).toBe(
      "Contains modified Copernicus Sentinel data 2026",
    );
  });
});

describe("the satellite view's note when it has not been updated", () => {
  const made = toSatelliteSummary(LIVE_FILE); // made 2026-12-04 06:14 UTC

  it("says nothing while the view is from the last day or so", () => {
    expect(satelliteStaleNote(made, new Date("2026-12-05T06:00Z"))).toBeNull();
  });

  it("says since when, and why, once no newer view has come for over a day", () => {
    expect(satelliteStaleNote(made, new Date("2026-12-06T06:00Z"))).toBe(
      "Not updated since Dec 3: newer satellite passes were too cloudy or could not be read, so recent snow may not show.",
    );
  });
});
