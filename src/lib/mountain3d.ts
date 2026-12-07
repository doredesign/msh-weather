// The satellite view in 3D (plan 03, ADR-0012): everything about it that is
// not drawing. The ground's height anywhere in the circle, the camera's limits,
// the opening view, which side it is seen from, and which way a touch is meant
// to go. src/client/mountain3dView.ts draws with three.js from these; the
// files they read are checked in terrainFiles.ts.
//
// Model space: x east and z south of the mountain's fitted center, y up, all
// in meters. A view is a heading (the compass bearing from the center to the
// camera), a tilt (degrees down from level, looking at the aim point) and a
// distance (from the aim point to the camera).

import { MOUNTAIN_3D } from "./settings";
import type { Point3, TerrainInfo } from "./terrainFiles";

const RADIANS_PER_DEGREE = Math.PI / 180;
const FULL_TURN_DEG = 360;
const HALF_TURN_DEG = 180;

export interface Ground {
  info: TerrainInfo;
  heights: Float32Array; // meters, row 0 north, column 0 west
}

export interface View {
  heading: number;
  tilt: number;
  distance: number;
}

export interface ZoomRange {
  closest: number;
  opening: number;
}

const clamp = (value: number, low: number, high: number): number =>
  Math.min(high, Math.max(low, value));
const sinOf = (degrees: number): number => Math.sin(degrees * RADIANS_PER_DEGREE);
const cosOf = (degrees: number): number => Math.cos(degrees * RADIANS_PER_DEGREE);
const degreesOf = (radians: number): number => radians / RADIANS_PER_DEGREE;

// --- The ground ------------------------------------------------------------

// Bilinear height at (x, z) in model space; 0 outside the circle, where
// nothing is drawn.
export function groundHeightAt(ground: Ground, x: number, z: number): number {
  const { info, heights } = ground;
  if (Math.hypot(x, z) > info.circleRadiusM) return 0;
  const colAt = (x + info.center.east - info.bounds.west) / info.cellM - 0.5;
  const rowAt = (info.bounds.north - (info.center.north - z)) / info.cellM - 0.5;
  const col = clamp(Math.floor(colAt), 0, info.columns - 2);
  const row = clamp(Math.floor(rowAt), 0, info.rows - 2);
  const across = clamp(colAt - col, 0, 1);
  const down = clamp(rowAt - row, 0, 1);
  const heightOf = (atRow: number, atCol: number): number =>
    heights[atRow * info.columns + atCol] ?? 0;
  const top = heightOf(row, col) * (1 - across) + heightOf(row, col + 1) * across;
  const bottom = heightOf(row + 1, col) * (1 - across) + heightOf(row + 1, col + 1) * across;
  return top * (1 - down) + bottom * down;
}

// --- The camera ------------------------------------------------------------

export function normalizeHeading(heading: number): number {
  return ((heading % FULL_TURN_DEG) + FULL_TURN_DEG) % FULL_TURN_DEG;
}

// The camera's place for a view: on a circle around the aim point, aimM
// above the mountain's center (the config's page.aim_height_m).
export function cameraPosition(view: View, aimM: number): Point3 {
  const across = view.distance * cosOf(view.tilt);
  return {
    x: across * sinOf(view.heading),
    y: aimM + view.distance * sinOf(view.tilt),
    z: -across * cosOf(view.heading),
  };
}

// The opening view: from the still's viewpoint direction and height, a little
// closer, so the 3D view opens where the still is.
export function openingView(info: TerrainInfo, aimM: number): View {
  const east = info.viewpoint.east - info.center.east;
  const north = info.viewpoint.north - info.center.north;
  const far = Math.hypot(east, north);
  const rise = info.viewpoint.eyeM - aimM;
  return {
    heading: normalizeHeading(degreesOf(Math.atan2(east, north))),
    tilt: Math.max(MOUNTAIN_3D.TILT_MIN_DEG, degreesOf(Math.atan2(rise, far))),
    distance: MOUNTAIN_3D.OPENING_CLOSER * Math.hypot(far, rise),
  };
}

// CSS pixels per unit of tangent, so the 3D view keeps the still's vertical
// scale: the still's height spans the same angle as in the still.
export function stillFocalPx(stillHeightPx: number, stillAspect: number, wideDeg: number): number {
  const tanHalfTall = Math.tan((wideDeg / 2) * RADIANS_PER_DEGREE) / stillAspect;
  return stillHeightPx / (2 * tanHalfTall);
}

// The closest the camera may come: where a photo pixel covers
// CLOSEST_CSS_PX_PER_PHOTO_PX screen pixels at the aim point, and never
// farther than the opening view (zoom only goes in).
export function closestDistance(focalPx: number, openingDistance: number): number {
  const limit = (focalPx * MOUNTAIN_3D.PHOTO_CELL_M) / MOUNTAIN_3D.CLOSEST_CSS_PX_PER_PHOTO_PX;
  return Math.min(openingDistance, limit);
}

