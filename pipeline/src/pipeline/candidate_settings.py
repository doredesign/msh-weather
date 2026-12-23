"""Every setting of the candidate inputs step (plan 13, stage A): one home.

`msh-candidates` (candidates.py) fetches inputs no number on the page uses
yet: each source's own 2 m temperature and dew point on its own ground, and
two sources the forecast does not read (ECMWF IFS at 0.1 degree and NOAA's
RRFS). The file it writes is described in source_log_settings.py. The sources
and their terms are in docs/Data-sources.md.

Every URL, field name and unit here was read at its server on 2026-12-20.
"""

from collections.abc import Mapping
from dataclasses import dataclass
from enum import StrEnum

from pipeline.source_log_settings import CandidateField, CandidateSet

# --- Fetching ---------------------------------------------------------------

# How many fields are downloaded at once. No request here goes to NOMADS.
DOWNLOAD_THREADS = 6
# A fetch that fails is tried again after each of these waits, in seconds.
# A URL the server says does not exist is not tried again.
RETRY_WAITS_S = (2.0, 4.0, 8.0, 16.0)

# Every source here starts a run at 00, 06, 12 and 18 UTC. The step takes the
# newest run whose last hour is on the server, looking back this far.
RUN_EVERY_H = 6
RUN_SEARCH_BACK_H = 36

# --- What is written --------------------------------------------------------

# How many decimals each written number keeps.
DECIMALS: Mapping[CandidateField, int] = {
    CandidateField.SURFACE_ELEV_M: 1,
    CandidateField.T2_C: 2,
    CandidateField.TD2_C: 2,
    CandidateField.PRECIP_TOTAL_MM: 2,
    CandidateField.FRZ_M: 1,
}

# --- GRIB files and their indexes -------------------------------------------


class IndexFormat(StrEnum):
    """How a GRIB file's index is written."""

    # NOAA's .idx, one line per message: number:offset:d=run:variable:level:step:
    WGRIB2 = "wgrib2"
    # ECMWF's .index, one JSON object per message, with _offset and _length
    ECMWF = "ecmwf"


class IdxVariable(StrEnum):
    """NOAA's variable names in a .idx line."""

    TEMPERATURE = "TMP"
    DEW_POINT = "DPT"
    HEIGHT = "HGT"
    PRECIPITATION = "APCP"
    WIND_EAST = "UGRD"
    WIND_NORTH = "VGRD"


class IdxLevel(StrEnum):
    """NOAA's level names in a .idx line."""

    TWO_METERS = "2 m above ground"
    TEN_METERS = "10 m above ground"
    SURFACE = "surface"
    # The lowest height at which the air is at 0 C, counted up from the ground.
    ZERO_C = "0C isotherm"


# In a .idx line an amount counted from the run's start has a step that begins
# with this ("0-3 hour acc fcst", "0-1 day acc fcst"); the hourly amount beside
# it begins with the hour before ("2-3 hour acc fcst").
IDX_RUN_TOTAL_PREFIX = "0-"
IDX_SEPARATOR = ":"
IDX_COLUMNS = 6  # number, offset, run, variable, level, step


class EcmwfParam(StrEnum):
    """ECMWF's short names, the `param` of an index line."""

    TEMPERATURE_2M = "2t"
    DEW_POINT_2M = "2d"
    TOTAL_PRECIPITATION = "tp"
    # At the surface this is the ground's geopotential: its height times g.
    # It is in the first step's file only.
    GEOPOTENTIAL = "z"


ECMWF_SURFACE = "sfc"  # the `levtype` of a field at or near the ground


class EcmwfIndexField(StrEnum):
    PARAM = "param"
    LEVTYPE = "levtype"
    OFFSET = "_offset"
    LENGTH = "_length"


@dataclass(frozen=True)
class FieldKey:
    """One field of a GRIB file, by the name and level its index gives it.

    `run_total` picks the amount counted from the run's start where the index
    lists more than one amount for the step.
    """

    name: str
    level: str
    run_total: bool = False


@dataclass(frozen=True)
class GribSource:
    """One source read from GRIB files by byte range.

    `file_url` is a step's file without its suffix, with `{date}` (YYYYMMDD),
    `{run}` (the run's hour, two digits) and `{step}` (the forecast hour) to
    fill in. `surface` is the height of the source's own ground, read once,
    from the first hour's file.
    """

    candidate_set: CandidateSet
    index_format: IndexFormat
    file_url: str
    data_suffix: str
    index_suffix: str
    hours: tuple[int, ...]
    fields: Mapping[CandidateField, FieldKey]
    surface: FieldKey


NOAA_INDEX_SUFFIX = ".idx"
ECMWF_DATA_SUFFIX = ".grib2"
ECMWF_INDEX_SUFFIX = ".index"

