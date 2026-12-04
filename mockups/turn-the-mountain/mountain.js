// Plan 03 stage A: the header's mountain in 3D, for Peter to try by hand.
//
// The 30 m heightmap from scripts/msh-terrain.py drawn as one mesh with the
// top-down satellite composite (../satellite-test/map.png) laid on it, unlit,
// since the photo already carries the day's real sun and shade. The camera
// circles the mountain's fitted center; there is no panning. Only ground within
// the circle (terrain.json, circle_radius_m) is drawn, and its edge is softened
// by a blur (Peter's pick, the default), a fade into the header's own sky
// colors, or both. The Forest Service's trails and roads (routes.json) can be
// laid on it by layer.
//
// Gestures: the canvas has touch-action: pan-y, so a vertical swipe belongs to
// the browser and scrolls the page. One finger sideways turns. Two fingers pinch
// to zoom, and (when twoFingerTilt is on) a two finger drag up or down tilts. A
// mouse drag turns and tilts. The wheel scrolls the page; only Ctrl or Cmd with
// the wheel, or a trackpad pinch, zooms. Arrow keys turn when it has focus.

import * as THREE from "three";

// --- Settings, all in one place, for Peter to settle by eye -----------------

export const EDGE = { FADE: "fade", BLUR: "blur", BOTH: "both", NONE: "none" };

const FILES = {
  TERRAIN: "terrain.json",
  HEIGHTS: "heightmap.u16",
  PHOTO: "../satellite-test/map.png",
  ROUTES: "routes.json",
};
const DECIMETERS_PER_METER = 10;

const FADE_WIDTH_M = 1500; // the fade and the blur use this outer band of the circle
const EDGE_SMOOTH_M = 60; // with blur alone, the last few meters still soften the cut
const BLUR_MAX_BIAS = 4.5; // texture detail level dropped at the very edge (2^4.5 = 22x softer)
const HAZE_MAX = 0.3; // how much of the sky's color the farthest ground takes on
const HAZE_NEAR_M = 14_000; // haze starts at this distance from the eye
const HAZE_FAR_M = 30_000; // and is full at this distance

// The still's framing: 1600 x 302 px (the pipeline's satellite.webp, 8 rows of
// sky), 32 degrees wide (MSH_SCENE), from the viewpoint at 1,000 m. The opening view keeps its direction and vertical
// scale, a little closer.
const STILL_ASPECT = 1600 / 302;
const STILL_WIDE_DEG = 32;
const OPENING_CLOSER = 0.84; // the opening view's distance, as a share of the still's
const AIM_HEIGHT_M = 1450; // the camera circles and aims at this height over the center
const AIM_IN_STILL = 0.5; // where the aim point sits, down the still-sized box
export const HEADROOM = 0.6; // canvas height above the still-sized box, as a share of it

const TILT_MIN_DEG = 1;
const TILT_MAX_DEG = 35;
const PHOTO_CELL_M = 10;
const CLOSEST_CSS_PX_PER_PHOTO_PX = 2; // zoom stops when a photo pixel covers this many CSS pixels at the aim point
const GROUND_CLEARANCE_M = 150;
const NEAR_M = 50;
const FAR_M = 90_000;

const TURN_DEG_PER_PX = 0.3;
const TILT_DEG_PER_PX = 0.15;
const TOUCH_TILT_DEG_PER_PX = 0.25;
const KEY_TURN_DEG = 6;
const ZOOM_STEP = 1.35;
const WHEEL_ZOOM_PER_DELTA = 0.006;
const WHEEL_DELTA_CAP = 60;
const TOUCH_SLOP_PX = 8;
const ANIMATE_MS = 420;
const MAX_PIXEL_RATIO = 2;

// The header's gradient (src/components/SiteHeader.astro) and the page's snow,
// for the haze: distant ground takes on the color of the sky right behind it.
const SKY_STOPS = [
  [0, "#1c1842"],
  [0.4, "#2d2670"],
  [0.76, "#5a3a8c"],
  [0.91, "#b4628e"],
  [1, "#f3b2a8"],
];
const SNOW = "#f3f7fa";
const SNOW_FROM_SLOT_TOP = 0.66; // the header puts the page's snow behind the slot's lower third

