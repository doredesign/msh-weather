"""Settings and field names of the source log and what feeds it (plan 13, stage A).

Three files, each written once per refresh:

rows.json, by `msh-forecast --rows`: every source's own steps at each SNOTEL
station and sno-park, as the forecast worked them out.

    {"generated_utc": ..., "places": {"jl": {"elev_ft": 3440, "sources": {"gfs": ROWS}}}}
    ROWS = {"start_utc": ..., "hours": [0, 3, ...], "t_c": [...], "precip_mm": [...],
            "snow_mm": [...], "frz_m": [... or null], "ratio": [...]}

Every list in ROWS is as long as `hours`. `precip_mm` and `snow_mm` are the
amounts since the row before, as the forecast counted them.

candidates.json, by `msh-candidates`: inputs no number on the page uses yet,
kept so a candidate rule can be replayed over the same weeks (plan 13,
stage D). One set per source; a set that could not be fetched is left out and
named under `errors`.

    {"generated_utc": ..., "errors": {"rrfs": "..."},
     "sets": {"ifs01": {"run_utc": ..., "start_utc": ..., "places": {"jl": PLACE}}}}
    PLACE = {"surface_elev_m": 812.0 or null, "hours": [0, 3, ...], "t2_c": [...],
             "td2_c": [...], "precip_total_mm": [...], "frz_m": [...]}

`hours` count from `start_utc`. `t2_c` and `td2_c` are the source's own 2 m
temperature and dew point on its own ground, whose height is
`surface_elev_m`. `precip_total_mm` (the total since `start_utc`) and `frz_m`
are there only for the sets that have them. A value a step lacks is null.

The source log, by `msh-source-log`: one file per refresh, written once and
never rewritten, at <folder>/<YYYY-MM>/<refresh stamp>.json.

    {"refresh_utc": ..., "mountain": ..., "runs": {"gfs": ...},
     "places": {"jl": {"kind": "station", "elev_ft": 3440,
                       "days": [{"date": ..., "period": "day", "start": ..., "end": ...,
                                 "middle": NUMBERS, "sources": {"gfs": NUMBERS}}],
                       "rows": {"gfs": ROWS}}},
     "levels": {"summit": {"elev_ft": 8363,
                           "periods": [{"date": ..., "period": "Day", "start": ..., "end": ...,
                                        "middle": NUMBERS, "sources": {"gfs": NUMBERS}}],
                           "series": {"times": [...], "middle": SERIES,
                                      "sources": {"gfs": SERIES}}}},
     "candidates": {"ifs01": {...}},
     "flights": [FLIGHT]}

A day runs from midnight to midnight Pacific (`start` to `end`); the day a
refresh ran on counts only from the refresh's hour. A source that did not
cover a day or period is absent from its `sources`, and any number may be
null. NUMBERS are a day's or period's numbers as forecast.json gives them for
one source (`tmax_f`, `tmin_f`, `precip_in`, `snow_in`, `snow_share`, `frz_ft`,
`wind_mph`, `gust_mph`, `wind_dir`); for the middle forecast, the `mid` of
each, with no `snow_share` (forecast.json has no combined one). SERIES is
{"t": [...], "wind": [...], "frz": [...]}.
"""

from enum import StrEnum

# --- Files ------------------------------------------------------------------

ROWS_FILE = "rows.json"
CANDIDATES_FILE = "candidates.json"
# The source log's folder in the state, and in a run's output for the one file
# the run adds. Under it: <YYYY-MM>/<refresh stamp>.json.
SOURCE_LOG_DIR = "source_log"
SOURCE_SCORECARD_FILE = "source_scorecard.json"
ENTRY_SUFFIX = ".json"
# A refresh's file name: its time in UTC, to the second.
ENTRY_STAMP_FORMAT = "%Y-%m-%dT%H%M%SZ"
ENTRY_MONTH_FORMAT = "%Y-%m"


class Source(StrEnum):
    """The sources the forecast combines, by the names forecast.json uses."""

    GFS = "gfs"
    IFS = "ifs"
    AIFS = "aifs"
    HRRR = "hrrr"
    NWS = "nws"


# The middle forecast, scored beside the sources as if it were one.
MIDDLE = "middle"


class CandidateSet(StrEnum):
    """The sets in candidates.json.

    The first five are the humidity of a source the forecast already uses; the
    last two are sources it does not use yet.
    """

    GFS = "gfs"
    IFS = "ifs"
    AIFS = "aifs"
    HRRR = "hrrr"
    NWS = "nws"
    IFS_01 = "ifs01"
    RRFS = "rrfs"


