// Fetches this run's parts and climo.json from data/ and reads each part
// through the data contract (src/lib/pageParts.ts), for every page that shows
// them. A part that cannot be fetched or read is kept with why, and reported
// to the console; the page draws everything else.

import { parseContract } from "../lib/contractParse";
import { PART_SCHEMA } from "../lib/dataContract";
import { PART, PART_FILE } from "../lib/dataParts";
import type { ClimoData, EstimatePart } from "../lib/dataShapes";
import { toClimoData } from "../lib/dataShapes";
import type { FetchedPart, PagePartId, PageParts } from "../lib/pageParts";
import { PAGE_PART, partFailures, readParts } from "../lib/pageParts";
import { dataUrl } from "../lib/pageText";
import { DATA_FILE } from "../lib/settings";
import type { ReadParts } from "./state";

const NO_STORE: RequestCache = "no-store";
const DEFAULT_CACHE: RequestCache = "default";

export interface PageData {
  parts: PageParts;
  climo: ClimoData;
}

async function fetchPart(part: PagePartId): Promise<FetchedPart> {
  const file = PART_FILE[part];
  try {
    const response = await fetch(dataUrl(import.meta.env.BASE_URL, file), { cache: NO_STORE });
    if (!response.ok) {
      return { isFetched: false, failure: `Fetching ${file}: HTTP ${String(response.status)}` };
    }
    const body: unknown = await response.json();
    return { isFetched: true, body };
  } catch (error) {
    return {
      isFetched: false,
      failure: `Fetching ${file}: ${error instanceof Error ? error.message : String(error)}`,
    };
  }
}

async function fetchClimo(): Promise<ClimoData> {
  const file = DATA_FILE.CLIMO;
  const response = await fetch(dataUrl(import.meta.env.BASE_URL, file), { cache: DEFAULT_CACHE });
  if (!response.ok) throw new Error(`Fetching ${file}: HTTP ${String(response.status)}`);
  const body: unknown = await response.json();
  return toClimoData(body);
}

export async function loadPageData(): Promise<PageData> {
  const [estimate, forecast, notes, bivouac, stations, climo] = await Promise.all([
    fetchPart(PAGE_PART.ESTIMATE),
    fetchPart(PAGE_PART.FORECAST),
    fetchPart(PAGE_PART.NOTES),
    fetchPart(PAGE_PART.BIVOUAC),
    fetchPart(PAGE_PART.STATIONS),
    fetchClimo(),
  ]);
  const parts = readParts({ estimate, forecast, notes, bivouac, stations });
  for (const failure of partFailures(parts)) reportError(new Error(failure));
  return { parts, climo };
}

// The estimate part alone, for the share image; fails loudly without it.
export async function loadEstimate(): Promise<EstimatePart> {
  const fetched = await fetchPart(PAGE_PART.ESTIMATE);
  if (!fetched.isFetched) throw new Error(fetched.failure);
  return parseContract(PART_SCHEMA[PART.ESTIMATE], fetched.body, PART_FILE[PART.ESTIMATE]);
}

// Each part the page draws from, or null when it could not be read.
export function readOf(parts: PageParts): ReadParts {
  const bivouac = parts[PAGE_PART.BIVOUAC].part;
  return {
    estimate: parts[PAGE_PART.ESTIMATE].part,
    forecast: parts[PAGE_PART.FORECAST].part,
    notes: parts[PAGE_PART.NOTES].part,
    bivouac: bivouac === null ? null : bivouac.access.bivouac,
    stations: parts[PAGE_PART.STATIONS].part,
  };
}
