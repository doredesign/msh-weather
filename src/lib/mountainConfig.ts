// One mountain's config, mountains/<id>.json (plan 08): the check that a
// config has the shape the pipeline reads (pipeline/src/pipeline/mountain.py
// and mountain_read.py check the same file the same way), then typed. The
// site builds a page per mountain from it at /peak/<id> (ADR-0017).

import { Reader } from "./configReader";
import { checkNotes, readGround, readNoteSource } from "./mountainConfigNotes";
import { checkPage, readAccess, readPage } from "./mountainConfigPage";
import type {
  BaseSnow,
  Box,
  EstimateConfig,
  Formula,
  MountainConfig,
  MountainLevelConfig,
  Season,
  StationConfig,
} from "./mountainConfigShape";
import { KEY, SEASONS, SNOW_KIND } from "./mountainConfigShape";

export type * from "./mountainConfigShape";
export { NOTE_FOR_FORECASTERS, SEASON, SNOW_KIND, SOURCE_KIND } from "./mountainConfigShape";

function readBox(box: Reader): Box {
  return {
    north: box.num(KEY.NORTH),
    south: box.num(KEY.SOUTH),
    west: box.num(KEY.WEST),
    east: box.num(KEY.EAST),
  };
}

function readLevel(level: Reader): MountainLevelConfig {
  const season = level.optionalStr(KEY.SEASON);
  if (season !== null && !SEASONS.includes(season)) {
    throw new Error(`Unknown season ${season} at level ${level.str(KEY.ID)}`);
  }
  return {
    id: level.str(KEY.ID),
    name: level.str(KEY.NAME),
    place: level.str(KEY.PLACE),
    point: level.str(KEY.POINT),
    elevFt: level.whole(KEY.ELEV_FT),
    season: season as Season | null,
  };
}

function readFormula(formula: Reader): Formula {
  return {
    terms: formula.children(KEY.TERMS).map((term) => ({
      station: term.str(KEY.STATION),
      coefficient: term.num(KEY.COEFFICIENT),
    })),
    intercept: formula.num(KEY.INTERCEPT),
    readings: formula.whole(KEY.READINGS),
    looErrorIn: formula.num(KEY.LOO_ERROR_IN),
  };
}

function formulaIndex(value: unknown, where: string): number | null {
  if (value === null || (typeof value === "number" && Number.isInteger(value))) {
    return value;
  }
  throw new Error(`Expected a formula's index or null in ${where}, got ${JSON.stringify(value)}`);
}

function readEstimate(estimate: Reader): EstimateConfig {
  return {
    kind: SNOW_KIND.ESTIMATE,
    fit: estimate.str(KEY.FIT),
    parts: estimate.nestedChildren(KEY.PARTS).map((part) => part.map(readFormula)),
    outcomes: estimate.children(KEY.OUTCOMES).map((outcome) => ({
      formulas: outcome.list(KEY.FORMULAS).map((value) => formulaIndex(value, KEY.OUTCOMES)),
      method: outcome.str(KEY.METHOD),
      typicalErrorIn: outcome.whole(KEY.TYPICAL_ERROR_IN),
    })),
  };
}

const SNOW_KINDS = Object.values(SNOW_KIND);

function readSnow(snow: Reader): BaseSnow {
  const kind = snow.oneOf(KEY.KIND, SNOW_KINDS);
  switch (kind) {
    case SNOW_KIND.ESTIMATE:
      return readEstimate(snow);
    case SNOW_KIND.MEASURED:
    case SNOW_KIND.NEAREST_STATION:
      return { kind, station: snow.str(KEY.STATION) };
    case SNOW_KIND.NONE:
      return { kind };
  }
}

function snowStations(snow: BaseSnow): string[] {
  switch (snow.kind) {
    case SNOW_KIND.ESTIMATE:
      return snow.parts.flat().flatMap((formula) => formula.terms.map((term) => term.station));
    case SNOW_KIND.MEASURED:
    case SNOW_KIND.NEAREST_STATION:
      return [snow.station];
    case SNOW_KIND.NONE:
      return [];
  }
}

function checkSnowStations(config: MountainConfig, file: string): void {
  const stations = config.stations.map((station) => station.key);
  for (const park of config.parks) {
    const unknown = snowStations(park.snow).filter((station) => !stations.includes(station));
    if (unknown.length > 0) {
      throw new Error(
        `Reading ${file}: ${park.key}'s snow names unknown stations ${unknown.join(", ")}`,
      );
    }
  }
}

function readStation(station: Reader): StationConfig {
  return {
    key: station.str(KEY.KEY),
    name: station.str(KEY.NAME),
    triplet: station.str(KEY.TRIPLET),
    lat: station.num(KEY.LAT),
    lon: station.num(KEY.LON),
    elevFt: station.whole(KEY.ELEV_FT),
    nwsGrid: station.str(KEY.NWS_GRID),
    nohrscId: station.optionalStr(KEY.NOHRSC_ID),
  };
}

function checkPointsExist(config: MountainConfig, file: string): void {
  const points = config.points.map((point) => point.key);
  const users = [...config.levels, ...config.parks.map((park) => ({ ...park, id: park.key }))];
  for (const user of users) {
    if (!points.includes(user.point)) {
      throw new Error(
        `Reading ${file}: ${user.id} names point ${user.point}, not one of ${points.join(", ")}`,
      );
    }
  }
}

export function toMountainConfig(raw: unknown, file: string): MountainConfig {
  const top = Reader.of(file, raw);
  const summit = top.child(KEY.SUMMIT);
  const nomads = top.child(KEY.NOMADS);
  const config: MountainConfig = {
    id: top.str(KEY.ID),
    name: top.str(KEY.NAME),
    summit: {
      lat: summit.num(KEY.LAT),
      lon: summit.num(KEY.LON),
      elevFt: summit.whole(KEY.ELEV_FT),
    },
    nwsOffice: top.str(KEY.NWS_OFFICE),
    nomads: {
      gfsBox: readBox(nomads.child(KEY.GFS_BOX)),
      hrrrBox: readBox(nomads.child(KEY.HRRR_BOX)),
    },
    points: top.children(KEY.POINTS).map((point) => ({
      key: point.str(KEY.KEY),
      lat: point.num(KEY.LAT),
      lon: point.num(KEY.LON),
      nwsGrid: point.str(KEY.NWS_GRID),
    })),
    levels: top.children(KEY.LEVELS).map(readLevel),
    stations: top.children(KEY.STATIONS).map(readStation),
    parks: top.children(KEY.PARKS).map((park) => ({
      key: park.str(KEY.KEY),
      name: park.str(KEY.NAME),
      point: park.str(KEY.POINT),
      elevFt: park.whole(KEY.ELEV_FT),
      snow: readSnow(park.child(KEY.SNOW)),
    })),
    access: readAccess(top, file),
    notes: top.children(KEY.NOTES).map(readNoteSource),
    ground: readGround(top.child(KEY.GROUND), file),
    page: readPage(top),
  };
  checkPointsExist(config, file);
  checkSnowStations(config, file);
  checkNotes(config, file);
  checkPage(config, file);
  return config;
}
