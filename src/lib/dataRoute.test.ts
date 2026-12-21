import { describe, expect, it } from "vitest";

import { PART, PART_FILE, PARTS_DIRECTORY } from "./dataParts";
import {
  type AssetFetcher,
  DATA_CACHE_CONTROL,
  type DataBucket,
  type DataObject,
  handleRequest,
} from "./dataRoute";
import { GROUND_CACHE_CONTROL, MOUNTAIN_ID, TERRAIN_ROOT } from "./groundSettings";
import { DATA_FILE, SATELLITE_IMAGE_FILE, SATELLITE_MAP_FILE, TERRAIN_FILE } from "./settings";
import { SHARE_IMAGE } from "./shareImageSettings";

const ORIGIN = "https://msh-weather.nodecreek.com";
const ETAG = '"abc123"';
const JSON_TYPE = "application/json";
const BODY = '{"generated":"2026-12-03"}';
const ASSET_BODY = "the built site";
// The parts published under parts/ (the satellite view keeps its own file).
const PUBLISHED_PART_IDS = [
  PART.ESTIMATE,
  PART.FORECAST,
  PART.NOTES,
  PART.BIVOUAC,
  PART.STATIONS,
] as const;

function storedObject(text: string): DataObject {
  return {
    body: new Response(text).body ?? new ReadableStream(),
    httpEtag: ETAG,
    writeHttpMetadata: (headers) => {
      headers.set("Content-Type", JSON_TYPE);
    },
  };
}

// A bucket holding the given files, which records every key asked for.
function fakeBucket(files: Record<string, string>): DataBucket & { asked: string[] } {
  const asked: string[] = [];
  return {
    asked,
    get: (key) => {
      asked.push(key);
      const text = files[key];
      return Promise.resolve(text === undefined ? null : storedObject(text));
    },
  };
}

const assets: AssetFetcher = {
  fetch: () => Promise.resolve(new Response(ASSET_BODY)),
};

async function send(path: string, init: RequestInit = {}, bucket = fakeBucket({})) {
  const response = await handleRequest(new Request(`${ORIGIN}${path}`, init), {
    DATA: bucket,
    ASSETS: assets,
  });
  return { response, bucket };
}

