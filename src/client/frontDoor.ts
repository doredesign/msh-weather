// The front door's script (ADR-0020, layout 4): fetches each live mountain's
// data.json and fills its row with the snow at its base, then says when the
// newest refresh ran. A mountain whose data fails says so in its own row.

import type { SiteData } from "../lib/dataShapes";
import { toSiteData } from "../lib/dataShapes";
import type { FrontDoorEntry, FrontDoorIsland } from "../lib/frontDoor";
import { FRONT_DOOR_ID, FRONT_DOOR_ROW, frontDoorSnow } from "../lib/frontDoor";
import { dataUrl, refreshedText } from "../lib/pageText";
import { DATA_FILE } from "../lib/settings";
import { byId } from "./dom";
import { readIsland } from "./island";

const NO_DATA_LINE = "Couldn't load this mountain's data";

async function fetchData(mountainId: string): Promise<SiteData> {
  const url = dataUrl(import.meta.env.BASE_URL, mountainId, DATA_FILE.DATA);
  const response = await fetch(url, { cache: "no-store" });
  if (!response.ok) throw new Error(`Fetching ${url}: HTTP ${String(response.status)}`);
  const data: unknown = await response.json();
  return toSiteData(data);
}

function row(mountainId: string): HTMLElement {
  const element = document.querySelector<HTMLElement>(`[${FRONT_DOOR_ROW}="${mountainId}"]`);
  if (element === null) throw new Error(`The front door has no row for ${mountainId}`);
  return element;
}

function part(container: HTMLElement, attribute: string): HTMLElement {
  const element = container.querySelector<HTMLElement>(`[${attribute}]`);
  if (element === null) throw new Error(`A front door row has no [${attribute}]`);
  return element;
}

async function fillRow(entry: FrontDoorEntry): Promise<string | null> {
  const container = row(entry.id);
  try {
    const data = await fetchData(entry.id);
    const snow = frontDoorSnow(entry.park, data);
    part(container, "data-line").textContent = snow.line;
    if (snow.depth !== null) {
      part(container, "data-number").textContent = snow.depth;
      part(container, "data-depth").hidden = false;
    }
    return data.generated_utc;
  } catch (error) {
    part(container, "data-line").textContent = NO_DATA_LINE;
    console.error(error);
    return null;
  }
}

async function fill(entries: readonly FrontDoorEntry[]): Promise<void> {
  const times = await Promise.all(entries.map(fillRow));
  const newest = times
    .filter((time) => time !== null)
    .sort()
    .at(-1);
  if (newest !== undefined) byId("fresh").textContent = refreshedText(newest, new Date());
}

const island = readIsland(FRONT_DOOR_ID) as FrontDoorIsland;
// The old site's "#lone-butte" link opens Lone Butte's page, as it did before.
const hashPath = island.hashPaths[location.hash];
if (hashPath === undefined) void fill(island.entries);
else location.replace(`${import.meta.env.BASE_URL}${hashPath}`);
