import { readFileSync } from "node:fs";

import { describe, expect, it } from "vitest";

import type { Ground, View } from "./mountain3d";
import {
  cameraPosition,
  closestDistance,
  compassWord,
  groundHeightAt,
  headingTurn,
  lowestTilt,
  oneFingerIntent,
  openingView,
  settleView,
  stillFocalPx,
  TOUCH_INTENT,
  twoFingerIntent,
  viewBetween,
} from "./mountain3d";
import { MOUNTAIN_3D, ROUTE_LAYER, ROUTE_LAYERS, STILL_WIDE_DEG } from "./settings";
import type { TerrainInfo } from "./terrainFiles";
import { decodeHeights, parseRoutes, parseTerrainInfo } from "./terrainFiles";

// A made-up island: 100 x 100 cells of 100 m around a center at (50,000 m E,
// 50,000 m N), a 4.5 km circle, the viewpoint 20 km due south at 1,000 m.
const CELL = 100;
const SIZE = 100;
const RAW_INFO = {
  bounds: { west: 45_000, south: 45_000, east: 55_000, north: 55_000 },
  center: { east: 50_000, north: 50_000 },
  viewpoint: { east: 50_000, north: 30_000, eye_m: 1000 },
  circle_radius_m: 4500,
  heightmap: { columns: SIZE, rows: SIZE, cell_m: CELL },
};

function groundOf(heightAt: (x: number, z: number) => number): Ground {
  const info = parseTerrainInfo(RAW_INFO);
  const heights = new Float32Array(SIZE * SIZE);
  for (let row = 0; row < SIZE; row++) {
    for (let col = 0; col < SIZE; col++) {
      const x = info.bounds.west + (col + 0.5) * CELL - info.center.east;
      const z = info.center.north - (info.bounds.north - (row + 0.5) * CELL);
      heights[row * SIZE + col] = heightAt(x, z);
    }
  }
  return { info, heights };
}

const flat = groundOf(() => 500);
// A cone 2,500 m high at the center, falling to 500 m at 3 km out.
const cone = groundOf((x, z) => Math.max(500, 2500 - (2000 * Math.hypot(x, z)) / 3000));

describe("the terrain file", () => {
  it("reads the shape scripts/msh-terrain.py writes", () => {
    const info: TerrainInfo = parseTerrainInfo(RAW_INFO);
    expect(info.viewpoint.eyeM).toBe(1000);
    expect(info.circleRadiusM).toBe(4500);
    expect(info.columns * info.cellM).toBe(10_000);
  });

  it("fails loudly on a missing field, naming it", () => {
    expect(() => parseTerrainInfo({ ...RAW_INFO, circle_radius_m: undefined })).toThrow(
      /terrain\.json: expected circle_radius_m to be a number/,
    );
  });

  it("fails when the bounds and the cells disagree", () => {
    expect(() =>
      parseTerrainInfo({ ...RAW_INFO, heightmap: { columns: SIZE, rows: SIZE, cell_m: 30 } }),
    ).toThrow(/do not match/);
  });

  it("decodes decimeters to meters, and refuses the wrong length", () => {
    const info = parseTerrainInfo({
      ...RAW_INFO,
      heightmap: { columns: 2, rows: 1, cell_m: 5000 },
      bounds: { west: 45_000, south: 50_000, east: 55_000, north: 55_000 },
    });
    const bytes = new Uint8Array([0x10, 0x27, 0x64, 0x00]); // 10,000 dm and 100 dm
    expect([...decodeHeights(bytes.buffer, info)]).toEqual([1000, 10]);
    expect(() => decodeHeights(new ArrayBuffer(2), info)).toThrow(
      /heightmap\.u16: 2 bytes, expected 4/,
    );
  });
});

describe("the ground's height", () => {
  it("is the cone's height near the center and 0 outside the circle", () => {
    expect(groundHeightAt(cone, 0, 0)).toBeGreaterThan(2400);
    expect(groundHeightAt(cone, 1500, 0)).toBeCloseTo(1500, -1);
    expect(groundHeightAt(cone, 4600, 0)).toBe(0);
  });
});

