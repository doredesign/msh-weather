// The 3D satellite view's scene (plan 03): the ground as one mesh with the
// top-down photo laid on it, unlit, since the photo already carries the day's
// real sun and shade, and the routes as ribbons laid on it. Only ground within
// the circle is drawn, and its outer band is blurred (Peter's pick) so the edge
// of the map goes soft instead of ending in a hard line. Model space: x east and
// z south of the mountain's fitted center, y up, in meters.

import * as THREE from "three";

import type { Ground } from "../lib/mountain3d";
import type { RouteLayer } from "../lib/settings";
import { MOUNTAIN_3D, ROUTE_LIFT_M, ROUTE_WIDTH_PX } from "../lib/settings";
import type { Point3, Route } from "../lib/terrainFiles";

const VERTEX_SHADER = /* glsl */ `
  varying vec2 vUv;
  varying vec2 vGround;
  void main() {
    vUv = uv;
    vGround = position.xz;
    gl_Position = projectionMatrix * modelViewMatrix * vec4(position, 1.0);
  }
`;

const FRAGMENT_SHADER = /* glsl */ `
  uniform sampler2D photo;
  uniform float radius;
  uniform float bandWidth;
  uniform float edgeSmooth;
  uniform float blurBias;
  varying vec2 vUv;
  varying vec2 vGround;
  void main() {
    float fromCenter = length(vGround);
    if (fromCenter > radius) discard;
    float band = smoothstep(radius - bandWidth, radius, fromCenter);
    vec4 color = texture2D(photo, vUv, band * blurBias);
    // The photo is transparent black outside the circle; blurred levels near
    // the edge average that black in, so divide it back out.
    vec3 ground = color.rgb / max(color.a, 0.001);
    float alpha = 1.0 - smoothstep(radius - edgeSmooth, radius, fromCenter);
    if (alpha < 0.004) discard;
    gl_FragColor = vec4(ground, alpha);
  }
`;

// Each route is a ribbon: two vertices per point, pushed apart on screen by
// this shader so the line is the same width at any zoom.
const ROUTE_VERTEX_SHADER = /* glsl */ `
  attribute vec3 prev;
  attribute vec3 next;
  attribute float side;
  uniform float widthPx;   // device pixels
  uniform vec2 resolution; // device pixels
  vec2 onScreen(vec4 clip) {
    return clip.xy / clip.w * resolution * 0.5;
  }
  void main() {
    mat4 toClip = projectionMatrix * modelViewMatrix;
    vec4 here = toClip * vec4(position, 1.0);
    vec2 at = onScreen(here);
    vec2 back = at - onScreen(toClip * vec4(prev, 1.0));
    vec2 ahead = onScreen(toClip * vec4(next, 1.0)) - at;
    vec2 dir = length(back) < 1e-4 ? ahead : (length(ahead) < 1e-4 ? back : normalize(back) + normalize(ahead));
    dir = length(dir) < 1e-4 ? vec2(1.0, 0.0) : normalize(dir);
    vec2 across = vec2(-dir.y, dir.x);
    here.xy += across * side * widthPx / resolution * here.w;
    gl_Position = here;
  }
`;

const ROUTE_FRAGMENT_SHADER = /* glsl */ `
  uniform vec3 color;
  void main() {
    gl_FragColor = vec4(color, 1.0);
  }
`;

const ROUTE_RENDER_ORDER = 2;
const XYZ = 3;

export interface Scene3d {
  scene: THREE.Scene;
  routeLines: Map<RouteLayer, THREE.Mesh>;
  routeMaterials: THREE.ShaderMaterial[];
}

// --- The ground -------------------------------------------------------------

function groundVertices(ground: Ground): THREE.BufferGeometry {
  const { info, heights } = ground;
  const { west, south, east, north } = info.bounds;
  const count = info.columns * info.rows;
  const positions = new Float32Array(count * XYZ);
  const uvs = new Float32Array(count * 2);
  for (let row = 0; row < info.rows; row++) {
    for (let col = 0; col < info.columns; col++) {
      const index = row * info.columns + col;
      const easting = west + (col + 0.5) * info.cellM;
      const northing = north - (row + 0.5) * info.cellM;
      const height = heights[index] ?? 0;
      positions.set(
        [easting - info.center.east, height, info.center.north - northing],
        index * XYZ,
      );
      uvs.set([(easting - west) / (east - west), (northing - south) / (north - south)], index * 2);
    }
  }
  const geometry = new THREE.BufferGeometry();
  geometry.setAttribute("position", new THREE.BufferAttribute(positions, XYZ));
  geometry.setAttribute("uv", new THREE.BufferAttribute(uvs, 2));
  return geometry;
}

// The cells inside the circle, from the middle out, so the soft rim is drawn
// after the ground it lies over.
function cellsInside(ground: Ground): number[] {
  const { info } = ground;
  const reach = info.circleRadiusM + info.cellM * 1.5;
  const rings: number[][] = [];
  for (let row = 0; row < info.rows - 1; row++) {
    for (let col = 0; col < info.columns - 1; col++) {
      const x = info.bounds.west + (col + 1) * info.cellM - info.center.east;
      const z = info.center.north - (info.bounds.north - (row + 1) * info.cellM);
      const fromCenter = Math.hypot(x, z);
      if (fromCenter > reach) continue;
      const ring = Math.floor(fromCenter / info.cellM);
      (rings[ring] ??= []).push(row * info.columns + col);
    }
  }
  return rings.flat();
}