const TILT_STEPS = Math.round(
  (MOUNTAIN_3D.TILT_MAX_DEG - MOUNTAIN_3D.TILT_MIN_DEG) / MOUNTAIN_3D.TILT_SEARCH_STEP_DEG,
);

// The lowest tilt that keeps the camera GROUND_CLEARANCE_M above the ground
// beneath it, so it never looks out from inside a ridge.
export function lowestTilt(
  ground: Ground,
  heading: number,
  distance: number,
  aimM: number,
): number {
  for (let step = 0; step < TILT_STEPS; step++) {
    const tilt = MOUNTAIN_3D.TILT_MIN_DEG + step * MOUNTAIN_3D.TILT_SEARCH_STEP_DEG;
    const camera = cameraPosition({ heading, tilt, distance }, aimM);
    const floor = groundHeightAt(ground, camera.x, camera.z) + MOUNTAIN_3D.GROUND_CLEARANCE_M;
    if (camera.y >= floor) return tilt;
  }
  return MOUNTAIN_3D.TILT_MAX_DEG;
}

// A view kept inside the limits: any heading, distance between the closest
// and the opening view, tilt between the lowest safe tilt and TILT_MAX_DEG.
export function settleView(view: View, ground: Ground, zoom: ZoomRange, aimM: number): View {
  const heading = normalizeHeading(view.heading);
  const distance = clamp(view.distance, zoom.closest, zoom.opening);
  const lowest = lowestTilt(ground, heading, distance, aimM);
  const tilt = clamp(view.tilt, lowest, MOUNTAIN_3D.TILT_MAX_DEG);
  return { heading, tilt, distance };
}

// The shorter way round from one heading to another, in degrees (-180 to 180).
export function headingTurn(from: number, to: number): number {
  return normalizeHeading(to - from + HALF_TURN_DEG) - HALF_TURN_DEG;
}

// A view part of the way between two, for the zoom and reset buttons: the
// heading the short way round, the distance by ratio so the zoom feels even.
export function viewBetween(from: View, to: View, share: number): View {
  return {
    heading: normalizeHeading(from.heading + headingTurn(from.heading, to.heading) * share),
    tilt: from.tilt + (to.tilt - from.tilt) * share,
    distance: from.distance * (to.distance / from.distance) ** share,
  };
}

export const easeOut = (share: number): number => 1 - (1 - share) ** 3;

// --- Which side it is seen from --------------------------------------------

const COMPASS_WORDS = [
  "north",
  "north-northeast",
  "northeast",
  "east-northeast",
  "east",
  "east-southeast",
  "southeast",
  "south-southeast",
  "south",
  "south-southwest",
  "southwest",
  "west-southwest",
  "west",
  "west-northwest",
  "northwest",
  "north-northwest",
] as const;
const COMPASS_STEP_DEG = FULL_TURN_DEG / COMPASS_WORDS.length;

export function compassWord(heading: number): string {
  const index = Math.round(normalizeHeading(heading) / COMPASS_STEP_DEG) % COMPASS_WORDS.length;
  return COMPASS_WORDS[index] ?? COMPASS_WORDS[0];
}

// --- Touch: turning the mountain or scrolling the page ----------------------

export const TOUCH_INTENT = {
  UNDECIDED: "undecided",
  TURN: "turn",
  PAGE: "page",
  PINCH: "pinch",
  TILT: "tilt",
} as const;
export type TouchIntent = (typeof TOUCH_INTENT)[keyof typeof TOUCH_INTENT];

// One finger: once it has moved TOUCH_SLOP_PX, mostly sideways turns the
// mountain and mostly up or down belongs to the page (which the browser is
// already scrolling, under touch-action: pan-y) for the rest of the touch.
export function oneFingerIntent(dx: number, dy: number): TouchIntent {
  if (Math.hypot(dx, dy) < MOUNTAIN_3D.TOUCH_SLOP_PX) return TOUCH_INTENT.UNDECIDED;
  return Math.abs(dx) > Math.abs(dy) ? TOUCH_INTENT.TURN : TOUCH_INTENT.PAGE;
}

// Two fingers: spreading or pinching zooms; moving up or down together tilts,
// when two finger tilt is on.
export function twoFingerIntent(
  spreadMoved: number,
  middleMoved: number,
  twoFingerTilt: boolean,
): TouchIntent {
  if (Math.max(spreadMoved, middleMoved) < MOUNTAIN_3D.TOUCH_SLOP_PX) return TOUCH_INTENT.UNDECIDED;
  return twoFingerTilt && middleMoved > spreadMoved ? TOUCH_INTENT.TILT : TOUCH_INTENT.PINCH;
}
