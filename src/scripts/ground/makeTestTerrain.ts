// Writes the made-up mountain the tests draw instead of a real one (plan 08,
// stage B2): a cone with a crater on St. Helens' grid and circle, at a coarse
// cell, with one route in every layer. A few tens of KB, where the real files
// are 0.9 MB and live in the R2 bucket, not in git (Q-0018). The unit tests
// (src/lib/terrainChecks.test.ts) and the browser tests (e2e/) read it from
// e2e/fixtures/terrain/.
//
// Usage: npx tsx src/scripts/ground/makeTestTerrain.ts

import { mkdirSync, writeFileSync } from "node:fs";
import { dirname, join, resolve } from "node:path";
import { fileURLToPath } from "node:url";

import { type Ground, groundHeightAt } from "../../lib/mountain3d";
import { ROUTE_LAYER, TERRAIN_FILE } from "../../lib/settings";
import { decodeHeights, parseTerrainInfo } from "../../lib/terrainFiles";

const OUT = resolve(dirname(fileURLToPath(import.meta.url)), "../../../e2e/fixtures/terrain");

// St. Helens' grid and view (r2/terrain/mt-st-helens/terrain.json), so the
// sample satellite photo in e2e/fixtures/ lies over it and the camera opens
// as it does on the page.
const WEST = 552_978;
const NORTH = 5_125_835;
const SPAN_M = 19_200;
const CENTER = { east: 562_578, north: 5_116_235 };
const VIEWPOINT = { east: 568_001, north: 5_094_422, eye_m: 1000 };
const CIRCLE_RADIUS_M = 9000;
const CELL_M = 120;
const SIZE = SPAN_M / CELL_M;

// The cone: a crater floor, a rim, slopes falling to a flat plain.
const CONE = {
  FLOOR_M: 1900,
  RIM_M: 2400,
  RIM_RADIUS_M: 700,
  PLAIN_M: 950,
  SLOPE: 0.2,
} as const;
const DECIMETERS_PER_METER = 10;

function heightAt(distance: number): number {
  if (distance < CONE.RIM_RADIUS_M) {
    const share = distance / CONE.RIM_RADIUS_M;
    return CONE.FLOOR_M + (CONE.RIM_M - CONE.FLOOR_M) * share ** 2;
  }
  return Math.max(CONE.PLAIN_M, CONE.RIM_M - CONE.SLOPE * (distance - CONE.RIM_RADIUS_M));
}

function heightmap(): Uint16Array<ArrayBuffer> {
  const decimeters = new Uint16Array(SIZE * SIZE);
  for (let row = 0; row < SIZE; row++) {
    for (let col = 0; col < SIZE; col++) {
      const east = WEST + (col + 0.5) * CELL_M - CENTER.east;
      const north = NORTH - (row + 0.5) * CELL_M - CENTER.north;
      decimeters[row * SIZE + col] = Math.round(
        heightAt(Math.hypot(east, north)) * DECIMETERS_PER_METER,
      );
    }
  }
  return decimeters;
}

const info = {
  source: "A made-up cone for the tests (src/scripts/ground/makeTestTerrain.ts), not real ground",
  bounds: { west: WEST, south: NORTH - SPAN_M, east: WEST + SPAN_M, north: NORTH },
  center: CENTER,
  viewpoint: VIEWPOINT,
  circle_radius_m: CIRCLE_RADIUS_M,
  heightmap: { file: TERRAIN_FILE.HEIGHTS, columns: SIZE, rows: SIZE, cell_m: CELL_M },
};

// A line along the ground, [x east, z south, y up], each point on the ground.
function onGround(ground: Ground, points: readonly (readonly [number, number])[]): number[][] {
  return points.map(([x, z]) => [x, z, Math.round(groundHeightAt(ground, x, z))]);
}

function ring(radius: number, steps: number): [number, number][] {
  return Array.from({ length: steps + 1 }, (_, step) => {
    const angle = (2 * Math.PI * step) / steps;
    return [Math.round(radius * Math.sin(angle)), Math.round(radius * Math.cos(angle))];
  });
}

function routes(ground: Ground): object {
  const climb: [number, number][] = [8000, 6000, 4000, 2000, CONE.RIM_RADIUS_M].map((z) => [0, z]);
  return {
    source: "Made up for the tests, one route in every layer",
    routes: [
      {
        layer: ROUTE_LAYER.CLIMBING,
        name: "Test climbing route",
        lines: [onGround(ground, climb)],
      },
      {
        layer: ROUTE_LAYER.LOOWIT,
        name: "Test round-the-mountain trail",
        lines: [onGround(ground, ring(4000, 24))],
      },
      {
        layer: ROUTE_LAYER.TRAILS,
        name: "Test trail",
        lines: [
          onGround(ground, [
            [3000, 3000],
            [5000, 5000],
          ]),
        ],
      },
      {
        layer: ROUTE_LAYER.ROADS,
        name: "Test road",
        lines: [
          onGround(ground, [
            [-7000, 3000],
            [-5000, 6000],
          ]),
        ],
      },
    ],
  };
}

const heights = heightmap();
const bytes = new Uint8Array(heights.buffer);
const ground: Ground = {
  info: parseTerrainInfo(info),
  heights: decodeHeights(bytes.buffer, parseTerrainInfo(info)),
};
mkdirSync(OUT, { recursive: true });
writeFileSync(join(OUT, TERRAIN_FILE.INFO), `${JSON.stringify(info, null, 2)}\n`);
writeFileSync(join(OUT, TERRAIN_FILE.HEIGHTS), bytes);
writeFileSync(join(OUT, TERRAIN_FILE.ROUTES), `${JSON.stringify(routes(ground))}\n`);
console.log(
  `wrote ${TERRAIN_FILE.INFO}, ${TERRAIN_FILE.HEIGHTS} and ${TERRAIN_FILE.ROUTES} to ${OUT}`,
);
