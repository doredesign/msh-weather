// The data contract against every real output on hand, split into parts as
// msh-parts splits them (pipeline/src/pipeline/parts_settings.py): the golden
// refresh, the old page's saved files, the live files of 2026-12-17, the
// satellite views the browser tests use, and two stations parts made by
// msh-stations. Then the cases it must refuse.

import { join } from "node:path";

import { describe, expect, it } from "vitest";
import * as z from "zod/mini";

import { parseContract } from "./contractParse";
import { BIVOUAC_ACCESS_KEY } from "./contractValues";
import { PART_SCHEMA } from "./dataContract";
import { PART, type PartId } from "./dataParts";
import { type FetchedParts, readParts } from "./pageParts";
import { DATA_FILE, PARK, STATION } from "./settings";
import { CONTEXT_STATION, SHOWN_STATION_KEYS } from "./shownStations";
import {
  GZIP,
  type Json,
  LIVE,
  readJson,
  REFRESHES,
  ROOT,
  splitIntoParts,
  type SplitPartId,
  STATIONS_PART_FILE,
  STATIONS_PARTS,
  stationsPartAt,
} from "./testing/refreshParts";

const E2E_FIXTURES = join(ROOT, "e2e", "fixtures");

const SATELLITE_VIEWS = [
  join(E2E_FIXTURES, DATA_FILE.SATELLITE),
  join(LIVE, `${DATA_FILE.SATELLITE}${GZIP}`),
];

describe("every real output on hand fits the contract", () => {
  for (const refresh of REFRESHES) {
    const parts = splitIntoParts(refresh);
    for (const [part, body] of Object.entries(parts)) {
      it(`${refresh.name}: the ${part} part`, () => {
        expect(() => parseContract(PART_SCHEMA[part as PartId], body, part)).not.toThrow();
      });
    }
  }
  for (const path of SATELLITE_VIEWS) {
    it(`the satellite view in ${path.slice(ROOT.length + 1)}`, () => {
      const body = readJson(path);
      expect(() => parseContract(PART_SCHEMA[PART.SATELLITE], body, path)).not.toThrow();
    });
  }
  for (const { name, path } of STATIONS_PARTS) {
    it(`${name}: the stations part`, () => {
      const part = parseContract(PART_SCHEMA[PART.STATIONS], readJson(path), path);
      expect(Object.keys(part.stations).toSorted()).toEqual([...SHOWN_STATION_KEYS].toSorted());
    });
  }
});

const [GOLDEN_REFRESH] = REFRESHES;
const goldenPart = (part: SplitPartId): Json =>
  structuredClone(splitIntoParts(GOLDEN_REFRESH!)[part]);
// A field of a part, to be spoiled by a test.
const child = (parent: Json, field: string): Json => parent[field] as Json;
const parks = (estimate: Json): Record<string, Json> => estimate["parks"] as Record<string, Json>;

