// Makes the share image (plan 07): opens the built site's share page with a
// refresh run's data in headless Chrome, waits for the 3D view to draw, and
// writes a 1200 by 630 JPEG. No server and no port: every request to the site
// is answered from disk through Playwright's request routing, /data/<id>/ from
// the run's folder (plan 08, B3), the rest from the build (the refresh puts the 3D view's ground
// into public/ before building: it is kept in R2, not git). Fails,
// writing nothing, when the page reports it could not draw, so a refresh never
// publishes a picture of something else.
//
// Usage: node scripts/share-image.mjs <data-folder> <out-file> [--chromium]
//   <data-folder>  data.json, forecast.json, climo.json, satellite.json and
//                  satellite-map-1920.webp, as a refresh writes or takes them
//   --mountain ID  the mountain this run is for; any but the share page's
//                  makes no image and exits 0 (one share image per mountain
//                  comes with plan 07)
//   --chromium     Playwright's own Chromium, drawing WebGL in software
//                  (SwiftShader), for the GitHub runner, which has no GPU.
//                  Without it, the installed Chrome (this Mac).
// Run `npm run build` first; it reads dist/.
import { readFile, stat, writeFile } from "node:fs/promises";
import { dirname, extname, join, resolve } from "node:path";
import { fileURLToPath } from "node:url";

import { chromium } from "@playwright/test";

import { MOUNTAIN_ID } from "../src/lib/groundSettings.ts";
import { SHARE_IMAGE } from "../src/lib/shareImageSettings.ts";

const root = resolve(dirname(fileURLToPath(import.meta.url)), "..");
const DIST = join(root, "dist");
// Never fetched from the network: routing answers every request to it.
const SITE_ORIGIN = "http://share-image.invalid";
// The share image is Mount St. Helens' until each mountain has its own (plan 07).
const DATA_PREFIX = `/data/${MOUNTAIN_ID}/`;
const CONTENT_TYPE = {
  ".html": "text/html",
  ".js": "text/javascript",
  ".css": "text/css",
  ".json": "application/json",
  ".webp": "image/webp",
  ".u16": "application/octet-stream",
  ".svg": "image/svg+xml",
};
const DRAW_TIMEOUT_MS = 120_000;
const CHROMIUM_FLAG = "--chromium";
const MOUNTAIN_FLAG = "--mountain";
// WebGL in software where there is no GPU. Chrome no longer falls back to
// SwiftShader for WebGL on its own.
const SOFTWARE_GL_ARGS = ["--use-angle=swiftshader", "--enable-unsafe-swiftshader"];

const say = (line) => {
  console.error(`${new Date().toISOString()} share-image: ${line}`);
};

const args = process.argv.slice(2);
const isChromium = args.includes(CHROMIUM_FLAG);
const mountainAt = args.indexOf(MOUNTAIN_FLAG);
const mountainId = mountainAt === -1 ? MOUNTAIN_ID : args[mountainAt + 1];
const [dataFolder, outFile] = args
  .filter((arg, at) => arg !== CHROMIUM_FLAG && at !== mountainAt && at !== mountainAt + 1)
  .map((arg) => resolve(arg));
if (dataFolder === undefined || outFile === undefined) {
  throw new Error("usage: node scripts/share-image.mjs <data-folder> <out-file> [--chromium]");
}

if (mountainId !== MOUNTAIN_ID) {
  say(`no share image for ${mountainId}: the share page is ${MOUNTAIN_ID}'s (plan 07)`);
  process.exit(0);
}

async function isFile(path) {
  return (await stat(path).catch(() => null))?.isFile() === true;
}

// The file on disk for a path on the site, or null for a 404.
async function fileFor(pathname) {
  if (pathname.startsWith(DATA_PREFIX)) {
    const name = pathname.slice(DATA_PREFIX.length);
    const path = join(dataFolder, name);
    return (await isFile(path)) ? path : null;
  }
  const path = join(DIST, pathname.endsWith("/") ? `${pathname}index.html` : pathname);
  return path.startsWith(DIST) && (await isFile(path)) ? path : null;
}

const browser = await chromium.launch(
  isChromium ? { args: SOFTWARE_GL_ARGS } : { channel: "chrome" },
);
try {
  const page = await browser.newPage({
    viewport: { width: SHARE_IMAGE.WIDTH, height: SHARE_IMAGE.HEIGHT },
    deviceScaleFactor: 1,
  });
  const problems = [];
  page.on("pageerror", (error) => problems.push(error.message));
  await page.route(`${SITE_ORIGIN}/**`, async (route) => {
    const { pathname } = new URL(route.request().url());
    const path = await fileFor(pathname);
    if (path === null) {
      problems.push(`not found: ${pathname}`);
      await route.fulfill({ status: 404 });
      return;
    }
    const contentType = CONTENT_TYPE[extname(path)] ?? "application/octet-stream";
    await route.fulfill({ body: await readFile(path), contentType });
  });
  say(`opening /${SHARE_IMAGE.PATH} with the data in ${dataFolder}`);
  await page.goto(`${SITE_ORIGIN}/${SHARE_IMAGE.PATH}`);
  const state = SHARE_IMAGE.STATE_ATTRIBUTE;
  await page.waitForSelector(`html[${state}]`, { state: "attached", timeout: DRAW_TIMEOUT_MS });
  const html = page.locator("html");
  if ((await html.getAttribute(state)) !== SHARE_IMAGE.READY) {
    const reason = await html.getAttribute(SHARE_IMAGE.ERROR_ATTRIBUTE);
    throw new Error(`the share page could not draw: ${reason}; ${problems.join("; ")}`);
  }
  const image = await page.screenshot({ type: "jpeg", quality: SHARE_IMAGE.QUALITY });
  await writeFile(outFile, image);
  say(`wrote ${outFile}, ${String(Math.round(image.length / 1024))} KB`);
} finally {
  await browser.close();
}
