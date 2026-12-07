"""Each point's NWS grid cell, forecast office and state, and its ground height (plan 08, stage C).

A cell is chosen once for the config (ADR-0021): the one the place sits in,
unless its ground is more than CELL_GAP_FLAG_FT off the place's height.
"""

import json
import urllib.error
import urllib.parse
from dataclasses import dataclass
from enum import StrEnum

from great_circle import UTM_ZONE, meters_to_feet, utm_zone
from polite_fetch import Fetch, log

NWS_POINTS_URL = "https://api.weather.gov/points/{lat:.4f},{lon:.4f}"
# A grid cell's forecast carries the cell's ground height, and is far smaller
# than the cell's full gridpoint data.
NWS_CELL_FORECAST_URL = "https://api.weather.gov/gridpoints/{grid}/forecast"


ELEVATION_URL = (
    "https://elevation.nationalmap.gov/arcgis/rest/services/3DEPElevation/ImageServer/identify"
    "?geometry={geometry}&geometryType=esriGeometryPoint&returnGeometry=false"
    "&returnCatalogItems=false&f=json"
)
WGS84_WKID = 4326
HTTP_NOT_FOUND = 404


class NwsField(StrEnum):
    """api.weather.gov /points field names."""

    PROPERTIES = "properties"
    GRID_ID = "gridId"
    GRID_X = "gridX"
    GRID_Y = "gridY"
    CWA = "cwa"
    RELATIVE_LOCATION = "relativeLocation"
    STATE = "state"
    CITY = "city"


class CellField(StrEnum):
    """api.weather.gov gridpoint forecast field names."""

    PROPERTIES = "properties"
    ELEVATION = "elevation"
    VALUE = "value"


class ElevationField(StrEnum):
    VALUE = "value"


# A base whose own NWS grid cell's ground is further than this above or below it
# is flagged, with the neighboring cell closest to its height (Q-0016: Lone Butte
# keeps PQR/143,122, 83 ft below it, over its own cell, 475 ft above).
CELL_GAP_FLAG_FT = 300


# --- Fetching ----------------------------------------------------------------------------


class NotCovered(Exception):
    """api.weather.gov has no forecast for a point."""


# --- Points ------------------------------------------------------------------------------


@dataclass(frozen=True)
class PointSpec:
    """A point as given on the command line."""

    key: str
    lat: float
    lon: float
    elev_ft: int | None  # None: look it up in USGS 3DEP


@dataclass(frozen=True)
class Point:
    key: str
    lat: float
    lon: float
    elev_ft: int
    elev_from: str  # where elev_ft came from
    elev_3dep_ft: int | None  # USGS 3DEP's ground height there, when fetched
    nws_grid: str
    nws_office: str
    state: str
    near_city: str

    @property
    def place(self) -> tuple[float, float]:
        return self.lat, self.lon


def check_utm_zone(specs: list[PointSpec]) -> None:
    wrong = [(s.key, utm_zone(s.lon)) for s in specs if utm_zone(s.lon) != UTM_ZONE]
    if wrong:
        raise SystemExit(
            f"refused: every point must lie in UTM zone {UTM_ZONE} (the satellite grid's zone); "
            + ", ".join(f"{key} is in zone {zone}" for key, zone in wrong)
        )


def fetch_nws_point(fetch: Fetch, spec: PointSpec) -> dict:
    url = NWS_POINTS_URL.format(lat=spec.lat, lon=spec.lon)
    try:
        body = json.loads(fetch(url))
    except urllib.error.HTTPError as error:
        if error.code == HTTP_NOT_FOUND:
            raise NotCovered(f"{spec.key} ({spec.lat}, {spec.lon}): api.weather.gov has no forecast there") from error
        raise
    return body[NwsField.PROPERTIES]