# NOAA's Open Data Dissemination copies on AWS: the same files NOMADS serves,
# with no spacing rule and no account.
GFS_FILE_URL = (
    "https://noaa-gfs-bdp-pds.s3.amazonaws.com/gfs.{date}/{run}/atmos/"
    "gfs.t{run}z.pgrb2.0p25.f{step:03d}"
)
HRRR_FILE_URL = (
    "https://noaa-hrrr-bdp-pds.s3.amazonaws.com/hrrr.{date}/conus/"
    "hrrr.t{run}z.wrfsfcf{step:02d}.grib2"
)
RRFS_FILE_URL = (
    "https://noaa-rrfs-ops-pds.s3.amazonaws.com/rrfs.{date}/{run}/"
    "rrfs.t{run}z.2dfld.3km.f{step:03d}.conus.grib2"
)
# ECMWF's open data portal, as forecast.py reads it. ECMWF's copy on AWS
# (https://ecmwf-forecasts.s3.eu-central-1.amazonaws.com) holds the same files
# with the same indexes, but on 2026-12-20 it answered "503 Slow Down" to
# between one request in six and two in three, and a run of 150 fetches did
# not get through five tries each. The portal answered every one.
ECMWF_PORTAL = "https://data.ecmwf.int/forecasts"
ECMWF_STEP_FILE = "{date}{run}0000-{step}h-oper-fc"
IFS_FILE_URL = ECMWF_PORTAL + "/{date}/{run}z/ifs/0p25/oper/" + ECMWF_STEP_FILE
AIFS_FILE_URL = ECMWF_PORTAL + "/{date}/{run}z/aifs-single/0p25/oper/" + ECMWF_STEP_FILE
# At 0.1 degree the surface fields have a file of their own.
IFS_01_FILE_URL = ECMWF_PORTAL + "/{date}/{run}z/ifs/0p1/oper/" + ECMWF_STEP_FILE + "-sfc"

NOAA_HUMIDITY: Mapping[CandidateField, FieldKey] = {
    CandidateField.T2_C: FieldKey(IdxVariable.TEMPERATURE, IdxLevel.TWO_METERS),
    CandidateField.TD2_C: FieldKey(IdxVariable.DEW_POINT, IdxLevel.TWO_METERS),
}
NOAA_SURFACE = FieldKey(IdxVariable.HEIGHT, IdxLevel.SURFACE)
ECMWF_HUMIDITY: Mapping[CandidateField, FieldKey] = {
    CandidateField.T2_C: FieldKey(EcmwfParam.TEMPERATURE_2M, ECMWF_SURFACE),
    CandidateField.TD2_C: FieldKey(EcmwfParam.DEW_POINT_2M, ECMWF_SURFACE),
}
ECMWF_GROUND = FieldKey(EcmwfParam.GEOPOTENTIAL, ECMWF_SURFACE)

GRIB_SOURCES: tuple[GribSource, ...] = (
    GribSource(
        candidate_set=CandidateSet.GFS,
        index_format=IndexFormat.WGRIB2,
        file_url=GFS_FILE_URL,
        data_suffix="",
        index_suffix=NOAA_INDEX_SUFFIX,
        hours=tuple(range(0, 145, 3)),
        fields=NOAA_HUMIDITY,
        surface=NOAA_SURFACE,
    ),
    GribSource(
        candidate_set=CandidateSet.HRRR,
        index_format=IndexFormat.WGRIB2,
        file_url=HRRR_FILE_URL,
        data_suffix="",
        index_suffix=NOAA_INDEX_SUFFIX,
        hours=tuple(range(0, 49, 3)),
        fields=NOAA_HUMIDITY,
        surface=NOAA_SURFACE,
    ),
    GribSource(
        candidate_set=CandidateSet.IFS,
        index_format=IndexFormat.ECMWF,
        file_url=IFS_FILE_URL,
        data_suffix=ECMWF_DATA_SUFFIX,
        index_suffix=ECMWF_INDEX_SUFFIX,
        hours=tuple(range(0, 145, 3)),
        fields=ECMWF_HUMIDITY,
        surface=ECMWF_GROUND,
    ),
    GribSource(
        candidate_set=CandidateSet.AIFS,
        index_format=IndexFormat.ECMWF,
        file_url=AIFS_FILE_URL,
        data_suffix=ECMWF_DATA_SUFFIX,
        index_suffix=ECMWF_INDEX_SUFFIX,
        hours=tuple(range(0, 145, 6)),
        fields=ECMWF_HUMIDITY,
        surface=ECMWF_GROUND,
    ),
    GribSource(
        candidate_set=CandidateSet.IFS_01,
        index_format=IndexFormat.ECMWF,
        file_url=IFS_01_FILE_URL,
        data_suffix=ECMWF_DATA_SUFFIX,
        index_suffix=ECMWF_INDEX_SUFFIX,
        hours=tuple(range(0, 145, 3)),
        fields={
            **ECMWF_HUMIDITY,
            CandidateField.PRECIP_TOTAL_MM: FieldKey(EcmwfParam.TOTAL_PRECIPITATION, ECMWF_SURFACE),
        },
        surface=ECMWF_GROUND,
    ),
    GribSource(
        candidate_set=CandidateSet.RRFS,
        index_format=IndexFormat.WGRIB2,
        file_url=RRFS_FILE_URL,
        data_suffix="",
        index_suffix=NOAA_INDEX_SUFFIX,
        hours=tuple(range(0, 85, 3)),
        fields={
            **NOAA_HUMIDITY,
            CandidateField.PRECIP_TOTAL_MM: FieldKey(
                IdxVariable.PRECIPITATION, IdxLevel.SURFACE, run_total=True
            ),
            CandidateField.FRZ_M: FieldKey(IdxVariable.HEIGHT, IdxLevel.ZERO_C),
        },
        surface=NOAA_SURFACE,
    ),
)

