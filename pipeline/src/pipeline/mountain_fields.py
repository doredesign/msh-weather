"""The config's field names and typed readers for its values (plan 08).

Shared by mountain_read.py and mountain_read_notes.py. Each reader names the
file and the path inside it when the value is missing or the wrong type.
"""

from enum import StrEnum

from pipeline.json_shape import (
    JsonObject,
    ShapeError,
    as_int,
    as_list,
    as_number,
    as_object,
    as_str,
    field,
)


class Key(StrEnum):
    """The config's field names, as mountains/*.json writes them."""

    ID = "id"
    NAME = "name"
    SUMMIT = "summit"
    LAT = "lat"
    LON = "lon"
    ELEV_FT = "elev_ft"
    NWS_OFFICE = "nws_office"
    NOMADS = "nomads"
    GFS_BOX = "gfs_box"
    HRRR_BOX = "hrrr_box"
    NORTH = "north"
    SOUTH = "south"
    WEST = "west"
    EAST = "east"
    POINTS = "points"
    KEY = "key"
    NWS_GRID = "nws_grid"
    LEVELS = "levels"
    PLACE = "place"
    POINT = "point"
    SEASON = "season"
    STATIONS = "stations"
    TRIPLET = "triplet"
    NOHRSC_ID = "nohrsc_id"
    PARKS = "parks"
    FIT = "fit"
    PARTS = "parts"
    TERMS = "terms"
    STATION = "station"
    COEFFICIENT = "coefficient"
    INTERCEPT = "intercept"
    READINGS = "readings"
    LOO_ERROR_IN = "loo_error_in"
    OUTCOMES = "outcomes"
    FORMULAS = "formulas"
    METHOD = "method"
    TYPICAL_ERROR_IN = "typical_error_in"
    ACCESS = "access"
    URL = "url"
    SNOW = "snow"
    KIND = "kind"
    NOTES = "notes"
    SOURCE = "source"
    WHO = "who"
    FETCH_URL = "fetch_url"
    LINK_PREFIX = "link_prefix"
    NOTE_FOR = "note_for"
    BRIEF = "brief"
    MAX_CHARS = "max_chars"
    WINDOW = "window"
    START = "start"
    ENDS = "ends"
    GROUND = "ground"
    CENTER = "center"
    GRID_HALF_M = "grid_half_m"
    RADIUS_M = "radius_m"
    VIEW = "view"
    VIEWPOINT = "viewpoint"
    EYE_M = "eye_m"
    HALF_WIDTH_DEG = "half_width_deg"
    USUALLY_CLOSED = "usually_closed"
    FROM = "from"
    TO = "to"
    MONTH = "month"
    DAY = "day"
    PAGE = "page"
    AIM_HEIGHT_M = "aim_height_m"
    OPENING_CLOSER = "opening_closer"
    NWAC_WEATHER_LINE = "nwac_weather_line"
    STATION_ORDER = "station_order"
    REPORTS_INTRO = "reports_intro"
    WRITTEN_SOURCES = "written_sources"
    COARSE_MODEL_FT = "coarse_model_ft"
    CALIBRATION_CREDIT = "calibration_credit"
    ABOUT_ESTIMATE = "about_estimate"
    PARK = "park"
    TEXT = "text"
    ROUTE_LAYERS = "route_layers"
    LAYER = "layer"
    NOTE = "note"
    LINKS_PEEK = "links_peek"
    LINKS = "links"
    TITLE = "title"


def object_at(container: JsonObject, key: Key, where: str) -> JsonObject:
    return as_object(field(container, key, where), f"{where}.{key}")


def str_at(container: JsonObject, key: Key, where: str) -> str:
    return as_str(field(container, key, where), f"{where}.{key}")


def optional_str_at(container: JsonObject, key: Key, where: str) -> str | None:
    value = field(container, key, where)
    return None if value is None else as_str(value, f"{where}.{key}")


def number_at(container: JsonObject, key: Key, where: str) -> float:
    return as_number(field(container, key, where), f"{where}.{key}")


def int_at(container: JsonObject, key: Key, where: str) -> int:
    return as_int(field(container, key, where), f"{where}.{key}")


def objects_at(container: JsonObject, key: Key, where: str) -> list[tuple[JsonObject, str]]:
    items = as_list(field(container, key, where), f"{where}.{key}")
    return [
        (as_object(item, f"{where}.{key}[{index}]"), f"{where}.{key}[{index}]")
        for index, item in enumerate(items)
    ]


def one_of[E: StrEnum](kind: type[E], value: str, where: str) -> E:
    if value not in set(kind):
        raise ShapeError(f"{where}: expected one of {[str(item) for item in kind]}, got {value!r}")
    return kind(value)
