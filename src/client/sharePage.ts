// The share image's page (src/pages/share.astro, plan 07): loads this run's
// data and satellite.json, writes the words, draws the 3D view from its
// opening view with no routes, waits for the fonts, then sets <html
// data-share> to ready. Any failure, WebGL 2 missing included, sets it to
// failed with the reason, so scripts/share-image.mjs never publishes a
// picture of something else.

import { keyed } from "../lib/dataShapes";
import { mainPark } from "../lib/pageMountain";
import { dataUrl } from "../lib/pageText";
import { type SatelliteSummary, toSatelliteSummary } from "../lib/satelliteView";
import { DATA_FILE, SATELLITE_MAP_FILE } from "../lib/settings";
import { shareImageText } from "../lib/shareImage";
import { SHARE_IMAGE } from "../lib/shareImageSettings";
import { byId } from "./dom";
import { loadPageData, readPageMountain } from "./pageData";

const WEBGL2 = "webgl2";
const BASE_URL = import.meta.env.BASE_URL;
// The share image's mountain, from the page's JSON island (share.astro).
const MOUNTAIN = readPageMountain();

async function fetchSummary(): Promise<SatelliteSummary> {
  const response = await fetch(dataUrl(BASE_URL, MOUNTAIN.id, DATA_FILE.SATELLITE), {
    cache: "no-store",
  });
  if (!response.ok) {
    throw new Error(`Fetching ${DATA_FILE.SATELLITE}: HTTP ${String(response.status)}`);
  }
  const body: unknown = await response.json();
  return toSatelliteSummary(body);
}

async function drawShareImage(): Promise<void> {
  if (document.createElement("canvas").getContext(WEBGL2) === null) {
    throw new Error("Drawing the share image: this browser has no WebGL 2");
  }
  const [page, summary] = await Promise.all([loadPageData(MOUNTAIN.id), fetchSummary()]);
  const park = keyed(page.data.parks, mainPark(MOUNTAIN).key, "data.json parks");
  const text = shareImageText(park, page.data.generated_utc, summary);
  byId("share-place").textContent = text.place;
  byId("share-depth").textContent = text.depth;
  byId("share-unit").textContent = text.unit;
  byId("share-verdict").textContent = text.verdict;
  byId("share-refreshed").textContent = text.refreshed;
  byId("share-credit").textContent = text.credit;

  const slot = byId("share-slot");
  slot.style.aspectRatio = `${String(summary.width)} / ${String(summary.height)}`;
  const { mountMountain3d } = await import("./mountain3dView");
  await mountMountain3d({
    host: byId("mountain-3d"),
    slot,
    baseUrl: BASE_URL,
    mountainId: MOUNTAIN.id,
    aimM: MOUNTAIN.aimHeightM,
    openingCloser: MOUNTAIN.openingCloser,
    photoUrl: dataUrl(BASE_URL, MOUNTAIN.id, SATELLITE_MAP_FILE.LARGE),
    stillAspect: summary.width / summary.height,
    colors: new Map(),
    hasRoutes: false,
  });
  await document.fonts.ready;
}

const root = document.documentElement;
drawShareImage()
  .then(() => {
    root.setAttribute(SHARE_IMAGE.STATE_ATTRIBUTE, SHARE_IMAGE.READY);
  })
  .catch((error: unknown) => {
    root.setAttribute(SHARE_IMAGE.ERROR_ATTRIBUTE, String(error));
    root.setAttribute(SHARE_IMAGE.STATE_ATTRIBUTE, SHARE_IMAGE.FAILED);
    reportError(error);
  });
