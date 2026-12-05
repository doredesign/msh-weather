import { describe, expect, it } from "vitest";

import stHelens from "../../mountains/mt-st-helens.json";
import { SEASON, toMountainConfig } from "./mountainConfig";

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
    expect(mountain.parks[1]?.estimate.parts[1]?.[0]?.terms).toEqual([
      { station: "sl", coefficient: 0.353 },
      { station: "pc", coefficient: 0.832 },
    ]);
    expect(mountain.parks[1]?.estimate.outcomes[2]?.formulas).toEqual([0, null]);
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
    const estimate = itemIn(raw, "parks", 0)["estimate"] as Record<string, unknown>;
    estimate["parts"] = [{}];
    expect(() => toMountainConfig(raw, FILE)).toThrow(
      "expected parks[0].estimate.parts[0] to be a list",
    );
  });

  it("refuses a formula index that is not a whole number or null", () => {
    const raw = config();
    const estimate = itemIn(raw, "parks", 0)["estimate"] as Record<string, unknown>;
    itemIn(estimate, "outcomes", 0)["formulas"] = ["first"];
    expect(() => toMountainConfig(raw, FILE)).toThrow("Expected a formula's index or null");
  });

  it("refuses a file that is not an object", () => {
    expect(() => toMountainConfig([], FILE)).toThrow("expected the file to be an object");
  });
});