const COMPASS = ["N", "NNE", "NE", "ENE", "E", "ESE", "SE", "SSE", "S", "SSW", "SW", "WSW", "W", "WNW", "NW", "NNW"];
const COMPASS_WORDS = {
  N: "north", NNE: "north-northeast", NE: "northeast", ENE: "east-northeast",
  E: "east", ESE: "east-southeast", SE: "southeast", SSE: "south-southeast",
  S: "south", SSW: "south-southwest", SW: "southwest", WSW: "west-southwest",
  W: "west", WNW: "west-northwest", NW: "northwest", NNW: "north-northwest",
};
export function compassWord(bearingDeg) {
  return COMPASS_WORDS[COMPASS[Math.round((((bearingDeg % 360) + 360) % 360) / 22.5) % 16]];
}

// The routes (routes.json, from the Forest Service): lines on the ground, the
// same width on screen at any zoom, with a dark outline so they read on snow and
// on forest, hidden where a ridge is in front of them.
export const LAYER = { CLIMBING: "climbing", LOOWIT: "loowit", ROADS: "roads", TRAILS: "trails" };
export const SEASON = { WINTER: "winter", CLIMBING: "climbing" };
const ROUTE_GROUP = {
  CLIMBING_WINTER: "climbing-winter",
  CLIMBING_SUMMER: "climbing-summer",
  LOOWIT: "loowit",
  ROADS: "roads",
  TRAILS: "trails",
};
const ROUTE_STYLE = {
  [ROUTE_GROUP.CLIMBING_WINTER]: { color: "#ff3860", widthPx: 3.5 },
  [ROUTE_GROUP.CLIMBING_SUMMER]: { color: "#ff3860", widthPx: 3.5 },
  [ROUTE_GROUP.LOOWIT]: { color: "#22d3ee", widthPx: 3 },
  [ROUTE_GROUP.ROADS]: { color: "#e8a400", widthPx: 3 },
  [ROUTE_GROUP.TRAILS]: { color: "#c9a0dc", widthPx: 2.5 },
};
const ROUTE_OUTLINE = { color: "#0d1b2a", extraPx: 2.5, opacity: 0.85 };
const ROUTE_LIFT_M = 10; // above the ground, so the line is not lost in it
const OUTLINE_ORDER = 1;
const LINE_ORDER = 2;

function routeGroupShown(group, layers, season) {
  if (group === ROUTE_GROUP.CLIMBING_WINTER) return layers.has(LAYER.CLIMBING) && season === SEASON.WINTER;
  if (group === ROUTE_GROUP.CLIMBING_SUMMER) return layers.has(LAYER.CLIMBING) && season === SEASON.CLIMBING;
  return layers.has(group);
}

const DEG = Math.PI / 180;
const clamp = (value, low, high) => Math.min(high, Math.max(low, value));

// --- Shaders --------------------------------------------------------------

const VERTEX_SHADER = /* glsl */ `
  varying vec2 vUv;
  varying vec2 vGround;
  varying float vDistance;
  void main() {
    vUv = uv;
    vGround = position.xz;
    vec4 world = modelMatrix * vec4(position, 1.0);
    vDistance = distance(world.xyz, cameraPosition);
    gl_Position = projectionMatrix * viewMatrix * world;
  }
`;

const FRAGMENT_SHADER = /* glsl */ `
  uniform sampler2D photo;
  uniform float radius;
  uniform float fadeWidth;
  uniform float edgeSmooth;
  uniform float fadeOn;
  uniform float blurOn;
  uniform float blurBias;
  uniform float hazeMax;
  uniform float hazeNear;
  uniform float hazeFar;
  uniform vec3 sky[5];
  uniform float skyAt[5];
  uniform vec3 snow;
  uniform float canvasTop;     // CSS px from the header's top to the canvas's top
  uniform float headerHeight;  // CSS px
  uniform float canvasHeight;  // CSS px
  uniform float snowTop;       // CSS px from the canvas's top to where the page's snow starts
  uniform float pixelRatio;
  varying vec2 vUv;
  varying vec2 vGround;
  varying float vDistance;

  vec3 behind(float y) {
    if (y > snowTop) return snow;
    float t = clamp((canvasTop + y) / headerHeight, 0.0, 1.0);
    vec3 color = sky[0];
    for (int i = 1; i < 5; i++) {
      float s = clamp((t - skyAt[i - 1]) / (skyAt[i] - skyAt[i - 1]), 0.0, 1.0);
      color = t >= skyAt[i - 1] ? mix(sky[i - 1], sky[i], s) : color;
    }
    return color;
  }

  void main() {
    float r = length(vGround);
    if (r > radius) discard;
    float band = smoothstep(radius - fadeWidth, radius, r);
    vec3 color = texture2D(photo, vUv, blurOn * band * blurBias).rgb;
    float y = canvasHeight - gl_FragCoord.y / pixelRatio;
    float haze = fadeOn * hazeMax * smoothstep(hazeNear, hazeFar, vDistance);
    color = mix(color, behind(y), haze);
    float alpha = fadeOn > 0.5 ? 1.0 - band : 1.0 - smoothstep(radius - edgeSmooth, radius, r);
    if (alpha < 0.004) discard;
    gl_FragColor = vec4(color, alpha);
  }
`;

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
    vec2 s = onScreen(here);
    vec2 back = s - onScreen(toClip * vec4(prev, 1.0));
    vec2 ahead = onScreen(toClip * vec4(next, 1.0)) - s;
    vec2 dir = length(back) < 1e-4 ? ahead : (length(ahead) < 1e-4 ? back : normalize(back) + normalize(ahead));
    dir = length(dir) < 1e-4 ? vec2(1.0, 0.0) : normalize(dir);
    vec2 across = vec2(-dir.y, dir.x);
    here.xy += across * side * widthPx / resolution * here.w;
    gl_Position = here;
  }
