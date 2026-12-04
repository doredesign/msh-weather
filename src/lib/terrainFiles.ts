// The 3D satellite view's fixed files (plan 03): the checks that terrain.json,
// heightmap.u16 and routes.json in public/terrain/ have the shapes
// scripts/msh-terrain.py and scripts/msh-routes.py write. Model space: x east
// and z south of the mountain's fitted center, y up, all in meters.

import type { RouteLayer } from "./settings";
import { ROUTE_LAYERS, TERRAIN_FILE } from "./settings";

const DECIMETERS_PER_METER = 10;
const BYTES_PER_HEIGHT = 2;

export interface TerrainInfo {
  bounds: { west: number; south: number; east: number; north: number };
  center: { east: number; north: number };
  viewpoint: { east: number; north: number; eyeM: number };
  circleRadiusM: number;
  columns: number;
  rows: number;
  cellM: number;
}

export interface Point3 {
  x: number;
  y: number;
  z: number;
}

export interface Route {
  layer: RouteLayer;
  name: string;
  lines: Point3[][];
}

type JsonRecord = Record<string, unknown>;

function failIn(file: string, problem: string): never {
  throw new Error(`Reading ${file}: ${problem}`);
}

function recordOf(file: string, raw: unknown, what: string): JsonRecord {
  if (typeof raw !== "object" || raw === null || Array.isArray(raw)) {
    failIn(file, `expected ${what} to be an object, got ${JSON.stringify(raw)}`);
  }
  return raw as JsonRecord;
}

function numberIn(file: string, record: JsonRecord, field: string): number {
  const value = record[field];
  if (typeof value !== "number" || !Number.isFinite(value)) {
    failIn(file, `expected ${field} to be a number, got ${JSON.stringify(value)}`);
  }
  return value;
}

// terrain.json's field names, as scripts/msh-terrain.py writes them.
const TERRAIN_KEY = {
  BOUNDS: "bounds",
  CENTER: "center",
  VIEWPOINT: "viewpoint",
  CIRCLE_RADIUS_M: "circle_radius_m",
  HEIGHTMAP: "heightmap",
  WEST: "west",
  SOUTH: "south",
  EAST: "east",
  NORTH: "north",
  EYE_M: "eye_m",
  COLUMNS: "columns",
  ROWS: "rows",
  CELL_M: "cell_m",
} as const;

function boundsMatchCells(info: TerrainInfo): boolean {
  const half = info.cellM / 2;
  const across = info.bounds.east - info.bounds.west;
  const tall = info.bounds.north - info.bounds.south;
  return (
    Math.abs(across - info.columns * info.cellM) <= half &&
    Math.abs(tall - info.rows * info.cellM) <= half
  );
}

export function parseTerrainInfo(raw: unknown): TerrainInfo {
  const file = TERRAIN_FILE.INFO;
  const key = TERRAIN_KEY;
  const top = recordOf(file, raw, "the file");
  const bounds = recordOf(file, top[key.BOUNDS], key.BOUNDS);
  const center = recordOf(file, top[key.CENTER], key.CENTER);
  const viewpoint = recordOf(file, top[key.VIEWPOINT], key.VIEWPOINT);
  const heightmap = recordOf(file, top[key.HEIGHTMAP], key.HEIGHTMAP);
  const info: TerrainInfo = {
    bounds: {
      west: numberIn(file, bounds, key.WEST),
      south: numberIn(file, bounds, key.SOUTH),
      east: numberIn(file, bounds, key.EAST),
      north: numberIn(file, bounds, key.NORTH),
    },
    center: { east: numberIn(file, center, key.EAST), north: numberIn(file, center, key.NORTH) },
    viewpoint: {
      east: numberIn(file, viewpoint, key.EAST),
      north: numberIn(file, viewpoint, key.NORTH),
      eyeM: numberIn(file, viewpoint, key.EYE_M),
    },
    circleRadiusM: numberIn(file, top, key.CIRCLE_RADIUS_M),
    columns: numberIn(file, heightmap, key.COLUMNS),
    rows: numberIn(file, heightmap, key.ROWS),
    cellM: numberIn(file, heightmap, key.CELL_M),
  };
  if (!boundsMatchCells(info)) {
    failIn(
      file,
      `the bounds ${JSON.stringify(info.bounds)} do not match ${String(info.columns)} x ${String(info.rows)} cells of ${String(info.cellM)} m`,
    );
  }
  return info;
}

