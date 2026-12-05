import { readFileSync } from "node:fs";

import { describe, expect, it } from "vitest";

import type { Ground } from "./mountain3d";
import { ROUTE_LAYER, ROUTE_LAYERS, TERRAIN_FILE } from "./settings";
import { terrainProblems } from "./terrainChecks";
import type { Route } from "./terrainFiles";
import { decodeHeights, parseRoutes, parseTerrainInfo } from "./terrainFiles";

// The made-up mountain the tests draw (src/scripts/ground/makeTestTerrain.ts).
// The real files live in the R2 bucket and are checked before each upload.
const FIXTURE = new URL("../../e2e/fixtures/terrain/", import.meta.url);
const readJson = (name: string): unknown =>
  JSON.parse(readFileSync(new URL(name, FIXTURE), "utf8"));

function loadGround(): Ground {
  const info = parseTerrainInfo(readJson(TERRAIN_FILE.INFO));
  const bytes = readFileSync(new URL(TERRAIN_FILE.HEIGHTS, FIXTURE));
  const buffer = bytes.buffer.slice(bytes.byteOffset, bytes.byteOffset + bytes.byteLength);
  return { info, heights: decodeHeights(buffer, info) };
}

const ground = loadGround();
const routes = parseRoutes(readJson(TERRAIN_FILE.ROUTES));
const climb = (): Route => {
  const found = routes.find((route) => route.layer === ROUTE_LAYER.CLIMBING);
  if (found === undefined) throw new Error("the test mountain has no climbing route");
  return found;
};

describe("terrainProblems", () => {
  it("passes the test mountain, which has a route in every layer", () => {
    expect(new Set(routes.map((route) => route.layer))).toEqual(new Set(ROUTE_LAYERS));
    expect(terrainProblems(ground, routes)).toEqual([]);
  });

  it("refuses a heightmap upside down, with the center lower than the edge", () => {
    const flipped: Ground = { ...ground, heights: ground.heights.map((height) => 3000 - height) };
    const problems = terrainProblems(flipped, []);
    expect(problems).toHaveLength(4);
    expect(problems[0]).toMatch(/^the ground at the center \(\d+ m\) is not 500 m above the edge/);
  });

  it("refuses a route point floating off the ground", () => {
    const route = climb();
    const lifted: Route = {
      ...route,
      lines: route.lines.map((line) => line.map((point) => ({ ...point, y: point.y + 100 }))),
    };
    expect(terrainProblems(ground, [lifted])[0]).toBe(
      "Test climbing route: a point 100 m off the ground",
    );
  });

  it("refuses a route point outside the circle", () => {
    const route: Route = {
      ...climb(),
      lines: [
        [
          { x: 0, y: 950, z: 9500 },
          { x: 0, y: 950, z: 9600 },
        ],
      ],
    };
    expect(terrainProblems(ground, [route])).toContain(
      "Test climbing route: a point 9500 m from the center, outside the circle",
    );
  });

  it("refuses a climbing route that runs on past its top", () => {
    const route = climb();
    const line = route.lines[0] ?? [];
    const pastTop: Route = { ...route, lines: [[...line, { x: 0, y: 2000, z: 0 }]] };
    expect(terrainProblems(ground, [pastTop])).toContain(
      "Test climbing route, line 0: does not end at its top",
    );
  });
});
