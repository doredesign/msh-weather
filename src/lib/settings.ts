import site from "../../site.json" with { type: "json" };
import { MOUNTAIN_ID, TERRAIN_ROOT } from "./groundSettings";
import { mountainPath, parkPath } from "./peakPaths";

// The one home of the page's settings: where the data lives, the sno-parks and
// stations, the thresholds the page shows, the Bivouac rule, the links and the
// credits. Everything else imports from here (CLAUDE.md, Every setting has one
// home). docs/Data-sources.md is the source of the credit wording.

// The site's address has one home, site.json at the repo's root, which the
// build (astro.config.mjs) and the pipeline's User-Agent read too. The
// workflow and wrangler.jsonc cannot import it; workflowFiles.test.ts holds
// them to it.
export const SITE_URL = site.origin;
export const SITE_TITLE = "Mount St. Helens snow and weather";
export const SITE_DESCRIPTION =
  "Snow at Marble Mountain Sno-Park and weather on Mount St. Helens, refreshed twice a day.";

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
export const SATELLITE_ALT =
  "Mount St. Helens from the south-southeast, as the latest clear satellite passes show it";

// The data is a day old, and says so, after this many hours.
export const STALE_AFTER_HOURS = 30;
export const TIME_ZONE = "America/Los_Angeles";
export const LOCALE = "en-US";

// ---------------------------------------------------------------------------
// The sno-parks and the SNOTEL stations.
// ---------------------------------------------------------------------------
export const PARK = { MARBLE: "marble", LONE_BUTTE: "lonebutte" } as const;
export type ParkKey = (typeof PARK)[keyof typeof PARK];
export const PARK_KEYS: readonly ParkKey[] = [PARK.MARBLE, PARK.LONE_BUTTE];
// The main page is Marble Mountain's; Lone Butte has a page of its own (plan 04).
export const MAIN_PARK: ParkKey = PARK.MARBLE;
// Each mountain's pages sit at peak/<id>/ (ADR-0017, peakPaths.ts); the old
// addresses forward there (public/_redirects).
export const MAIN_PAGE_PATH = mountainPath(MOUNTAIN_ID);
export const LONE_BUTTE_PATH = parkPath(MOUNTAIN_ID, "Lone Butte Sno-Park");
export const LONE_BUTTE_TITLE = "Lone Butte Sno-Park snow";
export const LONE_BUTTE_DESCRIPTION =
  "Estimated snow depth and the 7-day forecast at Lone Butte Sno-Park, refreshed twice a day.";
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
// The old page's link fragment for Lone Butte, still honored: it opens Lone Butte's page.
export const LONE_BUTTE_HASH = "lone-butte";
export const SNO_PARK_SUFFIX = " Sno-Park";

export const STATION = {
  PEPPER_CREEK: "pc",
  JUNE_LAKE: "jl",
  SPENCER_MEADOW: "sm",
  SHEEP_CANYON: "sc",
  SURPRISE_LAKES: "sl",
  SWIFT_CREEK: "sw",
} as const;
export type StationKey = (typeof STATION)[keyof typeof STATION];
export const STATION_ORDER: readonly StationKey[] = [
  STATION.PEPPER_CREEK,
  STATION.JUNE_LAKE,
  STATION.SPENCER_MEADOW,
  STATION.SHEEP_CANYON,
  STATION.SURPRISE_LAKES,
  STATION.SWIFT_CREEK,
];
export const STATION_USE: Record<StationKey, string> = {
  [STATION.JUNE_LAKE]: "Marble Mountain",
  [STATION.PEPPER_CREEK]: "Both sno-parks",
  [STATION.SPENCER_MEADOW]: "Lone Butte",
  [STATION.SURPRISE_LAKES]: "Lone Butte",
  [STATION.SWIFT_CREEK]: "Context",
  [STATION.SHEEP_CANYON]: "Context, west side",
};
// The stations each sno-park's estimate is worked out from, in the order the
// season chart's readout lists their measured depth (the old page's order).
export const PARK_STATIONS: Record<ParkKey, readonly StationKey[]> = {
  [PARK.MARBLE]: [STATION.JUNE_LAKE, STATION.PEPPER_CREEK],
  [PARK.LONE_BUTTE]: [STATION.SPENCER_MEADOW, STATION.SURPRISE_LAKES, STATION.PEPPER_CREEK],
};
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
export const LEVEL = {
  SUMMIT: "summit",
  MID: "mid",
  MARBLE: "marble",
  BIVOUAC: "bivouac",
} as const;
export type LevelId = (typeof LEVEL)[keyof typeof LEVEL];
export type BaseLevelId = typeof LEVEL.MARBLE | typeof LEVEL.BIVOUAC;
// The mountain forecast's level at the main page's sno-park (MAIN_PARK).
export const MAIN_PARK_LEVEL: LevelId = LEVEL.MARBLE;
// What the elevation picker selects: the base is whichever base level is in use.
export const PICK = { SUMMIT: "summit", MID: "mid", BASE: "base" } as const;
export type Pick = (typeof PICK)[keyof typeof PICK];
// The official elevations the picker's labels show, in feet.
export const LEVEL_FT: Record<LevelId, number> = {
  [LEVEL.SUMMIT]: 8363,
  [LEVEL.MID]: 6000,
  [LEVEL.BIVOUAC]: 3700,
  [LEVEL.MARBLE]: 2700,
};
// NWAC rates danger above, near and below treeline; each level keeps a slot for it.
export const TREELINE_BAND: Record<Pick, string> = {
  [PICK.SUMMIT]: "above",
  [PICK.MID]: "near",
  [PICK.BASE]: "below",
};
// When the Forest Service status can't be read, the Bivouac counts as closed
// from this day (December 15) to this day (May 15), as on the old page.
export const BIVOUAC_USUALLY_CLOSED = {
  FROM: { MONTH: 12, DAY: 15 },
  TO: { MONTH: 5, DAY: 15 },
} as const;
// The next 24 hours: this many 3-hourly steps and this many 12-hour periods.
export const NEXT_DAY_STEPS = 9;
export const NEXT_DAY_PERIODS = 2;
// Below this elevation the wind is near-ground wind; above, free-air wind.
export const NEAR_GROUND_WIND_BELOW_FT = 4500;
// Where sunrise and sunset are worked out for the chart's nights: the summit.
export const SUN_PLACE = { LAT: 46.1912, LON: -122.1944 } as const;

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
export const MOUNTAIN_FORECAST_URL = "https://www.mountain-forecast.com/";
export const ECMWF_URL = "https://www.ecmwf.int";
export const CC_BY_URL = "https://creativecommons.org/licenses/by/4.0/";
export const NODECREEK_URL = "https://nodecreek.com";