def fetch_3dep_feet(fetch: Fetch, lat: float, lon: float) -> int:
    geometry = json.dumps({"x": lon, "y": lat, "spatialReference": {"wkid": WGS84_WKID}}, separators=(",", ":"))
    url = ELEVATION_URL.format(geometry=urllib.parse.quote(geometry))
    value = json.loads(fetch(url))[ElevationField.VALUE]
    try:
        meters = float(value)
    except ValueError as error:
        raise ValueError(f"USGS 3DEP at {lat}, {lon}: no ground height, got {value!r}") from error
    return meters_to_feet(meters)


def resolve_points(fetch: Fetch, specs: list[PointSpec]) -> list[Point]:
    check_utm_zone(specs)
    points = []
    for spec in specs:
        log(f"NWS point and elevation for {spec.key}")
        try:
            props = fetch_nws_point(fetch, spec)
        except NotCovered as error:
            raise SystemExit(f"refused: outside NWS coverage: {error}") from error
        where = props[NwsField.RELATIVE_LOCATION][NwsField.PROPERTIES]
        given = spec.elev_ft is not None
        dep = None if given else fetch_3dep_feet(fetch, spec.lat, spec.lon)
        elev = spec.elev_ft if spec.elev_ft is not None else dep
        assert elev is not None  # one of the two is always set
        points.append(
            Point(
                key=spec.key,
                lat=spec.lat,
                lon=spec.lon,
                elev_ft=elev,
                elev_from="given (see where the points come from)" if given else "USGS 3DEP ground height at the point",
                elev_3dep_ft=dep,
                nws_grid=f"{props[NwsField.GRID_ID]}/{props[NwsField.GRID_X]},{props[NwsField.GRID_Y]}",
                nws_office=props[NwsField.CWA],
                state=where[NwsField.STATE],
                near_city=where[NwsField.CITY],
            )
        )
    return points


# --- NWS grid cells -------------------------------------------------------------------------


@dataclass(frozen=True)
class CellCheck:
    """Which NWS grid cell a place's forecast comes from, chosen once for the config (ADR-0021).

    The cell the place sits in, unless that cell's ground is more than
    CELL_GAP_FLAG_FT above or below the place: then the neighbor closest to its
    height. The summit is not checked: a cell's ground always sits far below a
    summit, and the pipeline moves the forecast's temperature up to each level.
    """

    key: str
    elev_ft: int
    own_grid: str
    own_ft: int
    closest_grid: str | None  # set only when the own cell is flagged
    closest_ft: int | None

    @property
    def gap_ft(self) -> int:
        return self.own_ft - self.elev_ft

    @property
    def flagged(self) -> bool:
        return abs(self.gap_ft) > CELL_GAP_FLAG_FT

    @property
    def chosen_grid(self) -> str:
        return self.closest_grid if self.closest_grid is not None else self.own_grid


def fetch_cell_feet(fetch: Fetch, grid: str) -> int:
    body = json.loads(fetch(NWS_CELL_FORECAST_URL.format(grid=grid)))
    meters = body[CellField.PROPERTIES][CellField.ELEVATION][CellField.VALUE]
    return meters_to_feet(float(meters))


def neighbor_grids(grid: str) -> list[str]:
    office, place = grid.split("/")
    x, y = (int(n) for n in place.split(","))
    return [f"{office}/{x + dx},{y + dy}" for dx in (-1, 0, 1) for dy in (-1, 0, 1) if (dx, dy) != (0, 0)]


def choose_cell(fetch: Fetch, key: str, elev_ft: int, own_grid: str) -> CellCheck:
    log(f"NWS grid cell for {key}")
    own_ft = fetch_cell_feet(fetch, own_grid)
    check = CellCheck(key, elev_ft, own_grid, own_ft, None, None)
    if not check.flagged:
        return check
    heights = {grid: fetch_cell_feet(fetch, grid) for grid in neighbor_grids(own_grid)}
    closest = min(heights, key=lambda grid: abs(heights[grid] - elev_ft))
    return CellCheck(key, elev_ft, own_grid, own_ft, closest, heights[closest])
