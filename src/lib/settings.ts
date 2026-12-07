import site from "../../site.json" with { type: "json" };
import { TERRAIN_ROOT } from "./groundSettings";

// The one home of the page's settings that are the same for every mountain:
// where the data lives, the thresholds the page shows, the Bivouac rule, the
// shared links and the credits. Everything else imports from here (CLAUDE.md,
// Every setting has one home). What differs between mountains is each one's
// config (mountains/<id>.json), read at build time (liveMountains.ts,
// pageMountain.ts). docs/Data-sources.md is the source of the credit wording.

// The site's address has one home, site.json at the repo's root, which the
// build (astro.config.mjs) and the pipeline's User-Agent read too. The
// workflow and wrangler.jsonc cannot import it; workflowFiles.test.ts holds
// them to it.
export const SITE_URL = site.origin;

// ---------------------------------------------------------------------------
// Data: this run's JSON, fetched by the page at load from beside the site.
// ---------------------------------------------------------------------------
export const DATA_DIRECTORY = "data/";
export const DATA_FILE = {
  DATA: "data.json",
  FORECAST: "forecast.json",
  CLIMO: "climo.json",
  // The satellite view's dates (plan 02); its image is SATELLITE_IMAGE_FILE.
  SATELLITE: "satellite.json",
} as const;
export type DataFile = (typeof DATA_FILE)[keyof typeof DATA_FILE];
// The mountain rendered from recent satellite passes, beside the data.
export const SATELLITE_IMAGE_FILE = "satellite.webp";
// The top-down photo the 3D view lays on the terrain (plan 03), as the
// pipeline names it (SATELLITE_MAP_IMAGES): the same passes seen from straight
// above, cut to the 9 km circle, at the grid's own size and half of it.
export const SATELLITE_MAP_FILE = {
  LARGE: "satellite-map-1920.webp",
  SMALL: "satellite-map-960.webp",
} as const;
export type SatelliteMapFile = (typeof SATELLITE_MAP_FILE)[keyof typeof SATELLITE_MAP_FILE];
// satellite.json's field names, as the pipeline writes them (SatelliteField).
export const SATELLITE_FIELD = {
  MADE_UTC: "made_utc",
  IMAGE: "image",
  WIDTH: "width",
  HEIGHT: "height",
  DAYS_BACK: "days_back",
  PASSES: "passes",
  DATE: "date",
  SHARE: "share",
  NEVER_CLEAR_SHARE: "never_clear_share",
  // Each top-down photo: its IMAGE, WIDTH and HEIGHT.
  MAPS: "maps",
} as const;
// The satellite view's date line: a pass with at least this share of the
// ground in view is "mostly" the view, and a share under MINOR goes unmentioned.
export const SATELLITE_SHARE = { MOST: 0.5, MINOR: 0.03 } as const;

// The data is a day old, and says so, after this many hours.
export const STALE_AFTER_HOURS = 30;
export const TIME_ZONE = "America/Los_Angeles";
export const LOCALE = "en-US";

// ---------------------------------------------------------------------------
// The sno-parks and the SNOTEL stations.
// ---------------------------------------------------------------------------
// The header's "snow coming" readout adds up this many days of the middle forecast.
export const SNOW_COMING_DAYS = 3;
// When the header's second readout shows a condition instead of the snow
// coming (plan 05). First guesses, for Peter to tune.
export const READOUT_RULE = {
  // Rain on the snow: at least this much rain at the sno-park in the next
  // RAIN_DAYS days, with at least SNOW_ON_GROUND_IN on the ground.
  RAIN_IN: 0.1,
  RAIN_DAYS: 2,
  SNOW_ON_GROUND_IN: 1,
  // A day counts as the rain's day from this much rain in it.
  RAIN_DAY_IN: 0.05,
  // Summit wind in the next 24 hours, middle forecast.
  HIGH_WIND_MPH: 40,
  CALM_WIND_MPH: 20,
  // The middle forecast's snow at the sno-park over SNOW_COMING_DAYS.
  BIG_SNOW_IN: 8,
  // The estimate's rise over the last FRESH_SNOW_DAYS days.
  FRESH_SNOW_IN: 4,
  FRESH_SNOW_DAYS: 2,
  // New snow or rain at the summit in the next 24 hours that makes it news.
  STORM_SNOW_IN: 1,
  STORM_RAIN_IN: 0.1,
} as const;
export const SNO_PARK_SUFFIX = " Sno-Park";
// A base the page reports on is a sno-park when its name says so (St. Helens'
// two, Hood's Timberline); otherwise the page calls it the base (Rainier's Paradise).
export const BASE_NOUN = { SNO_PARK: "sno-park", BASE: "base" } as const;
export type BaseNoun = (typeof BASE_NOUN)[keyof typeof BASE_NOUN];

export const NRCS_REPORT_URL =
  "https://wcc.sc.egov.usda.gov/reportGenerator/view/customSingleStationReport/daily/";
export const NRCS_REPORT_QUERY = "/-30,0/WTEQ::value,SNWD::value,TOBS::value";