describe("the camera", () => {
  it("opens from the still's direction, a little closer", () => {
    const view = openingView(flat.info);
    expect(view.heading).toBeCloseTo(180); // the viewpoint is due south
    expect(view.tilt).toBe(MOUNTAIN_3D.TILT_MIN_DEG); // the eye is below the aim height
    const still = Math.hypot(20_000, MOUNTAIN_3D.AIM_HEIGHT_M - 1000);
    expect(view.distance).toBeCloseTo(MOUNTAIN_3D.OPENING_CLOSER * still);
  });

  it("puts a camera with heading 180 south of the center, which is +z", () => {
    const camera = cameraPosition({ heading: 180, tilt: 0, distance: 1000 });
    expect(camera.x).toBeCloseTo(0);
    expect(camera.z).toBeCloseTo(1000);
    expect(camera.y).toBe(MOUNTAIN_3D.AIM_HEIGHT_M);
  });

  it("never zooms out past the opening view, nor in past the photo's detail", () => {
    const opening = 18_000;
    const focal = stillFocalPx(302, 1600 / 302, STILL_WIDE_DEG);
    const closest = closestDistance(focal, opening);
    expect(closest).toBeCloseTo(
      (focal * MOUNTAIN_3D.PHOTO_CELL_M) / MOUNTAIN_3D.CLOSEST_CSS_PX_PER_PHOTO_PX,
    );
    expect(closest).toBeLessThan(opening);
    const zoom = { closest, opening };
    expect(settleView({ heading: 0, tilt: 20, distance: 40_000 }, flat, zoom).distance).toBe(
      opening,
    );
    expect(settleView({ heading: 0, tilt: 20, distance: 10 }, flat, zoom).distance).toBe(closest);
    // A tiny still can't zoom at all, rather than zoom out.
    expect(closestDistance(1_000_000, opening)).toBe(opening);
  });

  it("keeps the tilt between the lowest safe tilt and the most", () => {
    const zoom = { closest: 2000, opening: 18_000 };
    expect(settleView({ heading: 0, tilt: 80, distance: 9000 }, flat, zoom).tilt).toBe(
      MOUNTAIN_3D.TILT_MAX_DEG,
    );
    expect(settleView({ heading: 0, tilt: -10, distance: 9000 }, flat, zoom).tilt).toBe(
      MOUNTAIN_3D.TILT_MIN_DEG,
    );
  });

  it("lifts the camera when it would sit inside the mountain", () => {
    // 1.5 km out over the cone, level, the camera is at the aim height, below
    // the slope beneath it; the lowest tilt clears it by GROUND_CLEARANCE_M.
    const tilt = lowestTilt(cone, 90, 1500);
    expect(tilt).toBeGreaterThan(MOUNTAIN_3D.TILT_MIN_DEG);
    expect(tilt).toBeLessThan(MOUNTAIN_3D.TILT_MAX_DEG);
    const camera = cameraPosition({ heading: 90, tilt, distance: 1500 });
    expect(camera.y).toBeGreaterThanOrEqual(
      groundHeightAt(cone, camera.x, camera.z) + MOUNTAIN_3D.GROUND_CLEARANCE_M,
    );
    expect(lowestTilt(flat, 90, 2000)).toBe(MOUNTAIN_3D.TILT_MIN_DEG);
  });

  it("turns all the way round, and the short way between headings", () => {
    const zoom = { closest: 2000, opening: 18_000 };
    expect(settleView({ heading: 370, tilt: 10, distance: 9000 }, flat, zoom).heading).toBeCloseTo(
      10,
    );
    expect(settleView({ heading: -30, tilt: 10, distance: 9000 }, flat, zoom).heading).toBeCloseTo(
      330,
    );
    expect(headingTurn(350, 10)).toBeCloseTo(20);
    expect(headingTurn(10, 350)).toBeCloseTo(-20);
  });

  it("moves between views the short way, zooming evenly", () => {
    const from: View = { heading: 350, tilt: 10, distance: 16_000 };
    const to: View = { heading: 30, tilt: 20, distance: 4000 };
    const half = viewBetween(from, to, 0.5);
    expect(half.heading).toBeCloseTo(10);
    expect(half.tilt).toBeCloseTo(15);
    expect(half.distance).toBeCloseTo(8000);
    expect(viewBetween(from, to, 1)).toEqual({ ...to, heading: 30 });
  });
});

