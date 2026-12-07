// What a mountain's pages need from its config (plan 08, stage D), worked out
// once at build time: the page writes it into one JSON island
// (PAGE_MOUNTAIN_ID) and the browser script reads it once. Plain data, so it
// survives JSON. The words a rule gives (each station's "used for" line, how
// far the nearest station is) are worked out here; mountainWords.ts holds the
// sentences.

import { shortParkName } from "./format";
import { compassWord } from "./mountain3d";
import type { MountainConfig, ParkConfig, Season, SnowKind } from "./mountainConfigShape";
import { SEASON, SNOW_KIND } from "./mountainConfigShape";
import { parkPath } from "./peakPaths";
import { SNO_PARK_SUFFIX } from "./settings";

// The island's id on the page.
export const PAGE_MOUNTAIN_ID = "page-mountain";

export interface Landmark {
  x: number;
  y: number;
  ground_ft: number;
}

// The header's skyline as mountains/<id>/skyline.json holds it.
export interface SkylineDrawing {
  viewBox: string;
  path: string;
  // Where each forecast level sits on the drawing, by level id.
  landmarks: Record<string, Landmark>;
}

export interface PageLevel {
  id: string;
  name: string;
  place: string;
  elevFt: number;
  season: Season | null;
}

// How far the nearest station is from its base, and how much higher (+) or lower (-).
export interface NearestStation {
  key: string;
  name: string;
  miles: number;
  heightFt: number;
}

export interface PagePark {
  key: string;
  name: string;
  shortName: string;
  elevFt: number;
  kind: SnowKind;
  // The station a measured or nearest-station base names; null otherwise.
  station: string | null;
  // The stations an estimate is worked out from, in the order its formulas name them.
  estimateStations: string[];
  // The forecast level at the sno-park's point; Lone Butte has none.
  level: string | null;
  // Its own page under the mountain's, for every sno-park after the first.
  path: string | null;
  nearest: NearestStation | null;
}

export interface PageStation {
  key: string;
  name: string;
  use: string;
}

export interface PageMountain {
  id: string;
  name: string;
  shortName: string;
  summit: { lat: number; lon: number };
  // The first is the main page's.
  parks: PagePark[];
  // In the order the page lists them.
  stations: PageStation[];
  levels: PageLevel[];
  summitLevel: string;
  midLevel: string;
  // The base levels: one all year, or a winter and a climbing-season one.
  baseLevels: string[];
  seasonal: { winter: string; summer: string } | null;
  access: { key: string; usuallyClosed: UsuallyClosed } | null;
  skyline: SkylineDrawing;
  // The 3D view circles and aims at this height over the center (page.aim_height_m).
  aimHeightM: number;
  // The 3D view opens this share of the still's distance away (page.opening_closer).
  openingCloser: number;
  // Where the skyline and the satellite still are seen from: "south-southeast".
  viewFrom: string;
}

export interface UsuallyClosed {
  from: { month: number; day: number };
  to: { month: number; day: number };
}

const EARTH_RADIUS_MI = 3958.8;
const RADIANS_PER_DEGREE = Math.PI / 180;
// ADR-0018's side rule: a place is on the base's side within this many degrees.
export const SAME_SIDE_DEG = 60;

interface Place {
  lat: number;
  lon: number;
}

export function milesBetween(one: Place, two: Place): number {
  const lat1 = one.lat * RADIANS_PER_DEGREE;
  const lat2 = two.lat * RADIANS_PER_DEGREE;
  const dLat = lat2 - lat1;
  const dLon = (two.lon - one.lon) * RADIANS_PER_DEGREE;
  const chord = Math.sin(dLat / 2) ** 2 + Math.cos(lat1) * Math.cos(lat2) * Math.sin(dLon / 2) ** 2;
  return 2 * EARTH_RADIUS_MI * Math.asin(Math.sqrt(chord));
}

// The compass bearing from one place to another, in degrees from north.
export function bearingDeg(from: Place, to: Place): number {
  const east = (to.lon - from.lon) * Math.cos(from.lat * RADIANS_PER_DEGREE);
  const north = to.lat - from.lat;
  return (Math.atan2(east, north) / RADIANS_PER_DEGREE + 360) % 360;
}

function turnBetween(one: number, two: number): number {
  const turn = Math.abs(one - two) % 360;
  return Math.min(turn, 360 - turn);
}

// The name a tab or a list has room for: "Mount Hood" is "Hood".
const MOUNT_PREFIX = /^Mount /;
export function shortName(mountainName: string): string {
  return mountainName.replace(MOUNT_PREFIX, "");
}

function pointOf(config: MountainConfig, key: string): Place {
  const point = config.points.find((candidate) => candidate.key === key);
  if (point === undefined) throw new Error(`${config.id}: no point ${key}`);
  return point;
}

function stationOf(config: MountainConfig, key: string): MountainConfig["stations"][number] {
  const station = config.stations.find((candidate) => candidate.key === key);
  if (station === undefined) throw new Error(`${config.id}: no station ${key}`);
  return station;
}

function estimateStations(park: ParkConfig): string[] {
  if (park.snow.kind !== SNOW_KIND.ESTIMATE) return [];
  const named = park.snow.parts
    .flat()
    .flatMap((formula) => formula.terms.map((term) => term.station));
  return [...new Set(named)];
}

function nearestOf(config: MountainConfig, park: ParkConfig): NearestStation | null {
  if (park.snow.kind !== SNOW_KIND.NEAREST_STATION) return null;
  const station = stationOf(config, park.snow.station);
  return {
    key: station.key,
    name: station.name,
    miles: milesBetween(pointOf(config, park.point), station),
    heightFt: station.elevFt - park.elevFt,
  };
}