// ---------------------------------------------------------------------------
// Verdicts and the depths the page draws lines at, in inches.
// ---------------------------------------------------------------------------
export const VERDICT_THRESHOLD_IN = { THIN: 4, FAIR: 12, GOOD: 24 } as const;
// Past seasons count as skiable from this depth; the past-seasons chart draws it.
export const SKIABLE_DEPTH_IN = 12;
// A snow day in the climo window: readings within this many days of the date count.
export const CLIMO_WINDOW_DAYS = 4;
// The past-season record covers this many days from November 1.
export const CLIMO_LAST_DAY_INDEX = 180;
// Past seasons start their record on this day of the season (November 1).
export const SEASON_RECORD_START = { MONTH_INDEX: 10, DAY: 1 } as const;
// The water year turns over in October.
export const SEASON_START_MONTH_INDEX = 9;
export const PAST_SEASON_COUNT_TEXT = "18 past seasons";

// ---------------------------------------------------------------------------
// The snow depth chart's two views, as on the old page: the recent view shows
// this many days at once and scrolls back through the season; the whole season
// fits the width. A day is never drawn narrower than MIN_DAY_WIDTH_PX, and the
// 15th of the month is labeled once a day is at least MID_MONTH_DAY_WIDTH_PX.
// ---------------------------------------------------------------------------
export const DEPTH_RANGE = { RECENT: "recent", SEASON: "season" } as const;
export type DepthRange = (typeof DEPTH_RANGE)[keyof typeof DEPTH_RANGE];
export const DEPTH_RANGES: readonly DepthRange[] = [DEPTH_RANGE.RECENT, DEPTH_RANGE.SEASON];
export const DEPTH_RANGE_LABEL: Record<DepthRange, string> = {
  [DEPTH_RANGE.RECENT]: "Last 6 weeks",
  [DEPTH_RANGE.SEASON]: "Whole season",
};
export const RECENT_WINDOW_DAYS = 49;
export const MIN_DAY_WIDTH_PX = 3;
export const MID_MONTH_DAY_WIDTH_PX = 4;

// ---------------------------------------------------------------------------
// Weather on the mountain.
// ---------------------------------------------------------------------------
// What the elevation picker selects: the base is whichever base level is in use.
export const PICK = { SUMMIT: "summit", MID: "mid", BASE: "base" } as const;
export type Pick = (typeof PICK)[keyof typeof PICK];
// NWAC rates danger above, near and below treeline; each level keeps a slot for it.
export const TREELINE_BAND: Record<Pick, string> = {
  [PICK.SUMMIT]: "above",
  [PICK.MID]: "near",
  [PICK.BASE]: "below",
};
// The next 24 hours: this many 3-hourly steps and this many 12-hour periods.
export const NEXT_DAY_STEPS = 9;
export const NEXT_DAY_PERIODS = 2;
// Below this elevation the wind is near-ground wind; above, free-air wind.
export const NEAR_GROUND_WIND_BELOW_FT = 4500;

export const MODEL = { NWS: "nws", IFS: "ifs", AIFS: "aifs", GFS: "gfs", HRRR: "hrrr" } as const;
export type ModelKey = (typeof MODEL)[keyof typeof MODEL];
export const MODEL_ORDER: readonly ModelKey[] = [
  MODEL.NWS,
  MODEL.IFS,
  MODEL.AIFS,
  MODEL.GFS,
  MODEL.HRRR,
];
// The model runs named under the mountain chart.
export const RUN_MODELS: readonly ModelKey[] = [MODEL.GFS, MODEL.IFS, MODEL.AIFS, MODEL.HRRR];

// ---------------------------------------------------------------------------
// Climbers Bivouac: its status is loud for this many days after the date the
// Forest Service puts at the start of its conditions line, then one quiet line
// (ADR-0003). `?today=YYYY-MM-DD` sets the date the page compares against.
// ---------------------------------------------------------------------------
export const BIVOUAC_NEWS_DAYS = 14;
export const TODAY_PARAM = "today";

// ---------------------------------------------------------------------------
// Links. Mountain-Forecast is linked at its home page only (its terms).
// ---------------------------------------------------------------------------
export const NWAC_WEATHER_URL = "https://nwac.us/mountain-weather-forecast/";
export const NWAC_HOST = "https://nwac.us/";
// A zone's own avalanche forecast is at this address and the zone's slug
// (avalanche.org's map layer, checked 2026-12-07); NWAC's old "#/zone" links
// land on its page of all zones.
export const NWAC_ZONE_FORECAST = "https://nwac.us/forecasts/avalanche/";
export const MOUNTAIN_FORECAST_URL = "https://www.mountain-forecast.com/";
export const ECMWF_URL = "https://www.ecmwf.int";
// Each NWS forecast office whose discussion a mountain's page quotes, by its id
// (the config's nws_office), as the page names it.
export const NWS_OFFICE_NAME: Readonly<Record<string, string>> = {
  SEW: "Seattle",
  PQR: "Portland",
  PDT: "Pendleton",
  MFR: "Medford",
};
export const CC_BY_URL = "https://creativecommons.org/licenses/by/4.0/";
export const NODECREEK_URL = "https://nodecreek.com";

