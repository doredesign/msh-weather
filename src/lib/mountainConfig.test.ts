import { describe, expect, it } from "vitest";

import stHelens from "../../mountains/mt-st-helens.json";
import type { EstimateConfig } from "./mountainConfig";
import {
  NOTE_FOR_FORECASTERS,
  SEASON,
  SNOW_KIND,
  SOURCE_KIND,
  toMountainConfig,
} from "./mountainConfig";

const FILE = "mt-st-helens.json";

// A fresh, changeable copy of the real config for each test.
function config(): Record<string, unknown> {
  const copy: Record<string, unknown> = structuredClone(stHelens);
  return copy;
}

function listIn(record: Record<string, unknown>, key: string): Record<string, unknown>[] {
  return record[key] as Record<string, unknown>[];
}

function itemIn(
  record: Record<string, unknown>,
  key: string,
  index: number,
): Record<string, unknown> {
  const item = listIn(record, key)[index];
  if (item === undefined) throw new Error(`No ${key}[${String(index)}] in the test config`);
  return item;
}

describe("toMountainConfig", () => {
  it("reads Mount St. Helens' config as the pipeline does", () => {
    const mountain = toMountainConfig(config(), FILE);
    expect(mountain.id).toBe("mt-st-helens");
    expect(mountain.points.map((point) => point.key)).toEqual([
      "summit",
      "bivouac",
      "marble",
      "lonebutte",
    ]);
    expect(mountain.levels.map((level) => level.season)).toEqual([
      null,
      null,
      SEASON.WINTER,
      SEASON.SUMMER,
    ]);
    const lonebutte = mountain.parks[1]?.snow as EstimateConfig;
    expect(lonebutte.kind).toBe(SNOW_KIND.ESTIMATE);
    expect(lonebutte.parts[1]?.[0]?.terms).toEqual([
      { station: "sl", coefficient: 0.353 },
      { station: "pc", coefficient: 0.832 },
    ]);
    expect(lonebutte.outcomes[2]?.formulas).toEqual([0, null]);
    expect(mountain.access?.key).toBe("bivouac");
  });

  it("has no access page when the config names none", () => {
    const raw = config();
    delete raw["access"];
    expect(toMountainConfig(raw, FILE).access).toBeNull();
  });

  it("names the file and the field that is missing", () => {
    const raw = config();
    delete itemIn(raw, "stations", 2)["triplet"];
    expect(() => toMountainConfig(raw, FILE)).toThrow(
      "Reading mt-st-helens.json: expected stations[2].triplet to be text, got undefined",
    );
  });

  it("refuses a point or station without its grid cell (ADR-0021)", () => {
    for (const kind of ["points", "stations"]) {
      const raw = config();
      itemIn(raw, kind, 1)["nws_grid"] = null;
      expect(() => toMountainConfig(raw, FILE)).toThrow(
        `expected ${kind}[1].nws_grid to be text, got null`,
      );
    }
  });

  it("refuses a fraction where a whole number goes", () => {
    const raw = config();
    itemIn(raw, "parks", 0)["elev_ft"] = 2700.5;
    expect(() => toMountainConfig(raw, FILE)).toThrow("parks[0].elev_ft to be a whole number");
  });

  it("refuses an unknown season", () => {
    const raw = config();
    itemIn(raw, "levels", 2)["season"] = "spring";
    expect(() => toMountainConfig(raw, FILE)).toThrow("Unknown season spring at level marble");
  });

  it("refuses a level at a point the config does not have", () => {
    const raw = config();
    itemIn(raw, "levels", 0)["point"] = "crater";
    expect(() => toMountainConfig(raw, FILE)).toThrow("summit names point crater");
  });

  it("refuses an estimate's parts that are not lists", () => {
    const raw = config();
    const estimate = itemIn(raw, "parks", 0)["snow"] as Record<string, unknown>;
    estimate["parts"] = [{}];
    expect(() => toMountainConfig(raw, FILE)).toThrow(
      "expected parks[0].snow.parts[0] to be a list",
    );
  });

  it("refuses a formula index that is not a whole number or null", () => {
    const raw = config();
    const estimate = itemIn(raw, "parks", 0)["snow"] as Record<string, unknown>;
    itemIn(estimate, "outcomes", 0)["formulas"] = ["first"];
    expect(() => toMountainConfig(raw, FILE)).toThrow("Expected a formula's index or null");
  });

  it.each([
    [
      { kind: "measured", station: "jl" },
      { kind: SNOW_KIND.MEASURED, station: "jl" },
    ],
    [
      { kind: "nearest_station", station: "sw" },
      { kind: SNOW_KIND.NEAREST_STATION, station: "sw" },
    ],
    [{ kind: "none" }, { kind: SNOW_KIND.NONE }],
  ])("reads a base's snow measured, from the nearest station, or none: %j", (snow, expected) => {
    const raw = config();
    itemIn(raw, "parks", 1)["snow"] = snow;
    expect(toMountainConfig(raw, FILE).parks[1]?.snow).toEqual(expected);
  });

  it("refuses an unknown snow kind", () => {
    const raw = config();
    itemIn(raw, "parks", 0)["snow"] = { kind: "guessed" };
    expect(() => toMountainConfig(raw, FILE)).toThrow(
      "expected parks[0].snow.kind to be one of estimate, measured, nearest_station, none",
    );
  });

  it("refuses a base measured at a station the config does not have", () => {
    const raw = config();
    itemIn(raw, "parks", 0)["snow"] = { kind: "measured", station: "xx" };
    expect(() => toMountainConfig(raw, FILE)).toThrow("marble's snow names unknown stations xx");
  });

  it("refuses an estimate on a station the config does not have", () => {
    const raw = config();
    const estimate = itemIn(raw, "parks", 0)["snow"] as Record<string, unknown[][]>;
    const formula = estimate["parts"]?.[0]?.[1] as Record<string, Record<string, unknown>[]>;
    (formula["terms"] ?? [])[0] = { station: "xx", coefficient: 1 };
    expect(() => toMountainConfig(raw, FILE)).toThrow("marble's snow names unknown stations xx");
  });

  it("reads the written sources in order, as the pipeline does", () => {
    const notes = toMountainConfig(config(), FILE).notes;
    expect(notes.map((source) => [source.key, source.noteFor])).toEqual([
      ["cliff_mass", NOTE_FOR_FORECASTERS],
      ["mshi_conditions", "marble"],
      ["parks_marble", "marble"],
      ["parks_lone_butte", "lonebutte"],
    ]);
    expect(notes[0]?.kind).toBe(SOURCE_KIND.BLOG_FEED);
    expect(notes[1]?.window).toEqual({
      start: "Last update",
      ends: ["CLIMBING ROUTE INFORMATION", "Northwest Avalanche Center"],
    });
    expect(notes[2]?.window).toBeNull();
  });

  it("refuses a written source for a sno-park the config does not have", () => {
    const raw = config();
    itemIn(raw, "notes", 2)["note_for"] = "timberline";
    expect(() => toMountainConfig(raw, FILE)).toThrow("parks_marble is for timberline");
  });

  it("refuses written source keys that repeat", () => {
    const raw = config();
    itemIn(raw, "notes", 2)["key"] = "mshi_conditions";
    expect(() => toMountainConfig(raw, FILE)).toThrow("written source keys repeat");
  });

  it("reads the ground as the satellite step has it", () => {
    expect(toMountainConfig(config(), FILE).ground).toEqual({
      center: { lat: 46.196817, lon: -122.188954 },
      gridHalfM: 9600,
      radiusM: 9000,
      view: { viewpoint: { lat: 46, lon: -122.1218 }, eyeM: 1000, halfWidthDeg: 16 },
    });
  });

  it("refuses a view wider than its grid", () => {
    const raw = config();
    (raw["ground"] as Record<string, unknown>)["radius_m"] = 9700;
    expect(() => toMountainConfig(raw, FILE)).toThrow("within the grid's grid_half_m");
  });

  it("refuses a file that is not an object", () => {
    expect(() => toMountainConfig([], FILE)).toThrow("expected the file to be an object");
  });
});

