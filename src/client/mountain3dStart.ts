// Starts the header's 3D satellite view once the page's data has drawn
// (plan 03). The still stays first paint and the fallback: without WebGL 2,
// without a published top-down photo, or on any failure, nothing changes. On
// success the 3D view fades in over the still from the same viewpoint, and
// the sky bar (routes, zoom, back to the start) appears. Routes are off when
// the page opens (Peter, 2026-12-04).

import type { PageMountain } from "../lib/pageMountain";
import { dataUrl } from "../lib/pageText";
import type { SatelliteMap, SatelliteSummary } from "../lib/satelliteView";
import type { RouteLayer } from "../lib/settings";
import { MOUNTAIN_3D, ROUTE_LAYERS, SATELLITE_MAP_FILE } from "../lib/settings";
import { byId, byIdOf } from "./dom";
import type { Mountain3d } from "./mountain3dView";

const KEY_ESCAPE = "Escape";
const ARIA_EXPANDED = "aria-expanded";
const READY = "ready";
const WEBGL2 = "webgl2";

function hasWebGl2(): boolean {
  return document.createElement("canvas").getContext(WEBGL2) !== null;
}

function photoFor(summary: SatelliteSummary): SatelliteMap | undefined {
  const isSmall = window.innerWidth < MOUNTAIN_3D.SMALL_PHOTO_BELOW_PX;
  const wanted = isSmall ? SATELLITE_MAP_FILE.SMALL : SATELLITE_MAP_FILE.LARGE;
  return summary.maps.find((map) => map.image === wanted) ?? summary.maps[0];
}

function isRouteLayer(value: string | undefined): value is RouteLayer {
  return ROUTE_LAYERS.some((layer) => layer === value);
}

// Each line's color is its swatch's, as the theme draws it.
function swatchColors(): Map<RouteLayer, string> {
  const colors = new Map<RouteLayer, string>();
  for (const swatch of document.querySelectorAll<HTMLElement>("[data-route-swatch]")) {
    const layer = swatch.dataset["routeSwatch"];
    if (isRouteLayer(layer)) colors.set(layer, getComputedStyle(swatch).backgroundColor);
  }
  return colors;
}

function wireRoutesList(mountain: Mountain3d): void {
  const button = byId("routes-button");
  const panel = byId("routes-panel");
  const credit = byId("routes-credit");
  const setOpen = (isOpen: boolean): void => {
    panel.hidden = !isOpen;
    button.setAttribute(ARIA_EXPANDED, String(isOpen));
  };
  button.addEventListener("click", () => {
    setOpen(panel.hidden === true);
  });
  // On the document: Safari does not focus a checkbox on a click, so the key
  // may not come from inside the list.
  document.addEventListener("keydown", (event) => {
    if (event.key !== KEY_ESCAPE || panel.hidden === true) return;
    setOpen(false);
    button.focus();
  });
  document.addEventListener("click", (event) => {
    const target = event.target;
    if (target instanceof Node && !panel.contains(target) && !button.contains(target))
      setOpen(false);
  });
  const boxes = [...panel.querySelectorAll<HTMLInputElement>("input[data-layer]")];
  for (const box of boxes) {
    box.addEventListener("change", () => {
      const layer = box.dataset["layer"];
      if (isRouteLayer(layer)) mountain.setLayer(layer, box.checked);
      credit.hidden = !boxes.some((each) => each.checked);
    });
  }
}

function wireSkyBar(mountain: Mountain3d): void {
  byId("zoom-in").addEventListener("click", mountain.zoomIn);
  byId("zoom-out").addEventListener("click", mountain.zoomOut);
  byId("view-reset").addEventListener("click", mountain.reset);
  wireRoutesList(mountain);
  byId("mountain-controls").hidden = false;
}

// Whose ground, and how the 3D view opens on it (pageMountain.ts).
type Mountain3dFraming = Pick<PageMountain, "id" | "aimHeightM" | "openingCloser">;

async function start(
  baseUrl: string,
  mountain3d: Mountain3dFraming,
  summary: SatelliteSummary,
): Promise<void> {
  const photo = photoFor(summary);
  if (photo === undefined || !hasWebGl2()) return;
  const host = byId("mountain-3d");
  const { mountMountain3d } = await import("./mountain3dView");
  const mountain = await mountMountain3d({
    host,
    slot: byId("satellite-slot"),
    baseUrl,
    mountainId: mountain3d.id,
    aimM: mountain3d.aimHeightM,
    openingCloser: mountain3d.openingCloser,
    photoUrl: dataUrl(baseUrl, mountain3d.id, photo.image),
    stillAspect: summary.width / summary.height,
    colors: swatchColors(),
    hasRoutes: true,
  });
  host.style.transitionDuration = `${String(MOUNTAIN_3D.CROSS_FADE_MS)}ms`;
  host.classList.remove("opacity-0");
  byIdOf("satellite-image", HTMLImageElement).classList.add("opacity-0");
  host.dataset["state"] = READY;
  byId("satellite").dataset["mountain3d"] = READY;
  wireSkyBar(mountain);
}

export function startMountain3d(
  baseUrl: string,
  mountain3d: Mountain3dFraming,
  summary: SatelliteSummary | null,
): void {
  if (summary === null) return;
  start(baseUrl, mountain3d, summary).catch((error: unknown) => {
    byId("mountain-3d").replaceChildren();
    reportError(error);
  });
}
