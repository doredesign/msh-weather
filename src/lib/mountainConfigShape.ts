// The shape of a mountain's config, mountains/<id>.json (plan 08): its field
// names, the values its kinds take, and the types the site reads it into.
// mountainConfig.ts checks a file against it, as the pipeline's
// mountain_read.py does.

import type { RouteLayer } from "./settings";

export const SEASON = { WINTER: "winter", SUMMER: "summer" } as const;
export type Season = (typeof SEASON)[keyof typeof SEASON];
export const SEASONS: readonly string[] = Object.values(SEASON);

// The config's field names, as mountains/*.json writes them.
export const KEY = {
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
  SNOW: "snow",
  KIND: "kind",
  NOTES: "notes",
  SOURCE: "source",
  WHO: "who",
  FETCH_URL: "fetch_url",
  LINK_PREFIX: "link_prefix",
  NOTE_FOR: "note_for",
  BRIEF: "brief",
  MAX_CHARS: "max_chars",
  WINDOW: "window",
  START: "start",
  ENDS: "ends",
  GROUND: "ground",
  CENTER: "center",
  GRID_HALF_M: "grid_half_m",
  RADIUS_M: "radius_m",
  VIEW: "view",
  VIEWPOINT: "viewpoint",
  EYE_M: "eye_m",
  HALF_WIDTH_DEG: "half_width_deg",
  USUALLY_CLOSED: "usually_closed",
  FROM: "from",
  TO: "to",
  MONTH: "month",
  DAY: "day",
  PAGE: "page",
  AIM_HEIGHT_M: "aim_height_m",
  OPENING_CLOSER: "opening_closer",
  NWAC_WEATHER_LINE: "nwac_weather_line",
  STATION_ORDER: "station_order",
  REPORTS_INTRO: "reports_intro",
  WRITTEN_SOURCES: "written_sources",
  COARSE_MODEL_FT: "coarse_model_ft",
  CALIBRATION_CREDIT: "calibration_credit",
  ABOUT_ESTIMATE: "about_estimate",
  PARK: "park",
  ROUTE_LAYERS: "route_layers",
  LAYER: "layer",
  NOTE: "note",
  LINKS_PEEK: "links_peek",
  LINKS: "links",
  TITLE: "title",
} as const;

// Where a base's snow depth comes from (ADR-0018, Q-0015): a fitted estimate,
// a station at the base, the nearest station that passes ADR-0018's rule, or
// no number at all.
export const SNOW_KIND = {
  ESTIMATE: "estimate",
  MEASURED: "measured",
  NEAREST_STATION: "nearest_station",
  NONE: "none",
} as const;
export type SnowKind = (typeof SNOW_KIND)[keyof typeof SNOW_KIND];

// A written source's note is for one sno-park (by key) or for the forecasters.
export const NOTE_FOR_FORECASTERS = "forecasters";

export const SOURCE_KIND = { PAGE: "page", BLOG_FEED: "blog_feed" } as const;
export type SourceKind = (typeof SOURCE_KIND)[keyof typeof SOURCE_KIND];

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
  kind: typeof SNOW_KIND.ESTIMATE;
  fit: string;
  parts: Formula[][];
  outcomes: { formulas: (number | null)[]; method: string; typicalErrorIn: number }[];
}

export type BaseSnow =
  | EstimateConfig
  | { kind: typeof SNOW_KIND.MEASURED | typeof SNOW_KIND.NEAREST_STATION; station: string }
  | { kind: typeof SNOW_KIND.NONE };

export interface ParkConfig {
  key: string;
  name: string;
  point: string;
  elevFt: number;
  snow: BaseSnow;
}

export interface LatLon {
  lat: number;
  lon: number;
}

export interface NoteSourceConfig {
  key: string;
  source: string;
  who: string | null;
  fetchUrl: string;
  linkPrefix: string;
  noteFor: string;
  kind: SourceKind;
  brief: string;
  maxChars: number;
  window: { start: string; ends: string[] } | null;
}

// The square of ground the satellite view and the 3D view cover, and where
// the header's skyline is seen from.
export interface GroundConfig {
  center: LatLon;
  gridHalfM: number;
  radiusM: number;
  view: { viewpoint: LatLon; eyeM: number; halfWidthDeg: number };
}

export interface MonthDay {
  month: number;
  day: number;
}

// A Forest Service page whose status says whether the climbing season's base
// is open, and the days it counts as closed when the page cannot be read.
export interface AccessConfig {
  key: string;
  url: string;
  usuallyClosed: { from: MonthDay; to: MonthDay };
}

// A link under "Other sources worth checking": for one sno-park (its key) or all.
export interface PageLinkConfig {
  title: string;
  url: string;
  park: string | null;
}

// The page's words and links that no rule over the rest of the config gives
// (mountainConfigPage.ts). coarseModelFt is null where it has not been looked
// up; calibrationCredit and aboutEstimate show only with a fitted estimate.
export interface PageCopyConfig {
  // The 3D view circles and aims at this height over the center, set so its
  // opening view sits where the still has the mountain (St. Helens' by hand, plan 03).
  aimHeightM: number;
  // The 3D view opens this share of the still's distance away (St. Helens' 0.84, plan 03).
  openingCloser: number;
  stationOrder: string[];
  // The NWAC card's line, or null where NWAC's forecast does not cover the mountain.
  nwacWeatherLine: string | null;
  reportsIntro: string;
  writtenSources: string;
  coarseModelFt: number | null;
  calibrationCredit: string | null;
  aboutEstimate: [park: string, text: string][];
  routeLayers: { layer: RouteLayer; name: string; note: string }[];
  linksPeek: string;
  links: PageLinkConfig[];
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
  access: AccessConfig | null;
  notes: NoteSourceConfig[];
  ground: GroundConfig;
  page: PageCopyConfig;
}
