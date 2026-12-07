// Fixed data for any live mountain's page (plan 08, stage D), so the specs
// hold for whichever mountains are live: Mount Hood's own run from
// 2026-12-07 (fixtures/mt-hood/, gzipped), and for every other mountain that
// run's numbers laid over the mountain's own keys, names and levels. St.
// Helens' page has its own reference data (page.spec.ts).

import { readFile } from "node:fs/promises";
import { dirname, join } from "node:path";
import { fileURLToPath } from "node:url";
import { gunzipSync } from "node:zlib";

import type { Page } from "@playwright/test";

import type {
  ClimoData,
  ForecastData,
  ParkData,
  ParkSnow,
  SiteData,
  StationData,
} from "../src/lib/dataShapes";
import { liveMountain, livePageMountain } from "../src/lib/liveMountains";
import { SNOW_KIND } from "../src/lib/mountainConfigShape";
import type { PageMountain, PagePark } from "../src/lib/pageMountain";
import { mainPark } from "../src/lib/pageMountain";
import { DATA_FILE, terrainDirectory } from "../src/lib/settings";

export const HOOD_ID = "mt-hood";
const FIXTURES = join(dirname(fileURLToPath(import.meta.url)), "fixtures");
const HOOD_FIXTURES = join(FIXTURES, HOOD_ID);
const HOOD_BASE = "timberline";
const MADE_UP_VERDICT = "fair";

export interface MountainData {
  data: SiteData;
  forecast: ForecastData;
  climo: ClimoData;
}

async function hoodFile(file: string): Promise<unknown> {
  const zipped = await readFile(join(HOOD_FIXTURES, `${file}.gz`));
  return JSON.parse(gunzipSync(zipped).toString("utf8"));
}

export async function hoodData(): Promise<MountainData> {
  return {
    data: (await hoodFile(DATA_FILE.DATA)) as SiteData,
    forecast: (await hoodFile(DATA_FILE.FORECAST)) as ForecastData,
    climo: (await hoodFile(DATA_FILE.CLIMO)) as ClimoData,
  };
}

function nth<T>(items: readonly T[], index: number): T {
  const item = items[index % items.length];
  if (item === undefined) throw new Error("Hood's fixtures have nothing to lay over");
  return item;
}

// Hood's stations, one each in turn, under this mountain's keys and names.
function stationsFor(mountain: PageMountain, hood: SiteData): Record<string, StationData> {
  const runs = Object.values(hood.stations);
  return Object.fromEntries(
    mountain.stations.map((station, index) => [
      station.key,
      { ...nth(runs, index), name: station.name },
    ]),
  );
}

// A base's kind as data.json names it.
function snowOf(park: PagePark): ParkSnow {
  if (park.station === null) return { kind: SNOW_KIND.NONE };
  const kind = park.kind === SNOW_KIND.MEASURED ? SNOW_KIND.MEASURED : SNOW_KIND.NEAREST_STATION;
  return { kind, station: park.station };
}

// A measured base gives its station's reading; any other base no number.
function readingOf(own: StationData | undefined, base: ParkData): Partial<ParkData> {
  if (own === undefined) {
    return { now: null, series: [], projection: [], projection_range: [], verdict: base.verdict };
  }
  return {
    now: own.latest?.depth ?? null,
    series: own.series,
    projection: own.projection,
    projection_range: own.projection_range,
    verdict: MADE_UP_VERDICT,
  };
}

function parkFor(park: PagePark, base: ParkData, stations: Record<string, StationData>): ParkData {
  const isMeasured = park.kind === SNOW_KIND.MEASURED && park.station !== null;
  const own = isMeasured ? stations[park.station ?? ""] : undefined;
  return {
    ...base,
    ...readingOf(own, base),
    name: park.name,
    elev: park.elevFt,
    snow: snowOf(park),
  };
}