// A source for one sno-park names it; the rest are about the mountain or both.
export interface SourceLink {
  url: string;
  title: string;
  park: ParkKey | null;
}
export const OTHER_SOURCES: readonly SourceLink[] = [
  {
    url: "https://www.mshinstitute.org/current-conditions",
    title: "Mount St. Helens Institute: current conditions",
    park: null,
  },
  {
    url: "https://nwac.us/avalanche-forecast/#/west-slopes-south",
    title: "NWAC avalanche forecast, West Slopes South",
    park: null,
  },
  { url: NWAC_WEATHER_URL, title: "NWAC mountain weather forecast", park: null },
  {
    url: "https://forecast.weather.gov/MapClick.php?lat=46.1298&lon=-122.1712",
    title: "NWS point forecast: Marble Mountain",
    park: PARK.MARBLE,
  },
  {
    url: "https://forecast.weather.gov/MapClick.php?lat=46.0443&lon=-121.8590",
    title: "NWS point forecast: Lone Butte",
    park: PARK.LONE_BUTTE,
  },
  {
    url: "https://forecast.weather.gov/product.php?site=PQR&issuedby=PQR&product=AFD",
    title: "NWS Portland forecast discussion",
    park: null,
  },
  {
    url: "https://parks.wa.gov/find-sno-parks/marble-mountain-sno-park",
    title: "WA State Parks: Marble Mountain Sno-Park",
    park: PARK.MARBLE,
  },
  {
    url: "https://parks.wa.gov/find-sno-parks/lone-butte-sno-park",
    title: "WA State Parks: Lone Butte grooming log",
    park: PARK.LONE_BUTTE,
  },
  {
    url: "https://www.fs.usda.gov/r06/giffordpinchot/recreation/sno-park-marble-mountain",
    title: "Forest Service: Marble Mountain Sno-Park",
    park: PARK.MARBLE,
  },
  {
    url: "https://www.fs.usda.gov/r06/giffordpinchot/recreation/sno-park-lone-butte",
    title: "Forest Service: Lone Butte Sno-Park",
    park: PARK.LONE_BUTTE,
  },
  {
    url: "https://www.fs.usda.gov/r06/giffordpinchot/recreation/forest-road-30wind-river-highway",
    title: "Forest Road 30 plowing to Lone Butte",
    park: PARK.LONE_BUTTE,
  },
  {
    url: "https://www.nohrsc.noaa.gov/interactive/html/map.html",
    title: "NOAA interactive snow map",
    park: null,
  },
  { url: MOUNTAIN_FORECAST_URL, title: "Mountain-Forecast", park: null },
  { url: "https://cliffmass.blogspot.com/", title: "Cliff Mass Weather Blog", park: null },
];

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
  TAIL: ". ECMWF does not accept any liability whatsoever for any error or omission in the data, their availability, or for any loss or damage arising from their use. Subset to the Mount St. Helens area and turned into charts.",
} as const;
export const CALIBRATION_CREDIT =
  "Calibrated against Forest Service sno-park depths printed weekly in The Columbian, 2013 to 2017.";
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
export const TERRAIN_DIRECTORY = `${TERRAIN_ROOT}${MOUNTAIN_ID}/`;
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
  AIM_HEIGHT_M: 1450, // the camera circles and aims at this height over the center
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