class PlaceKind(StrEnum):
    STATION = "station"
    SNO_PARK = "sno_park"


class RowsField(StrEnum):
    """rows.json, and a place's `rows` in the source log."""

    GENERATED_UTC = "generated_utc"
    PLACES = "places"
    ELEV_FT = "elev_ft"
    SOURCES = "sources"
    START_UTC = "start_utc"
    HOURS = "hours"
    T_C = "t_c"
    PRECIP_MM = "precip_mm"
    SNOW_MM = "snow_mm"
    FRZ_M = "frz_m"
    RATIO = "ratio"


# The lists in a ROWS block that run beside `hours`.
ROW_COLUMNS = (
    RowsField.T_C,
    RowsField.PRECIP_MM,
    RowsField.SNOW_MM,
    RowsField.FRZ_M,
    RowsField.RATIO,
)


class CandidateField(StrEnum):
    """candidates.json, and `candidates` in the source log."""

    GENERATED_UTC = "generated_utc"
    ERRORS = "errors"
    SETS = "sets"
    RUN_UTC = "run_utc"
    START_UTC = "start_utc"
    PLACES = "places"
    SURFACE_ELEV_M = "surface_elev_m"
    HOURS = "hours"
    T2_C = "t2_c"
    TD2_C = "td2_c"
    PRECIP_TOTAL_MM = "precip_total_mm"
    FRZ_M = "frz_m"


class EntryField(StrEnum):
    """One refresh's file in the source log."""

    REFRESH_UTC = "refresh_utc"
    MOUNTAIN = "mountain"
    RUNS = "runs"
    PLACES = "places"
    LEVELS = "levels"
    CANDIDATES = "candidates"
    FLIGHTS = "flights"
    KIND = "kind"
    ELEV_FT = "elev_ft"
    DAYS = "days"
    ROWS = "rows"
    DATE = "date"
    MIDDLE = "middle"
    SOURCES = "sources"
    PERIODS = "periods"
    PERIOD = "period"
    START = "start"
    END = "end"
    SERIES = "series"
    TIMES = "times"


class NumberField(StrEnum):
    """A day's or a period's numbers for one source, as forecast.json names them."""

    TMAX_F = "tmax_f"
    TMIN_F = "tmin_f"
    PRECIP_IN = "precip_in"
    SNOW_IN = "snow_in"
    SNOW_SHARE = "snow_share"
    FRZ_FT = "frz_ft"
    WIND_MPH = "wind_mph"
    GUST_MPH = "gust_mph"
    WIND_DIR = "wind_dir"


class SeriesField(StrEnum):
    """A level's 3-hourly series for one source, as forecast.json names them."""

    T = "t"
    WIND = "wind"
    FRZ = "frz"


class ForecastField(StrEnum):
    """forecast.json's own names for what the source log copies from it."""

    GENERATED_UTC = "generated_utc"
    RUNS = "runs"
    MOUNTAIN = "mountain"
    LEVELS = "levels"
    STATIONS = "stations"
    PARKS = "parks"
    ID = "id"
    ELEV_FT = "elev_ft"
    DAYS = "days"
    PERIODS = "periods"
    SERIES = "series"
    MODELS = "models"
    TIMES = "times"
    DATE = "date"
    PERIOD = "period"
    START = "start"
    END = "end"
    MID = "mid"
    WIND_DIR = "wind_dir"


# The middle forecast of a day or period: forecast.json keeps each as
# {"mid", "lo", "hi", "n"} under the name on the right. It has no combined
# snow share, so the middle forecast carries none.
MIDDLE_NUMBERS: dict[NumberField, str] = {
    NumberField.TMAX_F: "tmax",
    NumberField.TMIN_F: "tmin",
    NumberField.PRECIP_IN: "precip",
    NumberField.SNOW_IN: "snow",
    NumberField.FRZ_FT: "frz",
    NumberField.WIND_MPH: "wind",
    NumberField.GUST_MPH: "gust",
}


class FlightField(StrEnum):
    """One weather balloon flight, as the source log keeps it."""

    STATION = "station"
    TIME_UTC = "time_utc"
    PRODUCT_ID = "product_id"
    # Every height at which the balloon crossed freezing, lowest first; empty
    # when the air was below freezing from the ground up.
    FREEZING_LEVELS_FT = "freezing_levels_ft"
    # The coded group as the balloon's office sent it ("87160",
    # "75L058069086", "ZERO"): it also holds the humidity at the freezing
    # level and how many crossings went uncoded (balloon_settings.py).
    RADAT = "radat"
