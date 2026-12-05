// The checks a mountain's 3D view files must pass before they are uploaded to
// the R2 bucket (plan 08, stage B2). They ran as unit tests on the files while
// the files were in git; now src/scripts/ground/uploadGround.ts runs them, and
// refuses to upload files that fail.

import { type Ground, groundHeightAt } from "./mountain3d";
import { ROUTE_LAYER } from "./settings";
import type { Route } from "./terrainFiles";

export const TERRAIN_CHECK = {
  // The ground at the center must stand this far above the ground near the
  // circle's edge, every way round: a flipped or shifted heightmap fails.
  CENTER_ABOVE_EDGE_M: 500,
  EDGE_INSET_M: 100,
  // A route point may sit this far off the ground, and this far outside the circle.
  ON_GROUND_M: 15,
  OUTSIDE_SLACK_M: 1,
} as const;

// North, east, south, west, in model space (x east, z south).
const EDGE_DIRECTIONS: readonly (readonly [number, number])[] = [
  [0, -1],
  [1, 0],
  [0, 1],
  [-1, 0],
];

function centerProblems(ground: Ground): string[] {
  const center = groundHeightAt(ground, 0, 0);
  const reach = ground.info.circleRadiusM - TERRAIN_CHECK.EDGE_INSET_M;
  return EDGE_DIRECTIONS.flatMap(([x, z]) => {
    const edge = groundHeightAt(ground, x * reach, z * reach);
    if (center - edge >= TERRAIN_CHECK.CENTER_ABOVE_EDGE_M) return [];
    const where = `${String(Math.round(x * reach))} m east, ${String(Math.round(z * reach))} m south`;
    return [
      `the ground at the center (${String(Math.round(center))} m) is not ${String(TERRAIN_CHECK.CENTER_ABOVE_EDGE_M)} m above the edge at ${where} (${String(Math.round(edge))} m)`,
    ];
  });
}

function pointProblems(ground: Ground, route: Route): string[] {
  const radius = ground.info.circleRadiusM;
  return route.lines.flat().flatMap((point) => {
    const out = Math.hypot(point.x, point.z);
    if (out > radius + TERRAIN_CHECK.OUTSIDE_SLACK_M) {
      return [
        `${route.name}: a point ${String(Math.round(out))} m from the center, outside the circle`,
      ];
    }
    // Lines are cut exactly at the circle, where the ground reads as outside.
    if (out >= radius - TERRAIN_CHECK.OUTSIDE_SLACK_M) return [];
    const gap = Math.abs(point.y - groundHeightAt(ground, point.x, point.z));
    return gap < TERRAIN_CHECK.ON_GROUND_M
      ? []
      : [`${route.name}: a point ${String(Math.round(gap))} m off the ground`];
  });
}

// A climbing route stops at its top, not down in a crater beyond it.
function climbProblems(route: Route): string[] {
  if (route.layer !== ROUTE_LAYER.CLIMBING) return [];
  return route.lines.flatMap((line, index) => {
    const top = Math.max(...line.map((point) => point.y));
    const ends = [line[0]?.y, line.at(-1)?.y];
    return ends.includes(top)
      ? []
      : [`${route.name}, line ${String(index)}: does not end at its top`];
  });
}

export function terrainProblems(ground: Ground, routes: readonly Route[]): string[] {
  return [
    ...centerProblems(ground),
    ...routes.flatMap((route) => [...pointProblems(ground, route), ...climbProblems(route)]),
  ];
}