describe("the Worker", () => {
  it("serves a published file from the bucket, with its type, etag and cache time", async () => {
    const bucket = fakeBucket({ [DATA_FILE.DATA]: BODY });
    const { response } = await send(`/data/${DATA_FILE.DATA}`, {}, bucket);
    expect(response.status).toBe(200);
    expect(await response.text()).toBe(BODY);
    expect(response.headers.get("Content-Type")).toBe(JSON_TYPE);
    expect(response.headers.get("ETag")).toBe(ETAG);
    expect(response.headers.get("Cache-Control")).toBe(DATA_CACHE_CONTROL);
  });

  it("answers 304 with no body when the browser already has this version", async () => {
    const bucket = fakeBucket({ [DATA_FILE.FORECAST]: BODY });
    const { response } = await send(
      `/data/${DATA_FILE.FORECAST}`,
      { headers: { "If-None-Match": `W/${ETAG}` } },
      bucket,
    );
    expect(response.status).toBe(304);
    expect(await response.text()).toBe("");
  });

  it("serves the whole file when the browser has an older version", async () => {
    const bucket = fakeBucket({ [DATA_FILE.DATA]: BODY });
    const { response } = await send(
      `/data/${DATA_FILE.DATA}`,
      { headers: { "If-None-Match": '"older"' } },
      bucket,
    );
    expect(response.status).toBe(200);
    expect(await response.text()).toBe(BODY);
  });

  it("answers HEAD with the headers and no body", async () => {
    const bucket = fakeBucket({ [DATA_FILE.DATA]: BODY });
    const { response } = await send(`/data/${DATA_FILE.DATA}`, { method: "HEAD" }, bucket);
    expect(response.status).toBe(200);
    expect(response.headers.get("ETag")).toBe(ETAG);
    expect(await response.text()).toBe("");
  });

  it.each([
    DATA_FILE.SATELLITE,
    SATELLITE_IMAGE_FILE,
    SATELLITE_MAP_FILE.LARGE,
    SATELLITE_MAP_FILE.SMALL,
  ])("serves the satellite view's %s from the bucket", async (name) => {
    const bucket = fakeBucket({ [name]: BODY });
    const { response } = await send(`/data/${name}`, {}, bucket);
    expect(response.status).toBe(200);
    expect(bucket.asked).toEqual([name]);
  });

  // A link preview's picture (plan 07): og:image points at /data/share.jpg,
  // so a 404 there leaves every shared link without one.
  it("serves the share image from the bucket", async () => {
    const bucket = fakeBucket({ [SHARE_IMAGE.FILE]: BODY });
    const { response } = await send(`/data/${SHARE_IMAGE.FILE}`, {}, bucket);
    expect(response.status).toBe(200);
    expect(bucket.asked).toEqual([SHARE_IMAGE.FILE]);
  });

  // The refresh's parts (plan 11, ADR-0027), each under parts/ in the bucket.
  it.each(PUBLISHED_PART_IDS)(
    "serves the %s part from its key, with the data cache time",
    async (part) => {
      const bucket = fakeBucket({ [PART_FILE[part]]: BODY });
      const { response } = await send(`/data/${PART_FILE[part]}`, {}, bucket);
      expect(response.status).toBe(200);
      expect(await response.text()).toBe(BODY);
      expect(response.headers.get("Cache-Control")).toBe(DATA_CACHE_CONTROL);
      expect(bucket.asked).toEqual([PART_FILE[part]]);
    },
  );

  it("never reads another name under parts/, or the folder itself", async () => {
    const other = `${PARTS_DIRECTORY}other.json`;
    const bucket = fakeBucket({ [other]: BODY, [PARTS_DIRECTORY]: BODY });
    for (const path of [`/data/${other}`, `/data/${PARTS_DIRECTORY}`]) {
      const { response } = await send(path, {}, bucket);
      expect(response.status).toBe(404);
    }
    expect(bucket.asked).toEqual([]);
  });

  it("never climbs out of parts/ into the pipeline's state", async () => {
    const bucket = fakeBucket({ "state/notes.json": BODY });
    const { response } = await send(`/data/${PARTS_DIRECTORY}../state/notes.json`, {}, bucket);
    expect(response.status).toBe(404);
    expect(bucket.asked).toEqual([]);
  });

  it("answers 404 when a published file is not in the bucket yet", async () => {
    const { response } = await send(`/data/${DATA_FILE.FORECAST}`);
    expect(response.status).toBe(404);
  });

  it("never reads a name the refresh does not publish, even if the bucket holds it", async () => {
    const bucket = fakeBucket({ "notes-draft.json": BODY });
    const { response } = await send("/data/notes-draft.json", {}, bucket);
    expect(response.status).toBe(404);
    expect(bucket.asked).toEqual([]);
  });

  it("never serves the pipeline's state, which shares the bucket (plan 06)", async () => {
    const bucket = fakeBucket({ "state/notes.json": BODY });
    const { response } = await send("/data/state/notes.json", {}, bucket);
    expect(response.status).toBe(404);
    expect(bucket.asked).toEqual([]);
  });

  it("refuses to change data, and names the methods it allows", async () => {
    const { response, bucket } = await send(`/data/${DATA_FILE.DATA}`, {
      method: "PUT",
      body: BODY,
    });
    expect(response.status).toBe(405);
    expect(response.headers.get("Allow")).toBe("GET, HEAD");
    expect(bucket.asked).toEqual([]);
  });

  // Past seasons are kept in the bucket, not in git (plan 08, stage B2).
  it("serves past seasons from the bucket", async () => {
    const bucket = fakeBucket({ [DATA_FILE.CLIMO]: BODY });
    const { response } = await send(`/data/${DATA_FILE.CLIMO}`, {}, bucket);
    expect(response.status).toBe(200);
    expect(bucket.asked).toEqual([DATA_FILE.CLIMO]);
  });

  it.each(Object.values(TERRAIN_FILE))(
    "serves the 3D view's %s from the bucket, under the mountain's id",
    async (name) => {
      const key = `${TERRAIN_ROOT}${MOUNTAIN_ID}/${name}`;
      const bucket = fakeBucket({ [key]: BODY });
      const { response } = await send(`/${key}`, {}, bucket);
      expect(response.status).toBe(200);
      expect(response.headers.get("Cache-Control")).toBe(GROUND_CACHE_CONTROL);
      expect(bucket.asked).toEqual([key]);
    },
  );

  it.each([
    `/${TERRAIN_ROOT}mt-nowhere/${TERRAIN_FILE.INFO}`,
    `/${TERRAIN_ROOT}${MOUNTAIN_ID}/elevation-10m.u16.gz`,
    `/${TERRAIN_ROOT}${MOUNTAIN_ID}/${TERRAIN_FILE.INFO}/more`,
    `/${TERRAIN_ROOT}${TERRAIN_FILE.INFO}`,
  ])("never reads %s, which is not a 3D view file of a known mountain", async (path) => {
    const bucket = fakeBucket({ [path.slice(1)]: BODY });
    const { response } = await send(path, {}, bucket);
    expect(response.status).toBe(404);
    expect(bucket.asked).toEqual([]);
  });

  it("never serves the kept elevation, which shares the bucket", async () => {
    const bucket = fakeBucket({ [`ground/${MOUNTAIN_ID}/elevation-10m.json`]: BODY });
    const { response } = await send(`/data/ground/${MOUNTAIN_ID}/elevation-10m.json`, {}, bucket);
    expect(response.status).toBe(404);
    expect(bucket.asked).toEqual([]);
  });

  it("hands every other path to the built site", async () => {
    const { response, bucket } = await send("/");
    expect(await response.text()).toBe(ASSET_BODY);
    expect(bucket.asked).toEqual([]);
  });
});
