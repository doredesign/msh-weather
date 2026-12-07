// Reads the page's mountain from its JSON island, then fetches that
// mountain's three JSON files from data/<id>/ and checks them, for every page
// that shows them.

import type { PageData } from "../lib/dataShapes";
import { toPageData } from "../lib/dataShapes";
import type { PageMountain } from "../lib/pageMountain";
import { PAGE_MOUNTAIN_ID } from "../lib/pageMountain";
import { dataUrl } from "../lib/pageText";
import type { DataFile } from "../lib/settings";
import { DATA_FILE } from "../lib/settings";
import { readIsland } from "./island";

const NO_STORE: RequestCache = "no-store";
const DEFAULT_CACHE: RequestCache = "default";

// The page's mountain, written into the page at build time (JsonIsland.astro).
export function readPageMountain(): PageMountain {
  return readIsland(PAGE_MOUNTAIN_ID) as PageMountain;
}

async function fetchJson(
  mountainId: string,
  file: DataFile,
  cache: RequestCache,
): Promise<unknown> {
  const response = await fetch(dataUrl(import.meta.env.BASE_URL, mountainId, file), { cache });
  if (!response.ok) throw new Error(`Fetching ${file}: HTTP ${String(response.status)}`);
  const body: unknown = await response.json();
  return body;
}

export async function loadPageData(mountainId: string): Promise<PageData> {
  const [data, forecast, climo] = await Promise.all([
    fetchJson(mountainId, DATA_FILE.DATA, NO_STORE),
    fetchJson(mountainId, DATA_FILE.FORECAST, NO_STORE),
    fetchJson(mountainId, DATA_FILE.CLIMO, DEFAULT_CACHE),
  ]);
  return toPageData({ data, forecast, climo });
}
