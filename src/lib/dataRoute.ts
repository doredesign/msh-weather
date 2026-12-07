// What the Worker (src/worker.ts) does with a request (ADR-0007). Each
// refresh uploads this run's JSON to the R2 bucket bound as DATA, under the
// mountain's id; this answers /data/<id>/<file> from the key of the same name,
// so new data reaches the page with no deploy (plan 08, B3). The old
// /data/<file> answers from Mount St. Helens' files. The
// ground data each mountain's setup scripts make once (past seasons, and the
// 3D view's files at /terrain/<id>/<file>) is in the same bucket, not in git
// (plan 08, stage B2). Everything else is the built site, from the static
// assets. wrangler.jsonc sends only /data/* and /terrain/* to the Worker first
// (run_worker_first).

import {
  GROUND_CACHE_CONTROL,
  LEGACY_DATA_MOUNTAIN_ID,
  MOUNTAIN_IDS,
  TERRAIN_ROOT,
} from "./groundSettings";
import {
  DATA_DIRECTORY,
  DATA_FILE,
  SATELLITE_IMAGE_FILE,
  SATELLITE_MAP_FILE,
  TERRAIN_FILE,
} from "./settings";
import { SHARE_IMAGE } from "./shareImageSettings";

// The files a refresh publishes. Any other name under /data/ is a 404, so the
// bucket never serves something nobody meant to publish.
export const PUBLISHED_FILES: ReadonlySet<string> = new Set([
  DATA_FILE.DATA,
  DATA_FILE.FORECAST,
  DATA_FILE.SATELLITE,
  SATELLITE_IMAGE_FILE,
  SATELLITE_MAP_FILE.LARGE,
  SATELLITE_MAP_FILE.SMALL,
  SHARE_IMAGE.FILE,
  DATA_FILE.CLIMO,
]);
export const DATA_PATH_PREFIX = `/${DATA_DIRECTORY}`;
// The 3D view's files, for each mountain: any other name under /terrain/ is a 404.
export const TERRAIN_FILES: ReadonlySet<string> = new Set(Object.values(TERRAIN_FILE));
export const TERRAIN_PATH_PREFIX = `/${TERRAIN_ROOT}`;
// Browsers and Cloudflare's edge may reuse a copy for five minutes; a refresh
// lands twice a day, so a page is at most five minutes behind it.
export const DATA_CACHE_CONTROL = "public, max-age=300";

const METHOD = { GET: "GET", HEAD: "HEAD" } as const;
const HEADER = {
  ALLOW: "Allow",
  CACHE_CONTROL: "Cache-Control",
  ETAG: "ETag",
  IF_NONE_MATCH: "If-None-Match",
} as const;
const STATUS = { OK: 200, NOT_MODIFIED: 304, NOT_FOUND: 404, METHOD_NOT_ALLOWED: 405 } as const;
const ALLOWED_METHODS = `${METHOD.GET}, ${METHOD.HEAD}`;
const ANY_ETAG = "*";

// The parts of R2 and the assets binding this file uses, written out so the
// Worker needs no generated types and the tests can pass small fakes.
export interface DataObject {
  readonly body: ReadableStream;
  readonly httpEtag: string;
  writeHttpMetadata(headers: Headers): void;
}
export interface DataBucket {
  get(key: string): Promise<DataObject | null>;
}
export interface AssetFetcher {
  fetch(request: Request): Promise<Response>;
}
export interface WorkerEnv {
  readonly DATA: DataBucket;
  readonly ASSETS: AssetFetcher;
}

// Where a request is answered from the bucket: the key, or null when no such
// file is published (a 404), and how long it may be reused.
interface BucketFile {
  key: string | null;
  cacheControl: string;
}

// rest is what follows /data/: <id>/<file>, or the old <file> alone.
function dataFile(rest: string): BucketFile {
  const parts = rest.split("/");
  const [mountainId, file] = parts.length === 1 ? [LEGACY_DATA_MOUNTAIN_ID, parts[0]] : parts;
  const isKnown =
    parts.length <= 2 &&
    file !== undefined &&
    MOUNTAIN_IDS.includes(mountainId) &&
    PUBLISHED_FILES.has(file);
  return {
    key: isKnown ? `${DATA_DIRECTORY}${mountainId}/${file}` : null,
    cacheControl: DATA_CACHE_CONTROL,
  };
}

function terrainFile(rest: string): BucketFile {
  const [mountainId, file, ...more] = rest.split("/");
  const isKnown =
    mountainId !== undefined &&
    file !== undefined &&
    more.length === 0 &&
    MOUNTAIN_IDS.includes(mountainId) &&
    TERRAIN_FILES.has(file);
  return { key: isKnown ? `${TERRAIN_ROOT}${rest}` : null, cacheControl: GROUND_CACHE_CONTROL };
}

function bucketFileFor(url: URL): BucketFile | null {
  if (url.pathname.startsWith(DATA_PATH_PREFIX)) {
    return dataFile(url.pathname.slice(DATA_PATH_PREFIX.length));
  }
  if (url.pathname.startsWith(TERRAIN_PATH_PREFIX)) {
    return terrainFile(url.pathname.slice(TERRAIN_PATH_PREFIX.length));
  }
  return null;
}

function etagMatches(ifNoneMatch: string | null, etag: string): boolean {
  if (ifNoneMatch === null) return false;
  return ifNoneMatch
    .split(",")
    .map((tag) => tag.trim().replace(/^W\//, ""))
    .some((tag) => tag === ANY_ETAG || tag === etag);
}

async function serveBucketFile(
  request: Request,
  bucket: DataBucket,
  file: BucketFile,
): Promise<Response> {
  if (request.method !== METHOD.GET && request.method !== METHOD.HEAD) {
    return new Response(null, {
      status: STATUS.METHOD_NOT_ALLOWED,
      headers: { [HEADER.ALLOW]: ALLOWED_METHODS },
    });
  }
  const stored = file.key === null ? null : await bucket.get(file.key);
  if (stored === null) return new Response(null, { status: STATUS.NOT_FOUND });

  const headers = new Headers();
  stored.writeHttpMetadata(headers);
  headers.set(HEADER.ETAG, stored.httpEtag);
  headers.set(HEADER.CACHE_CONTROL, file.cacheControl);
  if (etagMatches(request.headers.get(HEADER.IF_NONE_MATCH), stored.httpEtag)) {
    return new Response(null, { status: STATUS.NOT_MODIFIED, headers });
  }
  const body = request.method === METHOD.HEAD ? null : stored.body;
  return new Response(body, { status: STATUS.OK, headers });
}

export async function handleRequest(request: Request, env: WorkerEnv): Promise<Response> {
  const file = bucketFileFor(new URL(request.url));
  if (file === null) return await env.ASSETS.fetch(request);
  return await serveBucketFile(request, env.DATA, file);
}
