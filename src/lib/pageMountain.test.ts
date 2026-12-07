import { describe, expect, it } from "vitest";

import { baseReadout, NO_STATION_NOTE, openingDepthStation, standInLead } from "./baseSnow";
import type { SiteData } from "./dataShapes";
import { SNOW_KIND } from "./mountainConfigShape";
import {
  coarseModelText,
  ecmwfTail,
  forecastLevelsText,
  nearestWords,
  nwacWeatherLine,
  nwsOfficeName,
  parkPageDescription,
  parkPageTitle,
  profileCaption,
  roughDate,
  satelliteAlt,
  siteDescription,
  siteTitle,
} from "./mountainWords";
import type { PagePark } from "./pageMountain";
import { parkForHash } from "./seasonView";
import { park, station } from "./testing/fixtures";
import { HOOD, LONE_BUTTE, MARBLE, ST_HELENS, TIMBERLINE } from "./testing/mountains";

// Plan 08, stage D: the words that were St. Helens' constants in settings.ts
// are worked out from its config, and must come out exactly as they were.
describe("St. Helens' words, from its config", () => {
  it("gives the page's title, description and the views' words as before", () => {
    expect(siteTitle(ST_HELENS)).toBe("Mount St. Helens snow and weather");
    expect(siteDescription(ST_HELENS)).toBe(
      "Snow at Marble Mountain Sno-Park and weather on Mount St. Helens, refreshed twice a day.",
    );
    expect(satelliteAlt(ST_HELENS)).toBe(
      "Mount St. Helens from the south-southeast, as the latest clear satellite passes show it",
    );
    expect(profileCaption(ST_HELENS)).toBe(
      "Mount St. Helens from the south-southeast, from USGS elevation data in true proportion, with each forecast level where it is on the mountain. Tap a level to see its forecast.",
    );
    expect(ecmwfTail(ST_HELENS)).toContain(
      "Subset to the Mount St. Helens area and turned into charts.",
    );
    expect(nwacWeatherLine(ST_HELENS)).toBe(
      "Their mountain weather forecast has a line for Mount St. Helens, with snow levels and ridge winds.",
    );
    expect(nwsOfficeName("PQR")).toBe("Portland");
    expect(() => nwsOfficeName("SEW")).toThrow("No name for the NWS office SEW");
  });

  it("gives Lone Butte's page its title and description as before", () => {
    expect(parkPageTitle(LONE_BUTTE)).toBe("Lone Butte Sno-Park snow");
    expect(parkPageDescription(LONE_BUTTE)).toBe(
      "Estimated snow depth and the 7-day forecast at Lone Butte Sno-Park, refreshed twice a day.",
    );
    expect(LONE_BUTTE.path).toBe("peak/mt-st-helens/lone-butte/");
    expect(MARBLE.path).toBeNull();
  });

  it("says what each station is used for, as the old page did", () => {
    expect(Object.fromEntries(ST_HELENS.stations.map((row) => [row.key, row.use]))).toEqual({
      jl: "Marble Mountain",
      pc: "Both sno-parks",
      sm: "Lone Butte",
      sl: "Lone Butte",
      sw: "Context",
      sc: "Context, west side",
    });
    expect(MARBLE.estimateStations).toEqual(["jl", "pc"]);
    expect(LONE_BUTTE.estimateStations).toEqual(["sm", "sl", "pc"]);
  });

  it("words the forecast's levels and the Bivouac's season as before", () => {
    expect(forecastLevelsText(ST_HELENS)).toBe(
      "the summit (8,363 ft), mid-mountain (6,000 ft), the base (Marble Mountain Sno-Park at 2,700 ft from mid-December to mid-May, Climbers Bivouac at 3,700 ft the rest of the year) and each sno-park",
    );
    expect(coarseModelText(3300)).toBe(
      " Coarse models smooth the mountain down to roughly 3,300 ft, so they tend to under-forecast snow near the summit.",
    );
    expect(coarseModelText(null)).toBe("");
    expect([roughDate({ month: 1, day: 3 }), roughDate({ month: 4, day: 28 })]).toEqual([
      "early January",
      "late April",
    ]);
  });

  it("sends the old #lone-butte link to Lone Butte's page, and nothing else", () => {
    expect(parkForHash(ST_HELENS, "#lone-butte")).toBe(LONE_BUTTE);
    expect(parkForHash(ST_HELENS, "#marble-mountain")).toBeNull();
    expect(parkForHash(ST_HELENS, "#climbing")).toBeNull();
  });
});