// ---------------------------------------------------------------------------
// Credits, worded as docs/Data-sources.md requires.
// ---------------------------------------------------------------------------
export const FOOTER_CREDIT =
  "Data: NOAA and the National Weather Service (GFS, HRRR, api.weather.gov, NOHRSC), USDA NRCS SNOTEL, USDA Forest Service, ECMWF; mountain profile: U.S. Geological Survey 3DEP; satellite view: Copernicus Sentinel-2. Not affiliated with or endorsed by any of them. Not an official forecast.";
export const AI_SUMMARY_LABEL = "Summary written by AI; check the source.";
export const ECMWF_CREDIT = {
  LEAD: "This service is based on data and products of the European Centre for Medium-Range Weather Forecasts (ECMWF). Source ",
  SOURCE_TEXT: "www.ecmwf.int",
  LICENSE_LEAD: ". Licence: ",
  LICENSE_TEXT: "CC BY 4.0",
} as const;
// Under the satellite view, the Copernicus legal notice's wording with the year
// or years of the passes shown, then the terrain's.
export const SATELLITE_CREDIT = {
  LEAD: "Contains modified Copernicus Sentinel data",
  TERRAIN: "Terrain: U.S. Geological Survey 3DEP.",
} as const;
export const COPYRIGHT_YEAR = 2026;

// ---------------------------------------------------------------------------
// The satellite view in 3D (plan 03, ADR-0012): fixed files built once by
// scripts/mountain-setup.py and kept in the R2 bucket
// (groundSettings.ts), and the limits Peter settled by hand in plan 03's
// prototype.
// ---------------------------------------------------------------------------
export function terrainDirectory(mountainId: string): string {
  return `${TERRAIN_ROOT}${mountainId}/`;
}
export { TERRAIN_FILE } from "./groundSettings";
// The still's width in degrees, as MSH_SCENE draws it (2 x half_width_deg in
// pipeline/src/pipeline/satellite_settings.py); the 3D view keeps its scale.
export const STILL_WIDE_DEG = 32;
export const MOUNTAIN_3D = {
  // The outer band of the circle the blur softens, and the last meters it cuts.
  EDGE_BAND_M: 1500,
  EDGE_SMOOTH_M: 60,
  BLUR_MAX_BIAS: 4.5, // texture detail dropped at the very edge (2^4.5 = 22x softer)
  HAZE_MAX: 0.3, // how much of the sky's color the farthest ground takes on
  HAZE_NEAR_M: 14_000,
  HAZE_FAR_M: 30_000,
  OPENING_CLOSER: 0.84, // the opening view's distance, as a share of the still's
  AIM_IN_STILL: 0.5, // where the aim point sits, down the still-sized box
  HEADROOM: 0.6, // canvas height above the still-sized box, as a share of it
  TILT_MIN_DEG: 1,
  TILT_MAX_DEG: 35,
  TILT_SEARCH_STEP_DEG: 0.5,
  PHOTO_CELL_M: 10,
  // Zoom stops when a photo pixel covers this many CSS pixels at the aim point.
  CLOSEST_CSS_PX_PER_PHOTO_PX: 2,
  GROUND_CLEARANCE_M: 150,
  NEAR_M: 50,
  FAR_M: 90_000,
  TURN_DEG_PER_PX: 0.3,
  TILT_DEG_PER_PX: 0.15,
  TOUCH_TILT_DEG_PER_PX: 0.25,
  KEY_TURN_DEG: 6,
  ZOOM_STEP: 1.35,
  WHEEL_ZOOM_PER_DELTA: 0.006,
  WHEEL_DELTA_CAP: 60,
  TOUCH_SLOP_PX: 8,
  ANIMATE_MS: 420,
  MAX_PIXEL_RATIO: 2,
  // A phone narrower than this loads the smaller top-down photo.
  SMALL_PHOTO_BELOW_PX: 900,
  // How long the 3D view takes to fade in over the still.
  CROSS_FADE_MS: 400,
} as const;
// The routes' layers, as scripts/mountain-setup.py writes them into routes.json,
// in the order the routes list shows them. Off when the page opens (Peter,
// 2026-12-04).
export const ROUTE_LAYER = {
  CLIMBING: "climbing",
  LOOWIT: "loowit",
  ROADS: "roads",
  TRAILS: "trails",
} as const;
export type RouteLayer = (typeof ROUTE_LAYER)[keyof typeof ROUTE_LAYER];
export const ROUTE_LAYERS: readonly RouteLayer[] = Object.values(ROUTE_LAYER);
export const ROUTE_WIDTH_PX: Record<RouteLayer, number> = {
  [ROUTE_LAYER.CLIMBING]: 3.5,
  [ROUTE_LAYER.LOOWIT]: 3,
  [ROUTE_LAYER.ROADS]: 3,
  [ROUTE_LAYER.TRAILS]: 2.5,
};
export const ROUTE_LIFT_M = 10; // above the ground, so a line is not lost in it
// The Worm Flows and West Fork lines are this site's own (docs/Data-sources.md).
export const ROUTES_CREDIT = "Most trails and roads: U.S. Forest Service.";
