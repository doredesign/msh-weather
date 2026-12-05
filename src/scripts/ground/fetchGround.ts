// Puts the ground data where `npm run dev` (Astro's dev server, which has no
// Worker) serves it: the 3D view's files into public/terrain/<id>/ and past
// seasons into public/data/climo.json, both gitignored (plan 08, stage B2).
// From the local mirror r2/ when it holds them, otherwise from the live site,
// where the Worker serves them from the bucket; no key is needed either way.
//
// Usage: npx tsx src/scripts/ground/fetchGround.ts

import { copyFileSync, existsSync, mkdirSync, writeFileSync } from "node:fs";
import { dirname, join, resolve } from "node:path";
import { fileURLToPath } from "node:url";

import { MOUNTAIN_ID, R2_MIRROR_FOLDER, TERRAIN_ROOT } from "../../lib/groundSettings";
import { DATA_DIRECTORY, DATA_FILE, SITE_URL, TERRAIN_FILE } from "../../lib/settings";

const ROOT = resolve(dirname(fileURLToPath(import.meta.url)), "../../..");
const PUBLIC = join(ROOT, "public");

const say = (line: string): void => {
  console.log(`${new Date().toISOString()} ${line}`);
};

// Each file by its path on the site, which is also its key in the bucket.
const SITE_PATHS = [
  ...Object.values(TERRAIN_FILE).map((name) => `${TERRAIN_ROOT}${MOUNTAIN_ID}/${name}`),
  `${DATA_DIRECTORY}${DATA_FILE.CLIMO}`,
];

function bucketKey(sitePath: string): string {
  return sitePath.startsWith(DATA_DIRECTORY) ? sitePath.slice(DATA_DIRECTORY.length) : sitePath;
}

async function put(sitePath: string): Promise<void> {
  const target = join(PUBLIC, sitePath);
  mkdirSync(dirname(target), { recursive: true });
  const mirrored = join(ROOT, R2_MIRROR_FOLDER, bucketKey(sitePath));
  if (existsSync(mirrored)) {
    copyFileSync(mirrored, target);
    say(`copied ${sitePath} from ${R2_MIRROR_FOLDER}/`);
    return;
  }
  const url = `${SITE_URL}/${sitePath}`;
  const response = await fetch(url);
  if (!response.ok) throw new Error(`Fetching ${url}: HTTP ${String(response.status)}`);
  writeFileSync(target, new Uint8Array(await response.arrayBuffer()));
  say(`fetched ${sitePath} from ${SITE_URL}`);
}

for (const sitePath of SITE_PATHS) await put(sitePath);
