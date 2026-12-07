// Fetches this run's three JSON files from data/ and checks them, for every
// page that shows them.

import type { PageData } from "../lib/dataShapes";
import { toPageData } from "../lib/dataShapes";
import { MOUNTAIN_ID } from "../lib/groundSettings";
import { dataUrl } from "../lib/pageText";
import type { DataFile } from "../lib/settings";
import { DATA_FILE } from "../lib/settings";

const NO_STORE: RequestCache = "no-store";
const DEFAULT_CACHE: RequestCache = "default";

async function fetchJson(file: DataFile, cache: RequestCache): Promise<unknown> {
  const response = await fetch(dataUrl(import.meta.env.BASE_URL, MOUNTAIN_ID, file), { cache });
  if (!response.ok) throw new Error(`Fetching ${file}: HTTP ${String(response.status)}`);
  const body: unknown = await response.json();
  return body;
}

export async function loadPageData(): Promise<PageData> {
  const [data, forecast, climo] = await Promise.all([
    fetchJson(DATA_FILE.DATA, NO_STORE),
    fetchJson(DATA_FILE.FORECAST, NO_STORE),
    fetchJson(DATA_FILE.CLIMO, DEFAULT_CACHE),
  ]);
  return toPageData({ data, forecast, climo });
}