# --- GRIB messages ----------------------------------------------------------


class GridType(StrEnum):
    """The `gridType` of a GRIB message, as ecCodes names it."""

    REGULAR = "regular_ll"  # GFS and ECMWF: rows of latitude, columns of longitude
    LAMBERT = "lambert"  # HRRR and RRFS: 3 km squares on a cone


# The four nearest points of a Lambert grid are weighted by one over their
# distance; this keeps a place that sits on a grid point from dividing by zero.
NEAREST_POINTS = 4
DISTANCE_FLOOR = 1e-12


class GribUnits(StrEnum):
    """The `units` of a GRIB message, as ecCodes names them."""

    KELVIN = "K"
    METERS = "m"
    GEOPOTENTIAL_METERS = "gpm"
    GEOPOTENTIAL = "m**2 s**-2"
    KG_PER_M2 = "kg m**-2"  # of water: one is 1 mm deep


@dataclass(frozen=True)
class Conversion:
    """written = message value x scale + offset."""

    scale: float
    offset: float


STANDARD_GRAVITY = 9.80665  # m/s2, the WMO's value: geopotential over this is height
KELVIN_TO_CELSIUS = Conversion(1.0, -273.15)
AS_IS = Conversion(1.0, 0.0)
# What each written field may arrive in. Units not listed here fail the set.
CONVERSIONS: Mapping[tuple[CandidateField, str], Conversion] = {
    (CandidateField.T2_C, GribUnits.KELVIN): KELVIN_TO_CELSIUS,
    (CandidateField.TD2_C, GribUnits.KELVIN): KELVIN_TO_CELSIUS,
    (CandidateField.SURFACE_ELEV_M, GribUnits.METERS): AS_IS,
    (CandidateField.SURFACE_ELEV_M, GribUnits.GEOPOTENTIAL): Conversion(1 / STANDARD_GRAVITY, 0.0),
    (CandidateField.PRECIP_TOTAL_MM, GribUnits.METERS): Conversion(1000.0, 0.0),
    (CandidateField.PRECIP_TOTAL_MM, GribUnits.KG_PER_M2): AS_IS,
    (CandidateField.FRZ_M, GribUnits.GEOPOTENTIAL_METERS): AS_IS,
}

# --- The NWS gridpoint forecast ---------------------------------------------

# `{grid}` is a place's grid cell from its mountain's config, "PQR/136,128".
NWS_GRIDPOINT_URL = "https://api.weather.gov/gridpoints/{grid}"


class NwsField(StrEnum):
    """api.weather.gov's field names in a gridpoint."""

    PROPERTIES = "properties"
    UPDATE_TIME = "updateTime"
    ELEVATION = "elevation"
    UNIT_CODE = "unitCode"
    TEMPERATURE = "temperature"
    DEW_POINT = "dewpoint"
    UNIT = "uom"
    VALUES = "values"
    VALID_TIME = "validTime"
    VALUE = "value"


NWS_METERS = "wmoUnit:m"
NWS_CELSIUS = "wmoUnit:degC"
NWS_LAYERS: Mapping[CandidateField, NwsField] = {
    CandidateField.T2_C: NwsField.TEMPERATURE,
    CandidateField.TD2_C: NwsField.DEW_POINT,
}
# A value's `validTime` is its first hour and how long it holds, as an ISO
# 8601 duration: "2026-12-20T10:00:00+00:00/PT5H", ".../P1DT6H".
NWS_VALID_TIME_SEPARATOR = "/"
NWS_DURATION_PATTERN = r"P(?:(?P<days>\d+)D)?(?:T(?P<hours>\d+)H)?"
