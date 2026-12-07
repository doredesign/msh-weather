// The header's satellite view. The photo is a plain image in the page, the
// view the refresh last published, so it shows as soon as it downloads. This
// adds what needs satellite.json: which passes it is from, the credit with
// their year, and a note when no newer view has been published for a while.
// Only when no view has ever been published (the image is missing) does the
// drawn skyline take its place. A file that fails its check is reported, and
// the photo stays with its credit's plain wording.

import { dataUrl } from "../lib/pageText";
import {
  satelliteCredit,
  satelliteDateLine,
  satelliteStaleNote,
  type SatelliteSummary,
  toSatelliteSummary,
} from "../lib/satelliteView";
import { DATA_FILE } from "../lib/settings";
import { byId, byIdOf } from "./dom";

const NOT_PUBLISHED_YET = 404;

function showDrawingInstead(): void {
  byId("satellite").hidden = true;
  byId("skyline").hidden = false;
}

function watchForMissingImage(): void {
  const image = byIdOf("satellite-image", HTMLImageElement);
  const hasFailed = image.complete && image.naturalWidth === 0;
  if (hasFailed) showDrawingInstead();
  else image.addEventListener("error", showDrawingInstead, { once: true });
}

async function fetchSummary(baseUrl: string, mountainId: string): Promise<SatelliteSummary | null> {
  const response = await fetch(dataUrl(baseUrl, mountainId, DATA_FILE.SATELLITE), {
    cache: "no-store",
  });
  if (response.status === NOT_PUBLISHED_YET) return null;
  if (!response.ok) {
    throw new Error(`Fetching ${DATA_FILE.SATELLITE}: HTTP ${String(response.status)}`);
  }
  const body: unknown = await response.json();
  return toSatelliteSummary(body);
}

async function describeSatelliteView(
  baseUrl: string,
  mountainId: string,
  now: Date,
): Promise<SatelliteSummary | null> {
  const summary = await fetchSummary(baseUrl, mountainId);
  if (summary === null) return null;
  const staleNote = satelliteStaleNote(summary, now);
  const dateLine = satelliteDateLine(summary);
  byId("satellite-dates").textContent = staleNote === null ? dateLine : `${dateLine} ${staleNote}`;
  byId("satellite-credit").textContent = satelliteCredit(summary);
  return summary;
}

// Resolves to the checked satellite.json, for the 3D view, or to null when
// there is none or it fails its check (reported).
export async function loadSatelliteView(
  baseUrl: string,
  mountainId: string,
  now: Date,
): Promise<SatelliteSummary | null> {
  watchForMissingImage();
  try {
    return await describeSatelliteView(baseUrl, mountainId, now);
  } catch (error) {
    reportError(error);
    return null;
  }
}