function hoodData(depth: number | null): SiteData {
  return {
    generated_utc: "2026-12-07T20:00:00Z",
    stations: {
      "mt-hood-test-site": station({
        name: "Mt Hood Test Site",
        series: [["2026-12-07", 30]],
        latest: { depth, time_utc: "2026-12-07T19:00:00Z" },
      }),
    },
    parks: {
      timberline: park({
        name: "Timberline Sno-Park",
        now: null,
        err: null,
        method: null,
        verdict: "unknown",
        series: [],
      }),
    },
    notes: { checked_utc: "2026-12-07T20:00:00Z" },
  };
}

// ADR-0018: a base shown from the nearest station names the station, says
// how far and how much higher or lower it is, and never calls its depth the base's.
describe("Mount Hood, a base shown from the nearest station", () => {
  it("has one base all year and no climbing season view", () => {
    expect(HOOD.seasonal).toBeNull();
    expect(HOOD.baseLevels).toEqual(["timberline"]);
    expect(HOOD.access).toBeNull();
    expect(HOOD.viewFrom).toBe("south-southwest");
    expect(TIMBERLINE.kind).toBe(SNOW_KIND.NEAREST_STATION);
  });

  it("says how far the station is and how much lower", () => {
    expect(TIMBERLINE.nearest).toMatchObject({ key: "mt-hood-test-site", heightFt: -559 });
    expect(nearestWords(TIMBERLINE.nearest ?? { key: "", name: "", miles: 0, heightFt: 0 })).toBe(
      "0.7 mi away, 559 ft lower",
    );
    expect(nearestWords({ key: "x", name: "X", miles: 12.4, heightFt: 740 })).toBe(
      "12 mi away, 740 ft higher",
    );
  });

  it("shows the station's own depth under the station's name, with no verdict", () => {
    expect(baseReadout(TIMBERLINE, hoodData(31))).toEqual({
      name: "Mt Hood Test Site",
      big: "31",
      unit: "in",
      note: "0.7 mi away, 559 ft lower",
      isLoud: false,
    });
  });

  it("shows no number for a base with no station close enough", () => {
    const none: PagePark = { ...TIMBERLINE, kind: SNOW_KIND.NONE, station: null, nearest: null };
    expect(baseReadout(none, hoodData(31))).toMatchObject({
      name: "Timberline",
      unit: null,
      note: NO_STATION_NOTE,
    });
    expect(standInLead(none)).toBe("No SNOTEL station is close enough to Timberline Sno-Park. ");
  });

  it("opens the snow depth chart on the nearest station, and says it stands in", () => {
    expect(openingDepthStation(HOOD, TIMBERLINE)).toBe("mt-hood-test-site");
    expect(openingDepthStation(ST_HELENS, MARBLE)).toBeNull();
    expect(standInLead(TIMBERLINE)).toBe(
      "No station at Timberline Sno-Park; the nearest is Mt Hood Test Site, 0.7 mi away, 559 ft lower. ",
    );
  });

  it("words its title, levels and stations from its config", () => {
    expect(siteTitle(HOOD)).toBe("Mount Hood snow and weather");
    expect(siteDescription(HOOD)).toBe(
      "Snow at Timberline Sno-Park and weather on Mount Hood, refreshed twice a day.",
    );
    expect(forecastLevelsText(HOOD)).toBe(
      "the summit (11,235 ft), mid-mountain (8,540 ft), the base (Timberline Lodge at 5,939 ft) and each sno-park",
    );
    expect(HOOD.stations.map((row) => [row.key, row.use])).toEqual([
      ["mt-hood-test-site", "Nearest to Timberline"],
      ["mud-ridge", "Context"],
      ["fifteenmile", "Context, east side"],
      ["red-hill", "Context, north side"],
      ["blazed-alder", "Context, west-northwest side"],
    ]);
  });
});