describe("which side it is seen from", () => {
  it("names the sixteen compass points", () => {
    expect(compassWord(0)).toBe("north");
    expect(compassWord(157.5)).toBe("south-southeast");
    expect(compassWord(350)).toBe("north");
    expect(compassWord(-90)).toBe("west");
  });
});

describe("touch", () => {
  it("leaves a mostly vertical swipe to the page, and turns on a sideways one", () => {
    expect(oneFingerIntent(2, 3)).toBe(TOUCH_INTENT.UNDECIDED);
    expect(oneFingerIntent(3, 20)).toBe(TOUCH_INTENT.PAGE);
    expect(oneFingerIntent(-20, 3)).toBe(TOUCH_INTENT.TURN);
    // A diagonal that is as much down as across is the page's.
    expect(oneFingerIntent(10, 10)).toBe(TOUCH_INTENT.PAGE);
  });

  it("pinches, or tilts only when two finger tilt is on", () => {
    expect(twoFingerIntent(2, 2, true)).toBe(TOUCH_INTENT.UNDECIDED);
    expect(twoFingerIntent(30, 5, true)).toBe(TOUCH_INTENT.PINCH);
    expect(twoFingerIntent(5, 30, true)).toBe(TOUCH_INTENT.TILT);
    expect(twoFingerIntent(5, 30, false)).toBe(TOUCH_INTENT.PINCH);
  });
});

describe("the routes file", () => {
  it("reads the shape scripts/msh-routes.py writes, and refuses an unknown layer", () => {
    const routes = parseRoutes({
      routes: [
        {
          layer: ROUTE_LAYER.LOOWIT,
          name: "Loowit Trail 216",
          lines: [
            [
              [0, 0, 1000],
              [30, 0, 1010],
            ],
          ],
        },
      ],
    });
    expect(routes[0]?.lines[0]?.[1]).toEqual({ x: 30, y: 1010, z: 0 });
    expect(() => parseRoutes({ routes: [{ layer: "ski", name: "x", lines: [] }] })).toThrow(
      /routes\.json: route 0: unknown layer "ski"/,
    );
    expect(() =>
      parseRoutes({
        routes: [{ layer: ROUTE_LAYER.ROADS, name: "Road 83", lines: [[[0, 0, 1]]] }],
      }),
    ).toThrow(/Road 83, line 0: expected at least 2 points/);
  });
});

// The checked files in public/terrain/, as the 3D view will read them.
const TERRAIN_DIR = new URL("../../public/terrain/", import.meta.url);
const readJson = (name: string): unknown =>
  JSON.parse(readFileSync(new URL(name, TERRAIN_DIR), "utf8"));

describe("the checked terrain and routes files", () => {
  const info = parseTerrainInfo(readJson("terrain.json"));
  const bytes = readFileSync(new URL("heightmap.u16", TERRAIN_DIR));
  const ground: Ground = {
    info,
    heights: decodeHeights(
      bytes.buffer.slice(bytes.byteOffset, bytes.byteOffset + bytes.byteLength),
      info,
    ),
  };
  const routes = parseRoutes(readJson("routes.json"));

  it("puts the crater rim well above the circle's edge", () => {
    expect(groundHeightAt(ground, 0, 0)).toBeGreaterThan(1500);
    expect(groundHeightAt(ground, 0, info.circleRadiusM - 100)).toBeLessThan(1500);
  });

  it("has every layer, every line inside the circle and on the ground", () => {
    expect(new Set(routes.map((route) => route.layer))).toEqual(new Set(ROUTE_LAYERS));
    for (const route of routes) {
      for (const point of route.lines.flat()) {
        expect(Math.hypot(point.x, point.z)).toBeLessThanOrEqual(info.circleRadiusM + 1);
        // Lines are cut exactly at the circle, where the ground reads as outside.
        const isInside = Math.hypot(point.x, point.z) < info.circleRadiusM - 1;
        const gap = isInside ? Math.abs(point.y - groundHeightAt(ground, point.x, point.z)) : 0;
        expect(gap).toBeLessThan(15);
      }
    }
  });

  it("stops each climbing route at its top, not down in the crater", () => {
    for (const climb of routes.filter((route) => route.layer === ROUTE_LAYER.CLIMBING)) {
      for (const line of climb.lines) {
        const top = Math.max(...line.map((point) => point.y));
        const ends = [line[0]?.y, line.at(-1)?.y];
        expect(ends).toContain(top);
      }
    }
  });
});