function siteDataFor(mountain: PageMountain, hood: MountainData): SiteData {
  const base = hood.data.parks[HOOD_BASE];
  if (base === undefined) throw new Error("Hood's fixture has no Timberline");
  const stations = stationsFor(mountain, hood.data);
  const parks = Object.fromEntries(
    mountain.parks.map((park) => [park.key, parkFor(park, base, stations)]),
  );
  return { ...hood.data, stations, parks, notes: { checked_utc: hood.data.generated_utc } };
}

function forecastFor(mountain: PageMountain, hood: ForecastData): ForecastData {
  const hoodLevels = hood.mountain.levels;
  const levels = mountain.levels.map((level, index) => ({
    ...nth(hoodLevels, Math.min(index, hoodLevels.length - 1)),
    id: level.id,
    name: level.name,
    place: level.place,
    elev_ft: level.elevFt,
  }));
  const hoodBase = hood.parks[HOOD_BASE];
  if (hoodBase === undefined) throw new Error("Hood's forecast has no Timberline");
  const parks = Object.fromEntries(
    mountain.parks.map((park) => [park.key, { ...hoodBase, elev_ft: park.elevFt }]),
  );
  return { ...hood, mountain: { levels }, parks };
}

function climoFor(mountain: PageMountain, hood: ClimoData): ClimoData {
  const runs = Object.values(hood.stations);
  return {
    stations: Object.fromEntries(
      mountain.stations.map((station, index) => [station.key, nth(runs, index)]),
    ),
  };
}

// The three files for a live mountain's page.
export async function mountainData(mountainId: string): Promise<MountainData> {
  const hood = await hoodData();
  if (mountainId === HOOD_ID) return hood;
  const mountain = livePageMountain(mountainId);
  return {
    data: siteDataFor(mountain, hood),
    forecast: forecastFor(mountain, hood.forecast),
    climo: climoFor(mountain, hood.climo),
  };
}

// The made-up cone's routes, kept to the layers this mountain's routes list
// shows (its config's page.route_layers), as its own routes.json would be.
async function routesFor(mountainId: string): Promise<string> {
  const routes = JSON.parse(await readFile(join(FIXTURES, "terrain", "routes.json"), "utf8")) as {
    routes: { layer: string }[];
  };
  const layers = liveMountain(mountainId).page.routeLayers.map((text) => text.layer);
  return JSON.stringify({
    ...routes,
    routes: routes.routes.filter((route) => (layers as string[]).includes(route.layer)),
  });
}

const SATELLITE = [
  "satellite.json",
  "satellite.webp",
  "satellite-map-1920.webp",
  "satellite-map-960.webp",
];
const ROUTES_FILE = "routes.json";

// Answers every request for a live mountain's data, satellite view and ground.
export async function serveMountain(page: Page, mountainId: string): Promise<MountainData> {
  const files = await mountainData(mountainId);
  const json: Record<string, unknown> = {
    [DATA_FILE.DATA]: files.data,
    [DATA_FILE.FORECAST]: files.forecast,
    [DATA_FILE.CLIMO]: files.climo,
  };
  await page.route(`**/data/${mountainId}/*`, async (route) => {
    const name = new URL(route.request().url()).pathname.split("/").at(-1) ?? "";
    if (SATELLITE.includes(name)) {
      await route.fulfill({ path: join(FIXTURES, name) });
      return;
    }
    await route.fulfill({ json: json[name] });
  });
  await page.route(`**/${terrainDirectory(mountainId)}*`, async (route) => {
    const name = new URL(route.request().url()).pathname.split("/").at(-1) ?? "";
    if (name === ROUTES_FILE) {
      await route.fulfill({ body: await routesFor(mountainId), contentType: "application/json" });
      return;
    }
    await route.fulfill({ path: join(FIXTURES, "terrain", name) });
  });
  return files;
}

export function mainParkOf(mountainId: string): ReturnType<typeof mainPark> {
  return mainPark(livePageMountain(mountainId));
}