`;

const ROUTE_FRAGMENT_SHADER = /* glsl */ `
  uniform vec3 color;
  uniform float opacity;
  void main() {
    gl_FragColor = vec4(color, opacity);
  }
`;

// One ribbon per line: two vertices per point, pushed apart on screen by the shader.
function ribbonGeometry(lines) {
  const count = lines.reduce((sum, line) => sum + line.length * 2, 0);
  const position = new Float32Array(count * 3);
  const prev = new Float32Array(count * 3);
  const next = new Float32Array(count * 3);
  const side = new Float32Array(count);
  const index = [];
  let v = 0;
  for (const line of lines) {
    const point = (i) => {
      const [x, z, y] = line[Math.min(line.length - 1, Math.max(0, i))];
      return [x, y + ROUTE_LIFT_M, z];
    };
    for (let i = 0; i < line.length; i++) {
      for (const s of [-1, 1]) {
        position.set(point(i), v * 3);
        prev.set(point(i - 1), v * 3);
        next.set(point(i + 1), v * 3);
        side[v] = s;
        v++;
      }
      if (i > 0) {
        const a = v - 4;
        index.push(a, a + 1, a + 2, a + 1, a + 3, a + 2);
      }
    }
  }
  const geometry = new THREE.BufferGeometry();
  geometry.setAttribute("position", new THREE.BufferAttribute(position, 3));
  geometry.setAttribute("prev", new THREE.BufferAttribute(prev, 3));
  geometry.setAttribute("next", new THREE.BufferAttribute(next, 3));
  geometry.setAttribute("side", new THREE.BufferAttribute(side, 1));
  geometry.setIndex(index);
  return geometry;
}

function routeMaterial(color, widthPx, opacity) {
  return new THREE.ShaderMaterial({
    uniforms: {
      color: { value: new THREE.Color(color) },
      opacity: { value: opacity },
      widthPx: { value: widthPx },
      cssWidthPx: { value: widthPx },
      resolution: { value: new THREE.Vector2(1, 1) },
    },
    vertexShader: ROUTE_VERTEX_SHADER,
    fragmentShader: ROUTE_FRAGMENT_SHADER,
    transparent: true,
    depthWrite: false,
    side: THREE.DoubleSide, // a ribbon's winding on screen depends on which way the line runs
  });
}

// Each route group as two meshes: the dark outline, then the color on top.
function routeMeshes(routes) {
  const byGroup = new Map();
  for (const route of routes.routes) {
    if (!byGroup.has(route.layer)) byGroup.set(route.layer, []);
    byGroup.get(route.layer).push(...route.lines);
  }
  const meshes = new Map();
  for (const [group, lines] of byGroup) {
    const style = ROUTE_STYLE[group];
    if (!style) throw new Error(`${FILES.ROUTES}: no style for the layer ${group}`);
    const geometry = ribbonGeometry(lines);
    const outline = new THREE.Mesh(
      geometry,
      routeMaterial(ROUTE_OUTLINE.color, style.widthPx + 2 * ROUTE_OUTLINE.extraPx, ROUTE_OUTLINE.opacity),
    );
    const line = new THREE.Mesh(geometry, routeMaterial(style.color, style.widthPx, 1));
    outline.renderOrder = OUTLINE_ORDER;
    line.renderOrder = LINE_ORDER;
    outline.frustumCulled = false;
    line.frustumCulled = false;
    meshes.set(group, [outline, line]);
  }
  return meshes;
}

// --- The ground -----------------------------------------------------------

async function loadGround(base) {
  const url = (name) => new URL(name, base).href;
  const [info, heightBytes, photo] = await Promise.all([
    fetch(url(FILES.TERRAIN)).then((r) => {
      if (!r.ok) throw new Error(`loading ${FILES.TERRAIN}: ${r.status}`);
      return r.json();
    }),
    fetch(url(FILES.HEIGHTS)).then((r) => {
      if (!r.ok) throw new Error(`loading ${FILES.HEIGHTS}: ${r.status}`);
      return r.arrayBuffer();
    }),
    new THREE.TextureLoader().loadAsync(url(FILES.PHOTO)),
  ]);
  const { columns, rows, cell_m: cell } = info.heightmap;
  const raw = new DataView(heightBytes);
  if (raw.byteLength !== columns * rows * 2) {
    throw new Error(`${FILES.HEIGHTS} has ${raw.byteLength} bytes, expected ${columns * rows * 2}`);
  }
  const heights = new Float32Array(columns * rows);
  for (let i = 0; i < heights.length; i++) heights[i] = raw.getUint16(i * 2, true) / DECIMETERS_PER_METER;
  return { info, heights, columns, rows, cell, photo };
}

// Model space: x east and z south of the fitted center, y up, all in meters.
function groundMesh(ground) {
  const { info, heights, columns, rows, cell } = ground;
  const { west, south, east, north } = info.bounds;
  const center = info.center;
  const radius = info.circle_radius_m;
  const positions = new Float32Array(columns * rows * 3);
  const uvs = new Float32Array(columns * rows * 2);
  for (let r = 0; r < rows; r++) {
    for (let c = 0; c < columns; c++) {
      const i = r * columns + c;
      const e = west + (c + 0.5) * cell;
      const n = north - (r + 0.5) * cell;
      positions.set([e - center.east, heights[i], center.north - n], i * 3);
      uvs.set([(e - west) / (east - west), (n - south) / (north - south)], i * 2);
    }
  }
  // Quads inside the circle, drawn from the middle out, so the faded rim is
  // drawn after the ground it fades over.
  const reach = radius + cell * 1.5;
  const bins = new Map();
  for (let r = 0; r < rows - 1; r++) {
    for (let c = 0; c < columns - 1; c++) {
      const x = west + (c + 1) * cell - center.east;
      const z = center.north - (north - (r + 1) * cell);
      const d = Math.hypot(x, z);
      if (d > reach) continue;
      const bin = Math.floor(d / cell);
      if (!bins.has(bin)) bins.set(bin, []);
      bins.get(bin).push(r * columns + c);
    }
  }
  const quads = [...bins.keys()].sort((a, b) => a - b).flatMap((bin) => bins.get(bin));
  const index = new Uint32Array(quads.length * 6);
  quads.forEach((a, q) => {
    const b = a + 1;
    const c = a + columns;
    const d = c + 1;
    index.set([a, c, b, b, c, d], q * 6);
  });
  const geometry = new THREE.BufferGeometry();
  geometry.setAttribute("position", new THREE.BufferAttribute(positions, 3));
  geometry.setAttribute("uv", new THREE.BufferAttribute(uvs, 2));
  geometry.setIndex(new THREE.BufferAttribute(index, 1));
  return geometry;
}

function groundHeightAt(ground, x, z) {
  const { info, heights, columns, rows, cell } = ground;
  if (Math.hypot(x, z) > info.circle_radius_m) return 0;
  const col = (x + info.center.east - info.bounds.west) / cell - 0.5;
  const row = (info.bounds.north - (info.center.north - z)) / cell - 0.5;
  const c = clamp(Math.floor(col), 0, columns - 2);
  const r = clamp(Math.floor(row), 0, rows - 2);
  const tc = clamp(col - c, 0, 1);
  const tr = clamp(row - r, 0, 1);
  const at = (rr, cc) => heights[rr * columns + cc];
  const top = at(r, c) * (1 - tc) + at(r, c + 1) * tc;
  const bottom = at(r + 1, c) * (1 - tc) + at(r + 1, c + 1) * tc;
  return top * (1 - tr) + bottom * tr;
}

// --- The view -------------------------------------------------------------

/**
 * Draws the mountain into `host` (absolutely placed, HEADROOM taller than
 * `slot`, its bottom on the slot's bottom). `slot` is the still-sized box,
 * 1600:302 with the header's minimum height. Returns the controls.
 *
 * With `fixedView` (a camera from framing.json: model position, yaw_deg,
 * pitch_deg and wide_deg) the camera stays put and `host` is the slot itself:
 * the camera distance comparison.
 */
export async function mountMountain({
  host,
  slot,
  header,
  edge = EDGE.BLUR,
  twoFingerTilt = true,
  fixedView = null,
  startView = {},
  onView = () => {},
}) {
  const [ground, routes] = await Promise.all([
    loadGround(import.meta.url),
    fixedView
      ? null
      : fetch(new URL(FILES.ROUTES, import.meta.url)).then((r) => {
          if (!r.ok) throw new Error(`loading ${FILES.ROUTES}: ${r.status}`);
          return r.json();
        }),
  ]);
  const { info } = ground;

  const canvas = document.createElement("canvas");
  canvas.className = "block h-full w-full touch-pan-y outline-none";
  canvas.tabIndex = 0;
  canvas.setAttribute("role", "application");
  canvas.setAttribute(
    "aria-label",
    "Mount St. Helens in 3D. Drag sideways or press the left and right arrow keys to turn it.",
  );
  host.append(canvas);

  const renderer = new THREE.WebGLRenderer({ canvas, antialias: true, alpha: true, premultipliedAlpha: true });
  renderer.setClearColor(0x000000, 0);
  renderer.setPixelRatio(Math.min(window.devicePixelRatio, MAX_PIXEL_RATIO));

  const photo = ground.photo;
  photo.anisotropy = renderer.capabilities.getMaxAnisotropy();
  photo.generateMipmaps = true;
  photo.minFilter = THREE.LinearMipmapLinearFilter;

  const uniforms = {
    photo: { value: photo },
    radius: { value: info.circle_radius_m },
    fadeWidth: { value: FADE_WIDTH_M },
    edgeSmooth: { value: EDGE_SMOOTH_M },
    fadeOn: { value: 1 },
    blurOn: { value: 0 },
    blurBias: { value: BLUR_MAX_BIAS },
    hazeMax: { value: HAZE_MAX },
    hazeNear: { value: HAZE_NEAR_M },
    hazeFar: { value: HAZE_FAR_M },
    sky: { value: SKY_STOPS.map(([, hex]) => new THREE.Vector3(...new THREE.Color(hex).toArray())) },
    skyAt: { value: SKY_STOPS.map(([at]) => at) },
    snow: { value: new THREE.Vector3(...new THREE.Color(SNOW).toArray()) },
    canvasTop: { value: 0 },
    headerHeight: { value: 1 },
    canvasHeight: { value: 1 },
    snowTop: { value: 1 },
    pixelRatio: { value: renderer.getPixelRatio() },
  };
  function applyEdge(mode) {
    uniforms.fadeOn.value = mode === EDGE.FADE || mode === EDGE.BOTH ? 1 : 0;
    uniforms.blurOn.value = mode === EDGE.BLUR || mode === EDGE.BOTH ? 1 : 0;
  }
  applyEdge(edge);
  // Colors stay as the photo's sRGB values end to end: nothing is lit or converted.
  THREE.ColorManagement.enabled = false;
  for (const u of [uniforms.sky.value, [uniforms.snow.value]].flat()) {
    const c = new THREE.Color().setRGB(u.x, u.y, u.z);
    u.set(c.r, c.g, c.b);
  }
  const material = new THREE.ShaderMaterial({
    uniforms,
    vertexShader: VERTEX_SHADER,
    fragmentShader: FRAGMENT_SHADER,
    transparent: true,
  });
  const scene = new THREE.Scene();
  scene.add(new THREE.Mesh(groundMesh(ground), material));
  const routeParts = routes ? routeMeshes(routes) : new Map();
  const routeMaterials = [...routeParts.values()].flat().map((mesh) => mesh.material);
  for (const [outline, line] of routeParts.values()) {
    outline.visible = false;
    line.visible = false;
    scene.add(outline, line);
  }
  const shownLayers = new Set();
  let season = SEASON.WINTER;
  function showRoutes() {
    for (const [group, meshes] of routeParts) {
      for (const mesh of meshes) mesh.visible = routeGroupShown(group, shownLayers, season);
    }
  }
  const camera = new THREE.PerspectiveCamera(10, 1, NEAR_M, FAR_M);

  // The opening view: from the still's viewpoint direction, a little closer.
  const toViewpointE = info.viewpoint.east - info.center.east;
  const toViewpointN = info.viewpoint.north - info.center.north;
  const viewpointFar = Math.hypot(toViewpointE, toViewpointN);
  const opening = {
    heading: ((Math.atan2(toViewpointE, toViewpointN) / DEG) + 360) % 360,
    tilt: Math.max(TILT_MIN_DEG, Math.atan2(info.viewpoint.eye_m - AIM_HEIGHT_M, viewpointFar) / DEG),
    distance: OPENING_CLOSER * Math.hypot(viewpointFar, AIM_HEIGHT_M - info.viewpoint.eye_m),
  };
  const start = { ...opening, ...startView };
  const view = { ...start };
  let closest = opening.distance;

  function lowestTilt(heading, distance) {
    for (let tilt = TILT_MIN_DEG; tilt < TILT_MAX_DEG; tilt += 0.5) {
      const across = distance * Math.cos(tilt * DEG);
      const x = across * Math.sin(heading * DEG);
      const z = -across * Math.cos(heading * DEG);
      const y = AIM_HEIGHT_M + distance * Math.sin(tilt * DEG);
      if (y >= groundHeightAt(ground, x, z) + GROUND_CLEARANCE_M) return tilt;
    }
    return TILT_MAX_DEG;
  }

  function settle() {
    view.heading = ((view.heading % 360) + 360) % 360;
    view.distance = clamp(view.distance, closest, opening.distance);
    view.tilt = clamp(view.tilt, lowestTilt(view.heading, view.distance), TILT_MAX_DEG);
  }

  let frame = 0;
  function draw() {
    frame = 0;
    const across = view.distance * Math.cos(view.tilt * DEG);
    if (fixedView) {
      const { x, y, z } = fixedView.model;
      const yaw = fixedView.yaw_deg * DEG;
      const pitch = fixedView.pitch_deg * DEG;
      camera.position.set(x, y, z);
      camera.lookAt(
        x + Math.sin(yaw) * Math.cos(pitch),
        y + Math.sin(pitch),
        z - Math.cos(yaw) * Math.cos(pitch),
      );
    } else {
      camera.position.set(
        across * Math.sin(view.heading * DEG),
        AIM_HEIGHT_M + view.distance * Math.sin(view.tilt * DEG),
        -across * Math.cos(view.heading * DEG),
      );
      camera.lookAt(0, AIM_HEIGHT_M, 0);
    }
    renderer.render(scene, camera);
    onView({
      from: compassWord(view.heading),
      heading: view.heading,
      tilt: view.tilt,
      distanceKm: view.distance / 1000,
      zoom: opening.distance / view.distance,
      maxZoom: opening.distance / closest,
    });
  }
  function redraw() {
    settle();
    if (!frame) frame = requestAnimationFrame(draw);
  }

  function resize() {
    const width = host.clientWidth;
    const height = host.clientHeight;
    const still = slot.clientHeight;
    if (!width || !height) return;
    renderer.setSize(width, height, false);
    uniforms.pixelRatio.value = renderer.getPixelRatio();
    const buffer = renderer.getDrawingBufferSize(new THREE.Vector2());
    for (const routeMaterial of routeMaterials) {
      routeMaterial.uniforms.resolution.value.copy(buffer);
      routeMaterial.uniforms.widthPx.value = routeMaterial.uniforms.cssWidthPx.value * renderer.getPixelRatio();
    }
    // The still's vertical scale: its 302 px height spans this many degrees.
    const wide = fixedView ? fixedView.wide_deg : STILL_WIDE_DEG;
    const tanHalfTall = Math.tan((wide / 2) * DEG) / STILL_ASPECT;
    const focal = still / (2 * tanHalfTall); // CSS px per unit of tangent
    if (fixedView) {
      camera.fov = (2 * Math.atan(height / 2 / focal)) / DEG;
      camera.aspect = width / height;
      camera.clearViewOffset();
    } else {
      const aimY = height - still * (1 - AIM_IN_STILL);
      const full = 2 * Math.max(aimY, height - aimY);
      camera.fov = (2 * Math.atan(full / 2 / focal)) / DEG;
      camera.aspect = width / full;
      camera.setViewOffset(width, full, 0, full / 2 - aimY, width, height);
    }
    camera.updateProjectionMatrix();
    closest = Math.min(opening.distance, (focal * PHOTO_CELL_M) / CLOSEST_CSS_PX_PER_PHOTO_PX);
    const hostBox = host.getBoundingClientRect();
    const headerBox = header.getBoundingClientRect();
    uniforms.canvasTop.value = hostBox.top - headerBox.top;
    uniforms.headerHeight.value = headerBox.height;
    uniforms.canvasHeight.value = height;
    uniforms.snowTop.value = height - still * (1 - SNOW_FROM_SLOT_TOP);
    redraw();
  }
  new ResizeObserver(resize).observe(slot);
  resize();

  // --- Moving it ------------------------------------------------------------

  let animation = 0;
  function stopAnimation() {
    cancelAnimationFrame(animation);
    animation = 0;
  }
  function animateTo(target) {
    stopAnimation();
    const reduce = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
    const start = { ...view };
    const turn = ((target.heading - start.heading + 540) % 360) - 180;
    const began = performance.now();
    const step = (now) => {
      const t = reduce ? 1 : Math.min(1, (now - began) / ANIMATE_MS);
      const ease = 1 - (1 - t) ** 3;
      view.heading = start.heading + turn * ease;
      view.tilt = start.tilt + (target.tilt - start.tilt) * ease;
      view.distance = start.distance * (target.distance / start.distance) ** ease;
      redraw();
      animation = t < 1 ? requestAnimationFrame(step) : 0;
    };
    animation = requestAnimationFrame(step);
  }
  function zoomBy(factor) {
    const distance = clamp(view.distance / factor, closest, opening.distance);
    animateTo({ ...view, distance });
  }

  // Mouse and pen: drag turns and tilts.
  let dragging = null;
  canvas.addEventListener("pointerdown", (event) => {
    if (event.pointerType === "touch" || event.button !== 0) return;
    stopAnimation();
    dragging = { x: event.clientX, y: event.clientY, id: event.pointerId };
    canvas.setPointerCapture(event.pointerId);
  });
  canvas.addEventListener("pointermove", (event) => {
    if (!dragging || event.pointerId !== dragging.id) return;
    view.heading += (event.clientX - dragging.x) * TURN_DEG_PER_PX;
    view.tilt += (event.clientY - dragging.y) * TILT_DEG_PER_PX;
    dragging.x = event.clientX;
    dragging.y = event.clientY;
    redraw();
  });
  const endDrag = () => {
    dragging = null;
  };
  canvas.addEventListener("pointerup", endDrag);
  canvas.addEventListener("pointercancel", endDrag);

  // Touch: the browser owns vertical swipes (touch-action: pan-y). A one
  // finger move that starts mostly sideways turns; one that starts mostly up
  // or down is the page's, and is left alone to the end. Two fingers pinch to
  // zoom, or, with two finger tilt on, drag up or down together to tilt.
  const MODE = { ONE: "one?", TWO: "two?", TURN: "turn", PAGE: "page", PINCH: "pinch", TILT: "tilt" };
  let touch = null;
  function touchState(event) {
    const [a, b] = event.touches;
    if (!b) return { count: 1, x: a.clientX, y: a.clientY, spread: 0 };
    return {
      count: 2,
      x: (a.clientX + b.clientX) / 2,
      y: (a.clientY + b.clientY) / 2,
      spread: Math.hypot(a.clientX - b.clientX, a.clientY - b.clientY),
    };
  }
  function beginTouch(event) {
    if (event.touches.length === 0 || event.touches.length > 2) {
      touch = null;
      return;
    }
    const now = touchState(event);
    touch = { start: now, last: now, mode: now.count === 1 ? MODE.ONE : MODE.TWO };
  }
  function onTouchStart(event) {
    stopAnimation();
    beginTouch(event);
  }
  function onTouchMove(event) {
    if (!touch) return;
    const now = touchState(event);
    if (now.count !== touch.start.count) {
      beginTouch(event);
      return;
    }
    if (touch.mode === MODE.ONE) {
      const dx = now.x - touch.start.x;
      const dy = now.y - touch.start.y;
      if (Math.hypot(dx, dy) < TOUCH_SLOP_PX) return;
      touch.mode = Math.abs(dx) > Math.abs(dy) ? MODE.TURN : MODE.PAGE;
    }
    if (touch.mode === MODE.TWO) {
      if (twoFingerTilt && event.cancelable) event.preventDefault();
      const spreadMoved = Math.abs(now.spread - touch.start.spread);
      const middleMoved = Math.abs(now.y - touch.start.y);
      if (Math.max(spreadMoved, middleMoved) < TOUCH_SLOP_PX) return;
      touch.mode = twoFingerTilt && middleMoved > spreadMoved ? MODE.TILT : MODE.PINCH;
    }
    if (touch.mode === MODE.TURN) view.heading += (now.x - touch.last.x) * TURN_DEG_PER_PX;
    if (touch.mode === MODE.PINCH && now.spread > 0) view.distance *= touch.last.spread / now.spread;
    if (touch.mode === MODE.TILT) view.tilt += (now.y - touch.last.y) * TOUCH_TILT_DEG_PER_PX;
    if (twoFingerTilt && now.count === 2 && event.cancelable) event.preventDefault();
    touch.last = now;
    if (touch.mode !== MODE.PAGE) redraw();
  }
  function onTouchEnd(event) {
    if (event.touches.length === 0) touch = null;
    else beginTouch(event);
  }
  // Passive listeners never hold up the page's scroll. Two finger tilt needs
  // to stop the page scrolling under two fingers, so it needs a non-passive
  // touchmove; that is the trade Peter is testing.
  function listenToTouch() {
    const passive = { passive: !twoFingerTilt };
    canvas.addEventListener("touchstart", onTouchStart, passive);
    canvas.addEventListener("touchmove", onTouchMove, passive);
    canvas.addEventListener("touchend", onTouchEnd);
    canvas.addEventListener("touchcancel", onTouchEnd);
  }
  function stopListeningToTouch() {
    canvas.removeEventListener("touchstart", onTouchStart, { passive: !twoFingerTilt });
    canvas.removeEventListener("touchmove", onTouchMove, { passive: !twoFingerTilt });
    canvas.removeEventListener("touchend", onTouchEnd);
    canvas.removeEventListener("touchcancel", onTouchEnd);
  }
  listenToTouch();

  // The wheel scrolls the page. Ctrl or Cmd with the wheel zooms; so does a
  // trackpad pinch, which Chrome and Firefox send as Ctrl and wheel and Safari
  // sends as gesture events.
  let safariPinch = null;
  canvas.addEventListener(
    "wheel",
    (event) => {
      if (!(event.ctrlKey || event.metaKey) || safariPinch) return;
      event.preventDefault();
      stopAnimation();
      const delta = clamp(event.deltaY, -WHEEL_DELTA_CAP, WHEEL_DELTA_CAP);
      view.distance *= Math.exp(delta * WHEEL_ZOOM_PER_DELTA);
      redraw();
    },
    { passive: false },
  );
  canvas.addEventListener("gesturestart", (event) => {
    event.preventDefault();
    safariPinch = touch ? null : { distance: view.distance };
  });
  canvas.addEventListener("gesturechange", (event) => {
    event.preventDefault();
    if (!safariPinch) return;
    view.distance = safariPinch.distance / event.scale;
    redraw();
  });
  canvas.addEventListener("gestureend", (event) => {
    event.preventDefault();
    safariPinch = null;
  });

  canvas.addEventListener("keydown", (event) => {
    const turn = { ArrowLeft: -KEY_TURN_DEG, ArrowRight: KEY_TURN_DEG }[event.key];
    if (turn === undefined) return;
    event.preventDefault();
    animateTo({ ...view, heading: view.heading + turn });
  });

  return {
    canvas,
    zoomIn: () => zoomBy(ZOOM_STEP),
    zoomOut: () => zoomBy(1 / ZOOM_STEP),
    reset: () => animateTo(start),
    showOpening: () => animateTo(opening),
    setLayer(layer, on) {
      if (on) shownLayers.add(layer);
      else shownLayers.delete(layer);
      showRoutes();
      redraw();
    },
    setSeason(next) {
      season = next;
      showRoutes();
      redraw();
    },
    setEdge(mode) {
      applyEdge(mode);
      redraw();
    },
    setTwoFingerTilt(on) {
      stopListeningToTouch();
      twoFingerTilt = on;
      listenToTouch();
    },
    view: () => ({ ...view }),
    setView(next) {
      Object.assign(view, next);
      redraw();
    },
  };
}
