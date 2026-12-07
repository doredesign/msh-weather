"""The forecast's settings: models, hours, addresses, units and thresholds (forecast.py).

Moved from the artifact's forecast.py (reference/artifact-2026-12-02/tools/)
without changing a value; every number here is one the forecast math used
inline. They change only through a plan (CLAUDE.md).
"""

import datetime as dt
from enum import StrEnum

from pipeline.settings import AWDB_DATA_URL, PACIFIC

PT = PACIFIC
UTC = dt.UTC


class Model(StrEnum):
    """The five sources, in the order forecast.json lists them."""

    GFS = "gfs"
    IFS = "ifs"
    AIFS = "aifs"
    HRRR = "hrrr"
    NWS = "nws"


LABELS: dict[str, str] = {
    Model.GFS: "GFS (US)",
    Model.IFS: "ECMWF (Europe)",
    Model.AIFS: "ECMWF AI",
    Model.HRRR: "HRRR (US, 3 km)",
    Model.NWS: "NWS forecast",
}

# --- Units -------------------------------------------------------------------

FT = 0.3048  # meters in a foot
MM_PER_IN = 25.4
MS_TO_MPH = 2.23694
KMH_PER_MS = 3.6
KELVIN = 273.15

# --- Model hours and how far back to look for a complete run ----------------

GFS_HOURS = range(0, 145, 3)
HRRR_HOURS = range(0, 49, 3)  # 3-hourly is all the charts use, and NOMADS is slow
ECMWF_HOURS = range(0, 145, 3)
AIFS_HOURS = range(0, 145, 6)
GFS_BUCKET_H = 6  # GFS precip buckets restart every 6 h
CYCLE_H = 6
NOMADS_LOOKBACK_H = 30
ECMWF_LOOKBACK_H = 36
ECMWF_LAST_STEP_H = 144
RUN_DAY_FORMAT = "%Y%m%d"

# --- Addresses ---------------------------------------------------------------

NOMADS = "https://nomads.ncep.noaa.gov"
GFS_RUN_INDEX = NOMADS + (
    "/pub/data/nccf/com/gfs/prod/gfs.{day}/{cycle:02d}/atmos/gfs.t{cycle:02d}z.pgrb2.0p25.f144.idx"
)
GFS_FILTER = NOMADS + (
    "/cgi-bin/filter_gfs_0p25.pl?dir=%2Fgfs.{day}%2F{cycle:02d}%2Fatmos"
    "&file=gfs.t{cycle:02d}z.pgrb2.0p25.f{hour:03d}{levels}"
    "&lev_surface=on&lev_10_m_above_ground=on{variables}{subregion}"
)
GFS_PRESSURE_LEVELS = (500, 600, 650, 700, 750, 800, 850, 900, 925, 950)
GFS_LEVEL_PARAM = "&lev_{level}_mb=on"
GFS_VARIABLES = "&var_HGT=on&var_TMP=on&var_UGRD=on&var_VGRD=on&var_APCP=on"
GFS_SUBREGION = "&subregion=&toplat={north}&bottomlat={south}&leftlon={west}&rightlon={east}"
GFS_LON_OFFSET = 360  # GFS longitudes run 0 to 360 degrees east
GFS_FILE = "gfs_{hour:03d}.grb"

HRRR_RUN_INDEX = (
    NOMADS + "/pub/data/nccf/com/hrrr/prod/hrrr.{day}/conus/hrrr.t{cycle:02d}z.wrfsfcf48.grib2.idx"
)
HRRR_FILTER = NOMADS + (
    "/cgi-bin/filter_hrrr_2d.pl?dir=%2Fhrrr.{day}%2Fconus"
    "&file=hrrr.t{cycle:02d}z.wrfsfcf{hour:02d}.grib2&{query}"
)
HRRR_QUERY = (
    "lev_700_mb=on&lev_850_mb=on&lev_surface=on&lev_2_m_above_ground=on&lev_10_m_above_ground=on"
    "&var_HGT=on&var_TMP=on&var_UGRD=on&var_VGRD=on&var_APCP=on"
    "&subregion=&toplat={north}&bottomlat={south}&leftlon={west}&rightlon={east}"
)
HRRR_FILE = "hrrr_{hour:02d}.grb"
# HRRR winds turn from its Lambert grid to true north with these.
HRRR_TRUE_LAT = 38.5
HRRR_CENTRAL_LON = 97.5

