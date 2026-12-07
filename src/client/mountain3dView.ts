// The header's satellite view in 3D (plan 03, ADR-0012), loaded only when the
// view starts, so three.js never weighs on the page's first load. It draws
// the fixed ground and routes (public/terrain/) with the refresh's top-down
// photo laid on it, circling the mountain's fitted center with no panning, and
// keeps the still's scale so it opens where the still is. All the limits come
// from src/lib/mountain3d.ts; the gestures from mountain3dGestures.ts.

import * as THREE from "three";

import type { Ground, View, ZoomRange } from "../lib/mountain3d";
import {
  cameraPosition,
  closestDistance,
  compassWord,
  easeOut,
  openingView,
  settleView,
  stillFocalPx,
  viewBetween,
} from "../lib/mountain3d";
import type { RouteLayer } from "../lib/settings";
import { MOUNTAIN_3D, STILL_WIDE_DEG, TERRAIN_FILE, terrainDirectory } from "../lib/settings";
import { decodeHeights, parseRoutes, parseTerrainInfo, type Route } from "../lib/terrainFiles";
import { wireGestures } from "./mountain3dGestures";
import { buildScene, type Scene3d } from "./mountain3dScene";

const RADIANS_PER_DEGREE = Math.PI / 180;
const REDUCED_MOTION = "(prefers-reduced-motion: reduce)";
const UNIFORM = { RESOLUTION: "resolution", CSS_WIDTH: "cssWidthPx", WIDTH: "widthPx" } as const;

export interface Mountain3dOptions {
  host: HTMLElement; // the canvas's box: HEADROOM taller than the slot, its bottom on the slot's
  slot: HTMLElement; // the still's box
  baseUrl: string;
  // Whose terrain to draw: terrain/<id>/ under the base.
  mountainId: string;
  // The height the camera circles and aims at over the center (pageMountain.ts).
  aimM: number;
  // The opening view's distance, as a share of the still's (pageMountain.ts).
  openingCloser: number;
  photoUrl: string;
  stillAspect: number; // the still's width over its height
  colors: Map<RouteLayer, string>;
  // False for the share image (plan 07): no routes are fetched or drawn.
  hasRoutes: boolean;
}

export interface Mountain3d {
  zoomIn: () => void;
  zoomOut: () => void;
  reset: () => void;
  setLayer: (layer: RouteLayer, isShown: boolean) => void;
}

interface Files {
  ground: Ground;
  routes: Route[];
  photo: THREE.Texture;
}

async function fetchOk(url: string): Promise<Response> {
  const response = await fetch(url);
  if (!response.ok) throw new Error(`Fetching ${url}: HTTP ${String(response.status)}`);
  return response;
}

async function loadFiles(options: Mountain3dOptions): Promise<Files> {
  const terrainUrl = (name: string): string =>
    `${options.baseUrl}${terrainDirectory(options.mountainId)}${name}`;
  const fetchJson = async (name: string): Promise<unknown> => {
    const response = await fetchOk(terrainUrl(name));
    return (await response.json()) as unknown;
  };
  const [infoRaw, heightBytes, routes, photo] = await Promise.all([
    fetchJson(TERRAIN_FILE.INFO),
    fetchOk(terrainUrl(TERRAIN_FILE.HEIGHTS)).then((response) => response.arrayBuffer()),
    options.hasRoutes ? fetchJson(TERRAIN_FILE.ROUTES).then(parseRoutes) : Promise.resolve([]),
    new THREE.TextureLoader().loadAsync(options.photoUrl),
  ]);
  photo.minFilter = THREE.LinearMipmapLinearFilter;
  const info = parseTerrainInfo(infoRaw);
  return { ground: { info, heights: decodeHeights(heightBytes, info) }, routes, photo };
}

function makeCanvas(host: HTMLElement): HTMLCanvasElement {
  const canvas = document.createElement("canvas");
  canvas.className = "block h-full w-full touch-pan-y outline-none";
  canvas.tabIndex = 0;
  canvas.setAttribute("role", "application");
  canvas.setAttribute(
    "aria-label",
    "Mount St. Helens in 3D. Drag sideways, or press the left and right arrow keys, to turn it.",
  );
  host.append(canvas);
  return canvas;
}

class MountainStage implements Mountain3d {
  private readonly renderer: THREE.WebGLRenderer;
  private readonly camera = new THREE.PerspectiveCamera(
    10,
    1,
    MOUNTAIN_3D.NEAR_M,
    MOUNTAIN_3D.FAR_M,
  );
  private readonly scene: Scene3d;
  private readonly opening: View;
  private zoom: ZoomRange;
  private view: View;
  private frame = 0;
  private animation = 0;

  constructor(
    private readonly options: Mountain3dOptions,
    private readonly ground: Ground,
    files: Files,
  ) {
    const canvas = makeCanvas(options.host);
    this.renderer = new THREE.WebGLRenderer({ canvas, antialias: true, alpha: true });
    this.renderer.setClearColor(0x000000, 0);
    this.renderer.setPixelRatio(Math.min(window.devicePixelRatio, MOUNTAIN_3D.MAX_PIXEL_RATIO));
    const photo = files.photo;
    photo.anisotropy = this.renderer.capabilities.getMaxAnisotropy();
    this.scene = buildScene(ground, photo, files.routes, options.colors);
    this.opening = openingView(ground.info, options.aimM, options.openingCloser);
    this.zoom = { closest: this.opening.distance, opening: this.opening.distance };
    this.view = { ...this.opening };
    wireGestures(canvas, {
      stop: () => {
        this.stopAnimation();
      },
      turnBy: (degrees) => {
        this.moveTo({ ...this.view, heading: this.view.heading + degrees });
      },
      tiltBy: (degrees) => {
        this.moveTo({ ...this.view, tilt: this.view.tilt + degrees });
      },
      zoomBy: (factor) => {
        this.moveTo({ ...this.view, distance: this.view.distance / factor });
      },
      turnSmoothly: (degrees) => {
        this.animateTo({ ...this.view, heading: this.view.heading + degrees });
      },
    });
  }

