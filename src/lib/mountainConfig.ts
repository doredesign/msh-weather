// One mountain's config, mountains/<id>.json (plan 08): the check that a
// config has the shape the pipeline reads (pipeline/src/pipeline/mountain.py
// and mountain_read.py check the same file the same way), then typed. The
// site builds a page per mountain from it at /peak/<id> (ADR-0017).

type JsonRecord = Record<string, unknown>;

export const SEASON = { WINTER: "winter", SUMMER: "summer" } as const;
export type Season = (typeof SEASON)[keyof typeof SEASON];
const SEASONS: readonly string[] = Object.values(SEASON);

// The config's field names, as mountains/*.json writes them.
const KEY = {
  ID: "id",
  NAME: "name",
  SUMMIT: "summit",
  LAT: "lat",
  LON: "lon",
  ELEV_FT: "elev_ft",
  NWS_OFFICE: "nws_office",
  NOMADS: "nomads",
  GFS_BOX: "gfs_box",
  HRRR_BOX: "hrrr_box",
  NORTH: "north",
  SOUTH: "south",
  WEST: "west",
  EAST: "east",
  POINTS: "points",
  KEY: "key",
  NWS_GRID: "nws_grid",
  LEVELS: "levels",
  PLACE: "place",
  POINT: "point",
  SEASON: "season",
  STATIONS: "stations",
  TRIPLET: "triplet",
  NOHRSC_ID: "nohrsc_id",
  PARKS: "parks",
  ESTIMATE: "estimate",
  FIT: "fit",
  PARTS: "parts",
  TERMS: "terms",
  STATION: "station",
  COEFFICIENT: "coefficient",
  INTERCEPT: "intercept",
  READINGS: "readings",
  LOO_ERROR_IN: "loo_error_in",
  OUTCOMES: "outcomes",
  FORMULAS: "formulas",
  METHOD: "method",
  TYPICAL_ERROR_IN: "typical_error_in",
  ACCESS: "access",
  URL: "url",
} as const;

export interface Box {
  north: number;
  south: number;
  west: number;
  east: number;
}

export interface MountainPoint {
  key: string;
  lat: number;
  lon: number;
  nwsGrid: string;
}

export interface MountainLevelConfig {
  id: string;
  name: string;
  place: string;
  point: string;
  elevFt: number;
  season: Season | null;
}

export interface StationConfig {
  key: string;
  name: string;
  triplet: string;
  lat: number;
  lon: number;
  elevFt: number;
  nwsGrid: string;
  nohrscId: string | null;
}

export interface Formula {
  terms: { station: string; coefficient: number }[];
  intercept: number;
  readings: number;
  looErrorIn: number;
}

export interface EstimateConfig {
  fit: string;
  parts: Formula[][];
  outcomes: { formulas: (number | null)[]; method: string; typicalErrorIn: number }[];
}

export interface ParkConfig {
  key: string;
  name: string;
  point: string;
  elevFt: number;
  estimate: EstimateConfig;
}

export interface MountainConfig {
  id: string;
  name: string;
  summit: { lat: number; lon: number; elevFt: number };
  nwsOffice: string;
  nomads: { gfsBox: Box; hrrrBox: Box };
  points: MountainPoint[];
  levels: MountainLevelConfig[];
  stations: StationConfig[];
  parks: ParkConfig[];
  access: { key: string; url: string } | null;
}

// Each reader knows the file and the path inside it, so a failure names both.
class Reader {
  constructor(
    private readonly file: string,
    private readonly path: string,
    private readonly record: JsonRecord,
  ) {}

  static of(file: string, raw: unknown): Reader {
    return new Reader(file, "", Reader.recordAt(file, "", raw));
  }

  private static recordAt(file: string, path: string, raw: unknown): JsonRecord {
    if (typeof raw !== "object" || raw === null || Array.isArray(raw)) {
      throw new Error(`Reading ${file}: expected ${path || "the file"} to be an object`);
    }
    return raw as JsonRecord;
  }

  private fail(field: string, wanted: string): never {
    const value = JSON.stringify(this.record[field]);
    throw new Error(
      `Reading ${this.file}: expected ${this.at(field)} to be ${wanted}, got ${value}`,
    );
  }

  private at(field: string): string {
    return this.path ? `${this.path}.${field}` : field;
  }

  str(field: string): string {
    const value = this.record[field];
    return typeof value === "string" ? value : this.fail(field, "text");
  }

  optionalStr(field: string): string | null {
    const value = this.record[field];
    return value === null ? null : this.str(field);
  }

  num(field: string): number {
    const value = this.record[field];
    return typeof value === "number" && Number.isFinite(value)
      ? value
      : this.fail(field, "a number");
  }

  whole(field: string): number {
    const value = this.num(field);
    return Number.isInteger(value) ? value : this.fail(field, "a whole number");
  }

  child(field: string): Reader {
    return new Reader(
      this.file,
      this.at(field),
      Reader.recordAt(this.file, this.at(field), this.record[field]),
    );
  }

  has(field: string): boolean {
    return field in this.record;
  }

  list(field: string): unknown[] {
    const value = this.record[field];
    return Array.isArray(value) ? value : this.fail(field, "a list");
  }

  // A list of lists of objects, such as an estimate's parts and their formulas.
  nestedChildren(field: string): Reader[][] {
    return this.list(field).map((inner, outer) => {
      const path = `${this.at(field)}[${String(outer)}]`;
      if (!Array.isArray(inner)) {
        throw new Error(`Reading ${this.file}: expected ${path} to be a list`);
      }
      return inner.map((item: unknown, index) => {
        const itemPath = `${path}[${String(index)}]`;
        return new Reader(this.file, itemPath, Reader.recordAt(this.file, itemPath, item));
      });
    });
  }

  children(field: string): Reader[] {
    return this.list(field).map((item, index) => {
      const path = `${this.at(field)}[${String(index)}]`;
      return new Reader(this.file, path, Reader.recordAt(this.file, path, item));
    });
  }
}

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
    fit: estimate.str(KEY.FIT),
    parts: estimate.nestedChildren(KEY.PARTS).map((part) => part.map(readFormula)),
    outcomes: estimate.children(KEY.OUTCOMES).map((outcome) => ({
      formulas: outcome.list(KEY.FORMULAS).map((value) => formulaIndex(value, KEY.OUTCOMES)),
      method: outcome.str(KEY.METHOD),
      typicalErrorIn: outcome.whole(KEY.TYPICAL_ERROR_IN),
    })),
  };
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
  const access = top.has(KEY.ACCESS) ? top.child(KEY.ACCESS) : null;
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
      estimate: readEstimate(park.child(KEY.ESTIMATE)),
    })),
    access: access && { key: access.str(KEY.KEY), url: access.str(KEY.URL) },
  };
  checkPointsExist(config, file);
  return config;
}