ECMWF = "https://data.ecmwf.int/forecasts"
ECMWF_STEM = ECMWF + "/{day}/{cycle:02d}z/{path}/{day}{cycle:02d}0000-{step}h-oper-fc"
ECMWF_INDEX_SUFFIX = ".index"
ECMWF_GRIB_SUFFIX = ".grib2"
IFS_PATH = "ifs/0p25/oper"
AIFS_PATH = "aifs-single/0p25/oper"
ECMWF_LEVELS = ("925", "850", "700", "600", "500")
ECMWF_WORKERS = 8

NWS_API = "https://api.weather.gov"
NWS_GRIDPOINT = NWS_API + "/gridpoints/{grid}"
AFD_LIST = NWS_API + "/products/types/AFD/locations/{office}"
AFD_PRODUCT = NWS_API + "/products/{id}"
AFD_PAGE = "https://forecast.weather.gov/product.php?site={office}&issuedby={office}&product=AFD"

SNOTEL_LOG = AWDB_DATA_URL + (
    "?stationTriplets={triplets}"
    "&elements=PREC,SNWD,WTEQ,TMAX,TMIN&duration=DAILY&beginDate={begin}&endDate={end}"
)
SNOTEL_LOG_DAYS = 3

# --- Fetching ------------------------------------------------------------------

FETCH_TIMEOUT_S = 60
FETCH_TRIES = 4
RETRY_WAIT_S = 2
RETRY_BACKOFF_S = 3
PROBE_TIMEOUT_S = 20
GRIB_TIMEOUT_S = 120
PAGE_TIMEOUT_S = 30
PREFETCH_WORKERS = 4
MODEL_WORKERS = 4

# --- The forecast math ---------------------------------------------------------

# Below this, use 10 m winds (what you feel at a trailhead), not free-air winds.
SURFACE_WIND_BELOW_FT = 4500
LAPSE = 0.0065  # K per m, used only to nudge a temperature a short way up or down
SNOW_LEVEL_TO_FREEZING_M = 300  # snow level sits ~1000 ft below freezing level
ALL_SNOW_C = 0.5
ALL_RAIN_C = 2.5
KUCHERA_PIVOT_K = 271.16
KUCHERA_MIN = 4.0
KUCHERA_MAX = 25.0
COVERAGE_SLACK = 0.25  # a model must cover all but this share at each end of a period
WET_IN = 0.01
SNOW_SHARE_SNOW = 0.75
SNOW_SHARE_RAIN = 0.25
SUMMIT_DAYS = 6
DAILY_DAYS = 7
SERIES_STEP_H = 3
SERIES_MIN_MODELS = 2  # past the first day, the chart stops where fewer models remain
SERIES_FIRST_DAY_H = 24
SERIES_DAYS = 7
MIN_PERIOD_MODELS = 2
LOG_PARK_DAYS = 3
LOG_SUMMIT_PERIODS = 6

# How much the models must disagree for each number to count against agreement.
AGREE_MIN_MODELS = 2
AGREE_TEMP_F = 8
AGREE_WIND_MPH = 15
AGREE_SNOW_IN = 2.0
AGREE_PRECIP_IN = 0.25
AGREE_SHARE = 0.6


class Agreement(StrEnum):
    SINGLE = "single"
    HIGH = "high"
    MEDIUM = "medium"
    LOW = "low"


class PrecipType(StrEnum):
    SNOW = "snow"
    MIX = "mix"
    RAIN = "rain"
    NONE = "none"


class PeriodName(StrEnum):
    DAY = "Day"
    NIGHT = "Night"
    WHOLE_DAY = "day"


COMPASS = (
    "N",
    "NNE",
    "NE",
    "ENE",
    "E",
    "ESE",
    "SE",
    "SSE",
    "S",
    "SSW",
    "SW",
    "WSW",
    "W",
    "WNW",
    "NW",
    "NNW",
)