  // Fits the canvas to its box, keeping the still's vertical scale with the
  // aim point where the still has it, and sets the zoom limit from the
  // photo's detail. False while the box has no size.
  fit(): boolean {
    const { host, slot, stillAspect } = this.options;
    const width = host.clientWidth;
    const height = host.clientHeight;
    if (width === 0 || height === 0) return false;
    this.renderer.setSize(width, height, false);
    this.fitRoutes();
    const still = slot.clientHeight;
    const focal = stillFocalPx(still, stillAspect, STILL_WIDE_DEG);
    const aimY = height - still * (1 - MOUNTAIN_3D.AIM_IN_STILL);
    const full = 2 * Math.max(aimY, height - aimY);
    this.camera.fov = (2 * Math.atan(full / 2 / focal)) / RADIANS_PER_DEGREE;
    this.camera.aspect = width / full;
    this.camera.setViewOffset(width, full, 0, full / 2 - aimY, width, height);
    this.camera.updateProjectionMatrix();
    this.zoom = {
      closest: closestDistance(focal, this.opening.distance),
      opening: this.opening.distance,
    };
    return true;
  }

  // The route ribbons' widths are in device pixels.
  private fitRoutes(): void {
    const buffer = this.renderer.getDrawingBufferSize(new THREE.Vector2());
    const ratio = this.renderer.getPixelRatio();
    for (const material of this.scene.routeMaterials) {
      const uniforms = material.uniforms;
      (uniforms[UNIFORM.RESOLUTION]?.value as THREE.Vector2).copy(buffer);
      const width = uniforms[UNIFORM.WIDTH];
      if (width) width.value = (uniforms[UNIFORM.CSS_WIDTH]?.value as number) * ratio;
    }
  }

  draw(): void {
    this.frame = 0;
    const at = cameraPosition(this.view, this.options.aimM);
    this.camera.position.set(at.x, at.y, at.z);
    this.camera.lookAt(0, this.options.aimM, 0);
    this.renderer.render(this.scene.scene, this.camera);
    // For the browser tests: which side, how far tilted, how far zoomed.
    const data = this.options.host.dataset;
    data["from"] = compassWord(this.view.heading);
    data["heading"] = this.view.heading.toFixed(1);
    data["tilt"] = this.view.tilt.toFixed(1);
    data["zoom"] = (this.opening.distance / this.view.distance).toFixed(3);
  }

  settle(): void {
    this.view = settleView(this.view, this.ground, this.zoom, this.options.aimM);
  }

  private moveTo(next: View): void {
    this.view = settleView(next, this.ground, this.zoom, this.options.aimM);
    if (this.frame === 0) {
      this.frame = requestAnimationFrame(() => {
        this.draw();
      });
    }
  }

  private stopAnimation(): void {
    cancelAnimationFrame(this.animation);
    this.animation = 0;
  }

  private animateTo(target: View): void {
    this.stopAnimation();
    const from = { ...this.view };
    const goal = settleView(target, this.ground, this.zoom, this.options.aimM);
    const began = performance.now();
    const isReduced = window.matchMedia(REDUCED_MOTION).matches;
    const step = (now: number): void => {
      const share = isReduced ? 1 : Math.min(1, (now - began) / MOUNTAIN_3D.ANIMATE_MS);
      this.moveTo(viewBetween(from, goal, easeOut(share)));
      this.animation = share < 1 ? requestAnimationFrame(step) : 0;
    };
    this.animation = requestAnimationFrame(step);
  }

  zoomIn(): void {
    this.animateTo({ ...this.view, distance: this.view.distance / MOUNTAIN_3D.ZOOM_STEP });
  }

  zoomOut(): void {
    this.animateTo({ ...this.view, distance: this.view.distance * MOUNTAIN_3D.ZOOM_STEP });
  }

  reset(): void {
    this.animateTo(this.opening);
  }

  setLayer(layer: RouteLayer, isShown: boolean): void {
    const line = this.scene.routeLines.get(layer);
    if (line) line.visible = isShown;
    const shown = [...this.scene.routeLines]
      .filter(([, each]) => each.visible)
      .map(([name]) => name);
    this.options.host.dataset["layers"] = shown.join(" ");
    this.moveTo(this.view);
  }
}

// Draws the first frame before resolving, so the caller can fade it in over
// the still with nothing missing. Throws on any failure; the still stays.
export async function mountMountain3d(options: Mountain3dOptions): Promise<Mountain3d> {
  const files = await loadFiles(options);
  // Colors stay as the photo's and the swatches' sRGB values end to end:
  // nothing is lit, so nothing is converted.
  THREE.ColorManagement.enabled = false;
  const stage = new MountainStage(options, files.ground, files);
  if (!stage.fit()) throw new Error("Starting the 3D view: its box has no size");
  stage.settle();
  stage.draw();
  new ResizeObserver(() => {
    if (stage.fit()) {
      stage.settle();
      stage.draw();
    }
  }).observe(options.slot);
  return {
    zoomIn: () => {
      stage.zoomIn();
    },
    zoomOut: () => {
      stage.zoomOut();
    },
    reset: () => {
      stage.reset();
    },
    setLayer: (layer, isShown) => {
      stage.setLayer(layer, isShown);
    },
  };
}
