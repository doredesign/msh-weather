// What the Worker (src/worker.ts) does with a request (ADR-0007). Each
// refresh uploads this run's JSON to the R2 bucket bound as DATA; this answers
// /data/<file> from it, so new data reaches the page with no deploy.
// Everything else is the built site, from the static assets. wrangler.jsonc
// sends only /data/* to the Worker first (run_worker_first), less climo.json,
// which is static and ships with the site.

import { DATA_DIRECTORY, DATA_FILE, SATELLITE_IMAGE_FILE, SATELLITE_MAP_FILE } from "./settings";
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
]);
export const DATA_PATH_PREFIX = `/${DATA_DIRECTORY}`;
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

function publishedFileName(url: URL): string | null {
  if (!url.pathname.startsWith(DATA_PATH_PREFIX)) return null;
  return url.pathname.slice(DATA_PATH_PREFIX.length);
}

function etagMatches(ifNoneMatch: string | null, etag: string): boolean {
  if (ifNoneMatch === null) return false;
  return ifNoneMatch
    .split(",")
    .map((tag) => tag.trim().replace(/^W\//, ""))
    .some((tag) => tag === ANY_ETAG || tag === etag);
}

async function servePublishedFile(
  request: Request,
  bucket: DataBucket,
  fileName: string,
): Promise<Response> {
  if (request.method !== METHOD.GET && request.method !== METHOD.HEAD) {
    return new Response(null, {
      status: STATUS.METHOD_NOT_ALLOWED,
      headers: { [HEADER.ALLOW]: ALLOWED_METHODS },
    });
  }
  const stored = PUBLISHED_FILES.has(fileName) ? await bucket.get(fileName) : null;
  if (stored === null) return new Response(null, { status: STATUS.NOT_FOUND });

  const headers = new Headers();
  stored.writeHttpMetadata(headers);
  headers.set(HEADER.ETAG, stored.httpEtag);
  headers.set(HEADER.CACHE_CONTROL, DATA_CACHE_CONTROL);
  if (etagMatches(request.headers.get(HEADER.IF_NONE_MATCH), stored.httpEtag)) {
    return new Response(null, { status: STATUS.NOT_MODIFIED, headers });
  }
  const body = request.method === METHOD.HEAD ? null : stored.body;
  return new Response(body, { status: STATUS.OK, headers });
}

export async function handleRequest(request: Request, env: WorkerEnv): Promise<Response> {
  const fileName = publishedFileName(new URL(request.url));
  if (fileName === null) return await env.ASSETS.fetch(request);
  return await servePublishedFile(request, env.DATA, fileName);
}