function groundGeometry(ground: Ground): THREE.BufferGeometry {
  const geometry = groundVertices(ground);
  const cells = cellsInside(ground);
  const index = new Uint32Array(cells.length * 6);
  const columns = ground.info.columns;
  cells.forEach((topLeft, cell) => {
    const topRight = topLeft + 1;
    const bottomLeft = topLeft + columns;
    const bottomRight = bottomLeft + 1;
    index.set([topLeft, bottomLeft, topRight, topRight, bottomLeft, bottomRight], cell * 6);
  });
  geometry.setIndex(new THREE.BufferAttribute(index, 1));
  return geometry;
}

function groundMaterial(ground: Ground, photo: THREE.Texture): THREE.ShaderMaterial {
  return new THREE.ShaderMaterial({
    uniforms: {
      photo: { value: photo },
      radius: { value: ground.info.circleRadiusM },
      bandWidth: { value: MOUNTAIN_3D.EDGE_BAND_M },
      edgeSmooth: { value: MOUNTAIN_3D.EDGE_SMOOTH_M },
      blurBias: { value: MOUNTAIN_3D.BLUR_MAX_BIAS },
    },
    vertexShader: VERTEX_SHADER,
    fragmentShader: FRAGMENT_SHADER,
    transparent: true,
  });
}

// --- The routes -------------------------------------------------------------

function lifted(line: Point3[], index: number): number[] {
  const point = line[Math.min(line.length - 1, Math.max(0, index))] ?? { x: 0, y: 0, z: 0 };
  return [point.x, point.y + ROUTE_LIFT_M, point.z];
}

function ribbonGeometry(lines: Point3[][]): THREE.BufferGeometry {
  const count = lines.reduce((sum, line) => sum + line.length * 2, 0);
  const position = new Float32Array(count * XYZ);
  const prev = new Float32Array(count * XYZ);
  const next = new Float32Array(count * XYZ);
  const side = new Float32Array(count);
  const index: number[] = [];
  let vertex = 0;
  for (const line of lines) {
    for (let at = 0; at < line.length; at++) {
      for (const sign of [-1, 1]) {
        position.set(lifted(line, at), vertex * XYZ);
        prev.set(lifted(line, at - 1), vertex * XYZ);
        next.set(lifted(line, at + 1), vertex * XYZ);
        side[vertex] = sign;
        vertex++;
      }
      if (at > 0)
        index.push(vertex - 4, vertex - 3, vertex - 2, vertex - 3, vertex - 1, vertex - 2);
    }
  }
  const geometry = new THREE.BufferGeometry();
  geometry.setAttribute("position", new THREE.BufferAttribute(position, XYZ));
  geometry.setAttribute("prev", new THREE.BufferAttribute(prev, XYZ));
  geometry.setAttribute("next", new THREE.BufferAttribute(next, XYZ));
  geometry.setAttribute("side", new THREE.BufferAttribute(side, 1));
  geometry.setIndex(index);
  return geometry;
}

function routeMaterial(color: string, widthPx: number): THREE.ShaderMaterial {
  return new THREE.ShaderMaterial({
    uniforms: {
      color: { value: new THREE.Color(color) },
      cssWidthPx: { value: widthPx },
      widthPx: { value: widthPx },
      resolution: { value: new THREE.Vector2(1, 1) },
    },
    vertexShader: ROUTE_VERTEX_SHADER,
    fragmentShader: ROUTE_FRAGMENT_SHADER,
    transparent: true,
    depthWrite: false,
    side: THREE.DoubleSide, // a ribbon's winding on screen depends on which way the line runs
  });
}

// One mesh per layer, hidden until its box is ticked. `colors` are the routes
// list's swatches, so each line matches its swatch and the theme stays the one
// home of the colors.
function routeMeshes(
  routes: Route[],
  colors: Map<RouteLayer, string>,
): Map<RouteLayer, THREE.Mesh> {
  const byLayer = new Map<RouteLayer, Point3[][]>();
  for (const route of routes) {
    byLayer.set(route.layer, [...(byLayer.get(route.layer) ?? []), ...route.lines]);
  }
  const meshes = new Map<RouteLayer, THREE.Mesh>();
  for (const [layer, lines] of byLayer) {
    const color = colors.get(layer);
    if (color === undefined)
      throw new Error(`Drawing the routes: no swatch for the layer ${layer}`);
    const mesh = new THREE.Mesh(ribbonGeometry(lines), routeMaterial(color, ROUTE_WIDTH_PX[layer]));
    mesh.renderOrder = ROUTE_RENDER_ORDER;
    mesh.frustumCulled = false;
    mesh.visible = false;
    meshes.set(layer, mesh);
  }
  return meshes;
}

export function buildScene(
  ground: Ground,
  photo: THREE.Texture,
  routes: Route[],
  colors: Map<RouteLayer, string>,
): Scene3d {
  const scene = new THREE.Scene();
  scene.add(new THREE.Mesh(groundGeometry(ground), groundMaterial(ground, photo)));
  const routeLines = routeMeshes(routes, colors);
  for (const line of routeLines.values()) scene.add(line);
  const routeMaterials = [...routeLines.values()].map(
    (line) => line.material as THREE.ShaderMaterial,
  );
  return { scene, routeLines, routeMaterials };
}