// heightmap.u16: little-endian uint16, ground height in decimeters, row 0
// north, column 0 west.
export function decodeHeights(bytes: ArrayBuffer, info: TerrainInfo): Float32Array {
  const count = info.columns * info.rows;
  if (bytes.byteLength !== count * BYTES_PER_HEIGHT) {
    failIn(
      TERRAIN_FILE.HEIGHTS,
      `${String(bytes.byteLength)} bytes, expected ${String(count * BYTES_PER_HEIGHT)} for ${String(info.columns)} x ${String(info.rows)}`,
    );
  }
  const raw = new DataView(bytes);
  const heights = new Float32Array(count);
  for (let index = 0; index < count; index++) {
    heights[index] = raw.getUint16(index * BYTES_PER_HEIGHT, true) / DECIMETERS_PER_METER;
  }
  return heights;
}

// routes.json's field names, as scripts/msh-routes.py writes them. Each point
// is [x, z, y] in model space, whole meters.
const ROUTES_KEY = { ROUTES: "routes", LAYER: "layer", NAME: "name", LINES: "lines" } as const;
const POINT_LENGTH = 3;
const MIN_LINE_POINTS = 2;

function isRouteLayer(value: unknown): value is RouteLayer {
  return ROUTE_LAYERS.some((layer) => layer === value);
}

function pointOf(raw: unknown, where: string): Point3 {
  const isPoint =
    Array.isArray(raw) &&
    raw.length === POINT_LENGTH &&
    raw.every((value) => typeof value === "number" && Number.isFinite(value));
  if (!isPoint) {
    failIn(
      TERRAIN_FILE.ROUTES,
      `expected ${where} to be [x, z, y] numbers, got ${JSON.stringify(raw)}`,
    );
  }
  const [x, z, y] = raw as [number, number, number];
  return { x, y, z };
}

function lineOf(raw: unknown, where: string): Point3[] {
  if (!Array.isArray(raw) || raw.length < MIN_LINE_POINTS) {
    failIn(TERRAIN_FILE.ROUTES, `${where}: expected at least ${String(MIN_LINE_POINTS)} points`);
  }
  return raw.map((point: unknown, index) => pointOf(point, `${where}, point ${String(index)}`));
}

function routeOf(raw: unknown, index: number): Route {
  const file = TERRAIN_FILE.ROUTES;
  const route = recordOf(file, raw, `route ${String(index)}`);
  const layer = route[ROUTES_KEY.LAYER];
  const name = route[ROUTES_KEY.NAME];
  const lines = route[ROUTES_KEY.LINES];
  if (!isRouteLayer(layer)) {
    failIn(file, `route ${String(index)}: unknown layer ${JSON.stringify(layer)}`);
  }
  if (typeof name !== "string") failIn(file, `route ${String(index)}: expected a name`);
  if (!Array.isArray(lines)) failIn(file, `${name}: expected ${ROUTES_KEY.LINES} to be a list`);
  return {
    layer,
    name,
    lines: lines.map((line: unknown, lineIndex) =>
      lineOf(line, `${name}, line ${String(lineIndex)}`),
    ),
  };
}

export function parseRoutes(raw: unknown): Route[] {
  const top = recordOf(TERRAIN_FILE.ROUTES, raw, "the file");
  const list = top[ROUTES_KEY.ROUTES];
  if (!Array.isArray(list))
    failIn(TERRAIN_FILE.ROUTES, `expected ${ROUTES_KEY.ROUTES} to be a list`);
  return list.map(routeOf);
}