// The page block and the access page's usual closed days (plan 08, stage D),
// read as the pipeline's mountain_page.py reads them.
describe("the page's words in the config", () => {
  const page = (raw: Record<string, unknown>): Record<string, unknown> =>
    raw["page"] as Record<string, unknown>;

  it("reads when the Bivouac is usually closed", () => {
    expect(toMountainConfig(config(), FILE).access?.usuallyClosed).toEqual({
      from: { month: 12, day: 15 },
      to: { month: 5, day: 15 },
    });
  });

  it("refuses a usually closed day that does not exist", () => {
    const raw = config();
    const access = raw["access"] as { usually_closed: Record<string, unknown> };
    access.usually_closed["to"] = { month: 13, day: 1 };
    expect(() => toMountainConfig(raw, FILE)).toThrow("access.usually_closed: no such day");
  });

  it("reads St. Helens' page words in file order", () => {
    const words = toMountainConfig(config(), FILE).page;
    expect(words.stationOrder).toEqual(["pc", "jl", "sm", "sc", "sl", "sw"]);
    expect(words.coarseModelFt).toBe(3300);
    expect(words.aimHeightM).toBe(1450);
    expect(words.openingCloser).toBe(0.84);
    expect(words.nwacWeatherLine).toContain("a line for Mount St. Helens");
    expect(words.aboutEstimate.map(([park]) => park)).toEqual(["marble", "lonebutte"]);
    expect(words.routeLayers.map((text) => text.layer)).toEqual([
      "climbing",
      "loowit",
      "roads",
      "trails",
    ]);
    expect(words.links.filter((link) => link.park === "lonebutte")).toHaveLength(4);
  });

  it("refuses a station order that misses a station", () => {
    const raw = config();
    page(raw)["station_order"] = ["pc", "jl"];
    expect(() => toMountainConfig(raw, FILE)).toThrow("station_order: must list each station once");
  });

  it("refuses a link or a paragraph for an unknown sno-park", () => {
    const raw = config();
    (page(raw)["about_estimate"] as Record<string, unknown>)["paradise"] = "Measured.";
    expect(() => toMountainConfig(raw, FILE)).toThrow("unknown sno-parks paradise");
  });

  it("refuses an unknown or repeated route layer", () => {
    const raw = config();
    const layers = page(raw)["route_layers"] as Record<string, unknown>[];
    layers[1] = { ...layers[0] };
    expect(() => toMountainConfig(raw, FILE)).toThrow("layers repeat");
    layers[1] = { ...layers[0], layer: "ski_lifts" };
    expect(() => toMountainConfig(raw, FILE)).toThrow("to be one of climbing");
  });
});