describe("the contract refuses what the refresh must not publish, naming the field", () => {
  it("a null where none is allowed", () => {
    const estimate = goldenPart(PART.ESTIMATE);
    parks(estimate)[PARK.MARBLE]!["name"] = null;
    expect(() => parseContract(PART_SCHEMA[PART.ESTIMATE], estimate, PART.ESTIMATE)).toThrow(
      "Reading estimate: parks.marble.name: expected string, got null",
    );
  });

  it("a missing field", () => {
    const estimate = goldenPart(PART.ESTIMATE);
    delete parks(estimate)[PARK.LONE_BUTTE]!["series"];
    expect(() => parseContract(PART_SCHEMA[PART.ESTIMATE], estimate, PART.ESTIMATE)).toThrow(
      "parks.lonebutte.series: missing",
    );
  });

  it("a wrong type", () => {
    const estimate = goldenPart(PART.ESTIMATE);
    parks(estimate)[PARK.MARBLE]!["now"] = "12";
    expect(() => parseContract(PART_SCHEMA[PART.ESTIMATE], estimate, PART.ESTIMATE)).toThrow(
      'parks.marble.now: expected number, got "12"',
    );
  });

  it("an unknown verdict", () => {
    const estimate = goldenPart(PART.ESTIMATE);
    parks(estimate)[PARK.MARBLE]!["verdict"] = "epic";
    expect(() => parseContract(PART_SCHEMA[PART.ESTIMATE], estimate, PART.ESTIMATE)).toThrow(
      'parks.marble.verdict: expected one of "good", "fair", "thin", "bare", "unknown", got "epic"',
    );
  });

  it("a station the page does not know, or one missing", () => {
    const estimate = goldenPart(PART.ESTIMATE);
    const stations = child(estimate, "stations");
    stations["zz"] = stations[STATION.JUNE_LAKE];
    Reflect.deleteProperty(stations, STATION.PEPPER_CREEK);
    const refused = (): unknown =>
      parseContract(PART_SCHEMA[PART.ESTIMATE], estimate, PART.ESTIMATE);
    expect(refused).toThrow("stations.pc: missing");
    expect(refused).toThrow("stations: expected no keys but the contract's, found zz");
  });

  it("a Bivouac part with no status in it", () => {
    const bivouac = goldenPart(PART.BIVOUAC);
    bivouac["access"] = {};
    expect(() => parseContract(PART_SCHEMA[PART.BIVOUAC], bivouac, PART.BIVOUAC)).toThrow(
      `access.${BIVOUAC_ACCESS_KEY}: missing`,
    );
  });

  // Plan 14: every station the page shows is always there, with its readings as numbers or null.
  it("a stations part without the context station, or with a reading that is not a number", () => {
    const part = readJson(STATIONS_PART_FILE.STORM) as Json;
    const stations = child(part, "stations");
    const juneLake = child(stations, STATION.JUNE_LAKE);
    (child(juneLake, "hourly")["depth"] as unknown[])[3] = "24";
    Reflect.deleteProperty(child(juneLake, "daily"), "low");
    Reflect.deleteProperty(stations, CONTEXT_STATION.SPIRIT_LAKE);
    const refused = (): unknown => parseContract(PART_SCHEMA[PART.STATIONS], part, PART.STATIONS);
    expect(refused).toThrow("stations.sp: missing");
    expect(refused).toThrow('stations.jl.hourly.depth[3]: expected number, got "24"');
    expect(refused).toThrow("stations.jl.daily.low: missing");
  });

  it("reads a station's gaps as null, never as a number", () => {
    const part = parseContract(PART_SCHEMA[PART.STATIONS], readJson(STATIONS_PART_FILE.STORM), "");
    const { depth, temp } = part.stations[STATION.JUNE_LAKE].hourly;
    expect(depth).toHaveLength(temp.length);
    expect(depth.filter((value) => value === null).length).toBeGreaterThan(100);
    expect(part.stations[STATION.SURPRISE_LAKES].hourly.depth).toContain(84);
  });

  it("lists at most eight mismatches, then how many more", () => {
    expect(() => parseContract(PART_SCHEMA[PART.ESTIMATE], {}, PART.ESTIMATE)).not.toThrow("more");
    const estimate = goldenPart(PART.ESTIMATE);
    const series = (parks(estimate)[PARK.MARBLE]!["series"] as unknown[][]).slice(0, 10);
    parks(estimate)[PARK.MARBLE]!["series"] = series.map(([date]) => [date, "deep"]);
    expect(() => parseContract(PART_SCHEMA[PART.ESTIMATE], estimate, PART.ESTIMATE)).toThrow(
      /parks\.marble\.series\[0\]\[1\]: expected number, got "deep";.*; and 2 more$/,
    );
  });
});

describe("the page reads what the refresh may leave out (R-0006)", () => {
  const liveParts = (): Record<SplitPartId, Json> => structuredClone(splitIntoParts(REFRESHES[2]!));
  const fetched = (parts: Record<SplitPartId, Json>): FetchedParts => ({
    [PART.ESTIMATE]: { isFetched: true, body: parts[PART.ESTIMATE] },
    [PART.FORECAST]: { isFetched: true, body: parts[PART.FORECAST] },
    [PART.NOTES]: { isFetched: true, body: parts[PART.NOTES] },
    [PART.BIVOUAC]: { isFetched: true, body: parts[PART.BIVOUAC] },
    [PART.STATIONS]: {
      isFetched: true,
      body: stationsPartAt(STATIONS_PART_FILE.STORM, REFRESHES[2]!.data.generated_utc),
    },
  });

  it("reads a forecast part with no forecast discussion", () => {
    const parts = liveParts();
    parts[PART.FORECAST]["afd"] = null;
    const read = readParts(fetched(parts))[PART.FORECAST];
    expect(read.part?.afd).toBeNull();
  });

  // Decision 6: a field newer than the deployed page is dropped, not refused.
  it("drops a field the contract does not name, so newer data still draws", () => {
    const parts = liveParts();
    parts[PART.ESTIMATE]["new_field"] = 1;
    expect(readParts(fetched(parts))[PART.ESTIMATE].part).not.toHaveProperty("new_field");
  });
});

// Decision 5: every null and every field that may be missing says what it means.
function unexplainedProperties(node: Json, path: string): string[] {
  const properties = (node["properties"] ?? {}) as Record<string, Json>;
  const required = new Set((node["required"] ?? []) as string[]);
  return Object.entries(properties)
    .filter(([name, property]) => {
      const types = JSON.stringify({ type: property["type"], anyOf: property["anyOf"] });
      const mayBeLeftOut = types.includes('"null"') || !required.has(name);
      return mayBeLeftOut && property["description"] === undefined;
    })
    .map(([name]) => `${path}.${name}`);
}

function unexplained(schema: unknown, path: string): string[] {
  if (typeof schema !== "object" || schema === null) return [];
  const node = schema as Json;
  const found = unexplainedProperties(node, path);
  for (const [key, child] of Object.entries(node)) {
    if (typeof child === "object") found.push(...unexplained(child, `${path}.${key}`));
  }
  return found;
}

describe("every null and every field that may be left out says what it means", () => {
  for (const [part, schema] of Object.entries(PART_SCHEMA)) {
    it(`in the ${part} part`, () => {
      expect(unexplained(z.toJSONSchema(schema), part)).toEqual([]);
    });
  }
});