function levelAt(config: MountainConfig, park: ParkConfig): string | null {
  return config.levels.find((candidate) => candidate.point === park.point)?.id ?? null;
}

function pagePark(config: MountainConfig, park: ParkConfig, index: number): PagePark {
  return {
    key: park.key,
    name: park.name,
    shortName: shortParkName(park.name, SNO_PARK_SUFFIX),
    elevFt: park.elevFt,
    kind: park.snow.kind,
    station: "station" in park.snow ? park.snow.station : null,
    estimateStations: estimateStations(park),
    level: levelAt(config, park),
    path: index === 0 ? null : parkPath(config.id, park.name),
    nearest: nearestOf(config, park),
  };
}

const BOTH = 2;

// What a station is used for: the sno-parks whose estimate or reading it
// gives, the base it is nearest to, or context, with its side of the mountain
// when that is not the main base's side (ADR-0018's 60 degrees).
export function stationUse(config: MountainConfig, stationKey: string): string {
  const parks = config.parks.map((park, index) => pagePark(config, park, index));
  const users = parks.filter(
    (park) =>
      park.estimateStations.includes(stationKey) ||
      (park.kind === SNOW_KIND.MEASURED && park.station === stationKey),
  );
  if (users.length > 0) {
    if (users.length === parks.length && parks.length === BOTH) return "Both sno-parks";
    return users.map((park) => park.shortName).join(" and ");
  }
  const nearestTo = parks.find((park) => park.nearest?.key === stationKey);
  if (nearestTo !== undefined) return `Nearest to ${nearestTo.shortName}`;
  const main = parks[0];
  if (main === undefined) throw new Error(`${config.id} has no sno-park`);
  const side = bearingDeg(config.summit, stationOf(config, stationKey));
  const mainSide = bearingDeg(config.summit, pointOf(config, config.parks[0]?.point ?? ""));
  return turnBetween(side, mainSide) <= SAME_SIDE_DEG
    ? "Context"
    : `Context, ${compassWord(side)} side`;
}

function baseLevelsOf(config: MountainConfig): Pick<PageMountain, "baseLevels" | "seasonal"> {
  const bases = config.levels.slice(2);
  const winter = bases.find((level) => level.season === SEASON.WINTER);
  const summer = bases.find((level) => level.season === SEASON.SUMMER);
  if (bases.length === 1 && bases[0]?.season === null) {
    return { baseLevels: [bases[0].id], seasonal: null };
  }
  if (bases.length === BOTH && winter !== undefined && summer !== undefined && config.access) {
    return {
      baseLevels: [winter.id, summer.id],
      seasonal: { winter: winter.id, summer: summer.id },
    };
  }
  throw new Error(
    `${config.id}: the levels after summit and mid must be one base all year, or a winter and a summer base with an access page`,
  );
}

// A level the skyline has no mark for sits on the line between the marks
// above and below it, by its height.
function withEveryLevel(config: MountainConfig, skyline: SkylineDrawing): SkylineDrawing {
  const marked = config.levels.filter((level) => level.id in skyline.landmarks);
  const landmarks = { ...skyline.landmarks };
  for (const level of config.levels) {
    if (level.id in landmarks) continue;
    const above = marked.filter((other) => other.elevFt > level.elevFt).at(-1);
    const below = marked.find((other) => other.elevFt < level.elevFt);
    const top = above && landmarks[above.id];
    const foot = below && landmarks[below.id];
    if (!above || !below || !top || !foot) {
      throw new Error(`${config.id}: the skyline has no marks around the ${level.id} level`);
    }
    const share = (above.elevFt - level.elevFt) / (above.elevFt - below.elevFt);
    landmarks[level.id] = {
      x: top.x + (foot.x - top.x) * share,
      y: top.y + (foot.y - top.y) * share,
      ground_ft: level.elevFt,
    };
  }
  return { ...skyline, landmarks };
}

export function toPageMountain(config: MountainConfig, skyline: SkylineDrawing): PageMountain {
  const [summit, mid] = config.levels;
  if (summit === undefined || mid === undefined) {
    throw new Error(`${config.id}: the levels must start with the summit and mid-mountain`);
  }
  const stations = config.page.stationOrder.map((key) => ({
    key,
    name: stationOf(config, key).name,
    use: stationUse(config, key),
  }));
  return {
    id: config.id,
    name: config.name,
    shortName: shortName(config.name),
    summit: { lat: config.summit.lat, lon: config.summit.lon },
    parks: config.parks.map((park, index) => pagePark(config, park, index)),
    stations,
    levels: config.levels.map(({ id, name, place, elevFt, season }) => ({
      id,
      name,
      place,
      elevFt,
      season,
    })),
    summitLevel: summit.id,
    midLevel: mid.id,
    ...baseLevelsOf(config),
    access: config.access && { key: config.access.key, usuallyClosed: config.access.usuallyClosed },
    skyline: withEveryLevel(config, skyline),
    aimHeightM: config.page.aimHeightM,
    openingCloser: config.page.openingCloser,
    viewFrom: compassWord(bearingDeg(config.summit, config.ground.view.viewpoint)),
  };
}

export function mainPark(mountain: PageMountain): PagePark {
  const park = mountain.parks[0];
  if (park === undefined) throw new Error(`${mountain.id} has no sno-park`);
  return park;
}

export function parkByKey(mountain: PageMountain, key: string): PagePark {
  const park = mountain.parks.find((candidate) => candidate.key === key);
  if (park === undefined) throw new Error(`${mountain.id} has no sno-park ${key}`);
  return park;
}

export function levelOf(mountain: PageMountain, id: string): PageLevel {
  const level = mountain.levels.find((candidate) => candidate.id === id);
  if (level === undefined) throw new Error(`${mountain.id} has no level ${id}`);
  return level;
}
