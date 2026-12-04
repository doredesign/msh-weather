// The header's satellite view: fetches this run's satellite.json, and once its
// image has loaded, shows the photo in place of the drawn skyline with the
// passes it is from and its credit. Before the refresh has published a view
// (the file is missing) the drawing stays; any other failure keeps the drawing
// and is reported, since it means the file or the page is wrong.

import { dataUrl } from "../lib/pageText";
import {
  satelliteCredit,
  satelliteDateLine,
  satelliteImageUrl,
  type SatelliteSummary,
  toSatelliteSummary,
} from "../lib/satelliteView";
import { DATA_FILE } from "../lib/settings";
import { byId, byIdOf } from "./dom";

const NOT_PUBLISHED_YET = 404;

async function fetchSummary(baseUrl: string): Promise<SatelliteSummary | null> {
  const response = await fetch(dataUrl(baseUrl, DATA_FILE.SATELLITE), { cache: "no-store" });
  if (response.status === NOT_PUBLISHED_YET) return null;
  if (!response.ok) {
    throw new Error(`Fetching ${DATA_FILE.SATELLITE}: HTTP ${String(response.status)}`);
  }
  const body: unknown = await response.json();
  return toSatelliteSummary(body);
}

async function showSatelliteView(baseUrl: string): Promise<void> {
  const summary = await fetchSummary(baseUrl);
  if (summary === null) return;
  const image = byIdOf("satellite-image", HTMLImageElement);
  image.width = summary.width;
  image.height = summary.height;
  image.src = satelliteImageUrl(baseUrl, summary);
  await image.decode();
  byId("satellite-dates").textContent = satelliteDateLine(summary);
  byId("satellite-credit").textContent = satelliteCredit(summary);
  // The drawing is an SVG element, which has no hidden property.
  byId("skyline").toggleAttribute("hidden", true);
  byId("satellite").hidden = false;
}

export function loadSatelliteView(baseUrl: string): void {
  showSatelliteView(baseUrl).catch(reportError);
}
