#!/usr/bin/env python3
"""Draft a new mountain's config from its summit (plan 08, stage C).

From public APIs it works out everything a formula can answer, and writes a
draft mountains/<id>.json in the shape mountains/mt-st-helens.json has, and
mountains/<id>/setup-report.md saying what it found and what a person must
still pick:

1. Refuses a mountain any of whose points lies outside UTM zone 10 (the
   satellite grid's zone) or outside NWS coverage (api.weather.gov /points
   answers 404 there).
2. For each point (the summit and each base), the NWS grid cell, the forecast
   office and the state, from api.weather.gov /points. The summit's office is
   the mountain's (its forecast discussion).
3. Each point's elevation: the one given on the command line (from a published
   source, which the report names), or else USGS 3DEP's ground height at the
   point (The National Map elevation service, identify).
4. SNOTEL candidates from NRCS AWDB station metadata: every active station
   within CANDIDATE_RADIUS_KM of the summit, ranked by distance, with its
   bearing, elevation and record start. A station's NOAA NOHRSC id is its
   AWDB shefId when NOHRSC's Northwest snow depth file of the day before
   carries it (the pipeline's fallback reads that file).
5. Each base sorted by the Q-0013 rule (Peter, 2026-12-04): measured (a
   station at the base), fitted (past depth readings exist, which a person
   says with --past-readings), nearest-station (a station within 10 miles,
   within 1,000 ft of the base, 500 ft for a Washington or Oregon Cascade base
   below 4,000 ft, and on the same side of the mountain: its bearing from the
   summit within 60 degrees of the base's), or none.
6. NOMADS GFS and HRRR boxes that contain every point with at least one model
   grid cell of margin, snapped outward.

Fields a formula cannot decide (level place names, the mid level's height, a
base's season, the estimate formulas) are written as {"draft": "..."} objects,
which the config reader refuses, so a draft can never run as if finished.
Nothing in the draft is made up: every number comes from a fetched source or
a formula over one, or from the command line with its source named.

--check validates a finished config: its shape (pipeline/src/pipeline/
mountain_read.py through uv), that every file it names exists, and that every
source it fetches has a row in docs/Data-sources.md.

Usage:
  python3 -I scripts/mountain-setup.py <id> --summit lat,lon[,elev_ft]
      [--name "Mount Hood"] [--base key:lat,lon[,elev_ft] ...]
      [--past-readings key ...] [--source "where the coordinates and heights come from"]
      [--out mountains/] [--record <dir>]
  python3 -I scripts/mountain-setup.py --check <id> [--out mountains/]

--record saves every fetched response under <dir>, named as the tests look
them up (scripts/fixtures/mountain-setup/ holds the recorded ones).
"""

import datetime as dt
import hashlib
import json
import math
import re
import subprocess
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from collections.abc import Callable
from dataclasses import dataclass, field
from enum import StrEnum
from pathlib import Path

USER_AGENT = "msh-weather (+https://msh-weather.nodecreek.com)"
REPO = Path(__file__).resolve().parent.parent
MOUNTAINS_DIR = REPO / "mountains"
DATA_SOURCES = REPO / "docs" / "Data-sources.md"
PIPELINE_DIR = REPO / "pipeline"
REPORT_FILE = "setup-report.md"
CONFIG_SUFFIX = ".json"
SUMMIT_KEY = "summit"
MID_LEVEL_ID = "mid"

# --- Sources -------------------------------------------------------------------

NWS_POINTS_URL = "https://api.weather.gov/points/{lat:.4f},{lon:.4f}"
# A grid cell's forecast carries the cell's ground height, and is far smaller
# than the cell's full gridpoint data.
NWS_CELL_FORECAST_URL = "https://api.weather.gov/gridpoints/{grid}/forecast"
AWDB_STATIONS_URL = (
    "https://wcc.sc.egov.usda.gov/awdbRestApi/services/v1/stations"
    "?stationTriplets=*:*:SNTL&returnForecastPointMetadata=false"
    "&returnReservoirMetadata=false&returnStationElements=false"
)
NOHRSC_DEPTH_URL = (
    "https://www.nohrsc.noaa.gov/nsa/discussions_text/Northwest/snowdepth/{day:%Y%m}/snowdepth_{day:%Y%m%d}06_e.txt"
)
ELEVATION_URL = (
    "https://elevation.nationalmap.gov/arcgis/rest/services/3DEPElevation/ImageServer/identify"
    "?geometry={geometry}&geometryType=esriGeometryPoint&returnGeometry=false"
    "&returnCatalogItems=false&f=json"
)
WGS84_WKID = 4326
POLITE_GAP_S = 1.0  # at least this long between two requests to the same host
FETCH_TRIES = 3
FETCH_RETRY_S = 5
FETCH_TIMEOUT_S = 90
HTTP_NOT_FOUND = 404
HTTP_SERVER_ERROR = 500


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


class AwdbField(StrEnum):
    """NRCS AWDB station metadata field names."""

    TRIPLET = "stationTriplet"
    NAME = "name"
    STATE = "stateCode"
    ELEVATION = "elevation"
    LAT = "latitude"
    LON = "longitude"
    SHEF_ID = "shefId"
    BEGIN = "beginDate"
    END = "endDate"


class ElevationField(StrEnum):
    VALUE = "value"


AWDB_DATE_FORMAT = "%Y-%m-%d %H:%M"
NOHRSC_SEPARATOR = "|"
NOHRSC_ID_COLUMN = 0
NOHRSC_COMMENT = "!"

# --- Geometry --------------------------------------------------------------------

EARTH_RADIUS_KM = 6371.0088  # IUGG mean radius
KM_PER_MILE = 1.609344
FEET_PER_METER = 1 / 0.3048
KM_PER_DEGREE_LAT = 111.32
UTM_ZONE_WIDTH_DEG = 6
UTM_ZONE = 10  # the satellite grid's zone (EPSG:32610); plan 08 refuses others

# --- The SNOTEL candidates and the Q-0013 rule (Peter, 2026-12-04) -----------------

CANDIDATE_RADIUS_KM = 40.0  # stations listed in the draft and the report
NEAREST_MAX_MILES = 10.0
NEAREST_MAX_GAP_FT = 1000
RAIN_SNOW_MAX_GAP_FT = 500  # the gap allowed in the rain-snow zone
RAIN_SNOW_BELOW_FT = 4000  # a base below this is in the rain-snow zone...
RAIN_SNOW_STATES = ("WA", "OR")  # ...when it is in the Washington or Oregon Cascades
SAME_SIDE_MAX_DEG = 60.0
# A station "at the base": not set by Q-0013, chosen here (see the report's
# checklist). Paradise #679 sits 250 ft below the Paradise parking lot.
AT_BASE_MAX_MILES = 1.0
AT_BASE_MAX_GAP_FT = 500
# A base whose own NWS grid cell's ground is further than this above or below it
# is flagged, with the neighboring cell closest to its height (Q-0016: Lone Butte
# keeps PQR/143,122, 83 ft below it, over its own cell, 475 ft above).
CELL_GAP_FLAG_FT = 300
NEARBY_LISTED_MILES = 15.0  # stations shown in each base's table in the report


class Sort(StrEnum):
    """How a base gets its snow number (Q-0013)."""

    MEASURED = "measured"
    FITTED = "fitted"
    NEAREST = "nearest-station"
    NONE = "none"


class Miss(StrEnum):
    """Why a station fails the nearest-station rule for a base."""

    FAR = "more than 10 miles away"
    HEIGHT = "height gap too big"
    SIDE = "other side of the mountain"


# --- NOMADS boxes ----------------------------------------------------------------

GFS_CELL_DEG = 0.25  # GFS 0.25 degree grid; box edges on its grid lines
HRRR_CELL_KM = 3.0  # HRRR's 3 km Lambert grid
# The pipeline reads HRRR from the 4 nearest grid points (forecast.py, idw4), and
# its grid is turned against the lines of latitude, so the 4th nearest can lie
# up to 1.12 cells away (a point on a cell edge). Two cells keeps them all in.
HRRR_MARGIN_CELLS = 2
HRRR_SNAP_DEG = 0.05  # HRRR box edges rounded outward to this
BOX_DECIMALS = 4


class Draft(StrEnum):
    """The key of a {"draft": "..."} placeholder, which the reader refuses."""

    KEY = "draft"


FLAG_SUMMIT = "--summit"
FLAG_NAME = "--name"
FLAG_BASE = "--base"
FLAG_PAST = "--past-readings"
FLAG_SOURCE = "--source"
FLAG_OUT = "--out"
FLAG_RECORD = "--record"
FLAG_CHECK = "--check"

ID_PATTERN = re.compile(r"^[a-z][a-z0-9-]*$")
KEY_PATTERN = re.compile(r"^[a-z][a-z0-9]*$")


def log(message: str) -> None:
    print(f"{time.strftime('%H:%M:%S')} {message}", file=sys.stderr)


# --- Math ------------------------------------------------------------------------------


def distance_km(start: tuple[float, float], end: tuple[float, float]) -> float:
    """Great-circle distance between two (lat, lon) points, by the haversine formula."""
    lat1, lon1, lat2, lon2 = map(math.radians, (*start, *end))
    h = math.sin((lat2 - lat1) / 2) ** 2 + math.cos(lat1) * math.cos(lat2) * math.sin((lon2 - lon1) / 2) ** 2
    return 2 * EARTH_RADIUS_KM * math.asin(math.sqrt(h))


def bearing_deg(start: tuple[float, float], end: tuple[float, float]) -> float:
    """Initial great-circle bearing from start to end, compass degrees 0 to 360."""
    lat1, lon1, lat2, lon2 = map(math.radians, (*start, *end))
    dlon = lon2 - lon1
    x = math.sin(dlon) * math.cos(lat2)
    y = math.cos(lat1) * math.sin(lat2) - math.sin(lat1) * math.cos(lat2) * math.cos(dlon)
    return math.degrees(math.atan2(x, y)) % 360


def bearing_gap_deg(a: float, b: float) -> float:
    """The smaller angle between two bearings, 0 to 180."""
    gap = abs(a - b) % 360
    return min(gap, 360 - gap)


def utm_zone(lon: float) -> int:
    return math.floor((lon + 180) / UTM_ZONE_WIDTH_DEG) + 1


def meters_to_feet(meters: float) -> int:
    return round(meters * FEET_PER_METER)


COMPASS = ("N", "NNE", "NE", "ENE", "E", "ESE", "SE", "SSE", "S", "SSW", "SW", "WSW", "W", "WNW", "NW", "NNW")


def compass_word(bearing: float) -> str:
    return COMPASS[round(bearing / 22.5) % len(COMPASS)]


@dataclass(frozen=True)
class Box:
    north: float
    south: float
    west: float
    east: float


def _snap_down(value: float, step: float) -> float:
    return round(math.floor(round(value / step, 9)) * step, BOX_DECIMALS)


def _snap_up(value: float, step: float) -> float:
    return round(math.ceil(round(value / step, 9)) * step, BOX_DECIMALS)


def gfs_box(points: list[tuple[float, float]]) -> Box:
    """GFS grid lines around every point with at least one 0.25 degree cell to spare."""
    lats = [p[0] for p in points]
    lons = [p[1] for p in points]
    return Box(
        north=_snap_up(max(lats) + GFS_CELL_DEG, GFS_CELL_DEG),
        south=_snap_down(min(lats) - GFS_CELL_DEG, GFS_CELL_DEG),
        west=_snap_down(min(lons) - GFS_CELL_DEG, GFS_CELL_DEG),
        east=_snap_up(max(lons) + GFS_CELL_DEG, GFS_CELL_DEG),
    )


def hrrr_margin_deg(lat: float) -> tuple[float, float]:
    """HRRR_MARGIN_CELLS cells of 3 km in degrees of latitude and of longitude at lat."""
    km = HRRR_MARGIN_CELLS * HRRR_CELL_KM
    return km / KM_PER_DEGREE_LAT, km / (KM_PER_DEGREE_LAT * math.cos(math.radians(lat)))


def hrrr_box(points: list[tuple[float, float]]) -> Box:
    """A box with HRRR_MARGIN_CELLS 3 km cells around every point, snapped outward."""
    lats = [p[0] for p in points]
    lons = [p[1] for p in points]
    lat_margin, lon_margin = hrrr_margin_deg(max(abs(lat) for lat in lats))
    return Box(
        north=_snap_up(max(lats) + lat_margin, HRRR_SNAP_DEG),
        south=_snap_down(min(lats) - lat_margin, HRRR_SNAP_DEG),
        west=_snap_down(min(lons) - lon_margin, HRRR_SNAP_DEG),
        east=_snap_up(max(lons) + lon_margin, HRRR_SNAP_DEG),
    )


# --- Fetching ----------------------------------------------------------------------------

type Fetch = Callable[[str], bytes]


class NotCovered(Exception):
    """api.weather.gov has no forecast for a point."""


def fixture_name(url: str) -> str:
    """The file a recorded response is saved under: host, then a hash of the URL."""
    host = urllib.parse.urlsplit(url).hostname or "unknown"
    return f"{host}-{hashlib.sha1(url.encode()).hexdigest()[:12]}.txt"


def polite_fetcher(record: Path | None = None) -> Fetch:
    """A fetch with the site's User-Agent, a gap per host, retries on server errors."""
    last_at: dict[str, float] = {}

    def fetch(url: str) -> bytes:
        host = urllib.parse.urlsplit(url).hostname or ""
        wait = POLITE_GAP_S - (time.monotonic() - last_at.get(host, -POLITE_GAP_S))
        if wait > 0:
            time.sleep(wait)
        request = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
        for attempt in range(1, FETCH_TRIES + 1):
            try:
                with urllib.request.urlopen(request, timeout=FETCH_TIMEOUT_S) as response:
                    body = response.read()
                break
            except urllib.error.HTTPError as error:
                last_at[host] = time.monotonic()
                if error.code < HTTP_SERVER_ERROR or attempt == FETCH_TRIES:
                    raise
                log(f"{host} answered {error.code}; retrying in {FETCH_RETRY_S} s")
                time.sleep(FETCH_RETRY_S)
        last_at[host] = time.monotonic()
        if record is not None:
            record.mkdir(parents=True, exist_ok=True)
            (record / fixture_name(url)).write_bytes(body)
        return body

    return fetch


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


def station_cell(fetch: Fetch, station: "Station") -> CellCheck:
    props = fetch_nws_point(fetch, PointSpec(station.name, station.lat, station.lon, station.elev_ft))
    own = f"{props[NwsField.GRID_ID]}/{props[NwsField.GRID_X]},{props[NwsField.GRID_Y]}"
    return choose_cell(fetch, station.name, station.elev_ft, own)


def describe_cell(check: CellCheck) -> str:
    line = f"{check.key}: its own cell {check.own_grid} stands at {feet(check.own_ft)}, {relative_to(check.gap_ft)}"
    if not check.flagged:
        return line + "; kept."
    assert check.closest_grid is not None and check.closest_ft is not None
    return (
        f"{line}, more than {CELL_GAP_FLAG_FT} ft off. Chosen instead: the neighbor closest to its height, "
        f"{check.closest_grid}, at {feet(check.closest_ft)}, {relative_to(check.closest_ft - check.elev_ft)}."
    )


# --- Stations -----------------------------------------------------------------------------


@dataclass(frozen=True)
class Station:
    triplet: str
    name: str
    state: str
    lat: float
    lon: float
    elev_ft: int
    shef_id: str | None
    begin: dt.date
    end: dt.date

    @property
    def place(self) -> tuple[float, float]:
        return self.lat, self.lon

    def active_on(self, day: dt.date) -> bool:
        return self.begin <= day < self.end


def parse_awdb_date(text: str) -> dt.date:
    return dt.datetime.strptime(text, AWDB_DATE_FORMAT).date()


def parse_stations(body: bytes) -> list[Station]:
    return [
        Station(
            triplet=item[AwdbField.TRIPLET],
            name=item[AwdbField.NAME],
            state=item[AwdbField.STATE],
            lat=float(item[AwdbField.LAT]),
            lon=float(item[AwdbField.LON]),
            elev_ft=round(float(item[AwdbField.ELEVATION])),
            shef_id=item.get(AwdbField.SHEF_ID) or None,
            begin=parse_awdb_date(item[AwdbField.BEGIN]),
            end=parse_awdb_date(item[AwdbField.END]),
        )
        for item in json.loads(body)
    ]


def nohrsc_ids(body: bytes) -> set[str]:
    """The station ids in a NOHRSC snow depth file (its first column)."""
    ids = set()
    for line in body.decode("utf-8", "replace").splitlines()[1:]:
        if line.startswith(NOHRSC_COMMENT):
            continue
        cells = line.split(NOHRSC_SEPARATOR)
        if len(cells) > 1:
            ids.add(cells[NOHRSC_ID_COLUMN])
    return ids


@dataclass(frozen=True)
class Candidate:
    station: Station
    distance_km: float
    bearing_deg: float  # from the summit
    in_nohrsc: bool | None  # None: the NOHRSC file could not be read

    @property
    def nohrsc_id(self) -> str | None:
        return self.station.shef_id if self.in_nohrsc else None


def rank_candidates(
    stations: list[Station], summit: tuple[float, float], today: dt.date, nohrsc: set[str] | None
) -> list[Candidate]:
    """Active stations within CANDIDATE_RADIUS_KM of the summit, nearest first."""
    found = []
    for station in stations:
        if not station.active_on(today):
            continue
        km = distance_km(summit, station.place)
        if km <= CANDIDATE_RADIUS_KM:
            in_nohrsc = None if nohrsc is None else station.shef_id in nohrsc
            found.append(Candidate(station, km, bearing_deg(summit, station.place), in_nohrsc))
    return sorted(found, key=lambda c: c.distance_km)


def seasons_of_record(begin: dt.date, today: dt.date) -> int:
    """Whole snow seasons (October 1 to September 30) since the record began."""
    first = begin.year + (1 if begin > dt.date(begin.year, 10, 1) else 0)
    last = today.year if today >= dt.date(today.year, 10, 1) else today.year - 1
    return max(0, last - first)


def station_key(name: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-")


# --- The Q-0013 rule -----------------------------------------------------------------------


@dataclass(frozen=True)
class Nearby:
    """One station measured from one base."""

    station: Station
    miles: float
    gap_ft: int  # station minus base: positive above, negative below
    side_gap_deg: float  # between the two bearings from the summit
    misses: tuple[Miss, ...]

    @property
    def passes(self) -> bool:
        return not self.misses


@dataclass(frozen=True)
class BaseSort:
    base: Point
    sort: Sort
    station: Nearby | None  # the station at the base, or the nearest-station pick
    allowed_gap_ft: int
    nearby: list[Nearby] = field(default_factory=list)


def allowed_gap_ft(base_elev_ft: int, base_state: str) -> int:
    in_rain_snow = base_state in RAIN_SNOW_STATES and base_elev_ft < RAIN_SNOW_BELOW_FT
    return RAIN_SNOW_MAX_GAP_FT if in_rain_snow else NEAREST_MAX_GAP_FT


def measure_from_base(station: Station, base: Point, summit: tuple[float, float], gap_limit: int) -> Nearby:
    miles = distance_km(base.place, station.place) / KM_PER_MILE
    gap = station.elev_ft - base.elev_ft
    side = bearing_gap_deg(bearing_deg(summit, base.place), bearing_deg(summit, station.place))
    misses = []
    if miles > NEAREST_MAX_MILES:
        misses.append(Miss.FAR)
    if abs(gap) > gap_limit:
        misses.append(Miss.HEIGHT)
    if side > SAME_SIDE_MAX_DEG:
        misses.append(Miss.SIDE)
    return Nearby(station, miles, gap, side, tuple(misses))


def is_at_base(nearby: Nearby) -> bool:
    return nearby.miles <= AT_BASE_MAX_MILES and abs(nearby.gap_ft) <= AT_BASE_MAX_GAP_FT


def sort_base(
    base: Point, summit: tuple[float, float], stations: list[Station], today: dt.date, has_past_readings: bool
) -> BaseSort:
    """Measured, fitted, nearest-station or none, in that order of preference."""
    gap_limit = allowed_gap_ft(base.elev_ft, base.state)
    measured = sorted(
        (measure_from_base(s, base, summit, gap_limit) for s in stations if s.active_on(today)),
        key=lambda n: n.miles,
    )
    nearby = [n for n in measured if n.miles <= NEARBY_LISTED_MILES]
    at_base = [n for n in measured if is_at_base(n)]
    if at_base:
        return BaseSort(base, Sort.MEASURED, at_base[0], gap_limit, nearby)
    if has_past_readings:
        return BaseSort(base, Sort.FITTED, None, gap_limit, nearby)
    passing = sorted((n for n in measured if n.passes), key=lambda n: (abs(n.gap_ft), n.miles))
    if passing:
        return BaseSort(base, Sort.NEAREST, passing[0], gap_limit, nearby)
    return BaseSort(base, Sort.NONE, None, gap_limit, nearby)


# --- The draft config ------------------------------------------------------------------------


def draft(text: str) -> dict[str, str]:
    return {Draft.KEY: text}


def box_json(box: Box) -> dict[str, float]:
    return {"north": box.north, "south": box.south, "west": box.west, "east": box.east}


def level_json(level_id: str, name: str, place: object, point: str, elev: object, season: object) -> dict:
    return {"id": level_id, "name": name, "place": place, "point": point, "elev_ft": elev, "season": season}


def build_config(
    mountain_id: str,
    name: str | None,
    points: list[Point],
    candidates: list[Candidate],
    sorts: list[BaseSort],
    cells: dict[str, CellCheck],
) -> dict:
    """cells: the chosen grid cell of every base (by key) and every candidate (by triplet)."""
    summit, bases = points[0], points[1:]
    places = [p.place for p in points]
    one_base = len(bases) == 1
    levels = [
        level_json(
            SUMMIT_KEY,
            "Summit",
            draft("Name the place at the top, in a climber's words"),
            SUMMIT_KEY,
            summit.elev_ft,
            None,
        ),
        level_json(
            MID_LEVEL_ID,
            "Mid-mountain",
            draft("Name the place on the climbing route the mid level stands for"),
            SUMMIT_KEY,
            draft("Pick the mid level's height in feet, from the route"),
            None,
        ),
    ]
    for base in bases:
        season = None if one_base else draft("winter, summer, or null if the base is in use all year")
        levels.append(
            level_json(base.key, "Base", draft("Name the base as climbers know it"), base.key, base.elev_ft, season)
        )
    parks = [
        {
            "key": s.base.key,
            "name": draft("The sno-park's name"),
            "point": s.base.key,
            "elev_ft": s.base.elev_ft,
            "estimate": draft("Fit with scripts/fit-estimate.py from the past depth readings"),
        }
        for s in sorts
        if s.sort == Sort.FITTED
    ]
    return {
        "id": mountain_id,
        "name": name if name is not None else draft("The mountain's name"),
        "summit": {"lat": summit.lat, "lon": summit.lon, "elev_ft": summit.elev_ft},
        "nws_office": summit.nws_office,
        "nomads": {"gfs_box": box_json(gfs_box(places)), "hrrr_box": box_json(hrrr_box(places))},
        "points": [
            {"key": p.key, "lat": p.lat, "lon": p.lon, "nws_grid": cells[p.key].chosen_grid if p.key in cells else p.nws_grid}
            for p in points
        ],
        "levels": levels,
        "stations": [
            {
                "key": station_key(c.station.name),
                "name": c.station.name,
                "triplet": c.station.triplet,
                "lat": c.station.lat,
                "lon": c.station.lon,
                "elev_ft": c.station.elev_ft,
                "nws_grid": cells[c.station.triplet].chosen_grid,
                "nohrsc_id": c.nohrsc_id,
            }
            for c in candidates
        ],
        "parks": parks,
    }


# --- The report ------------------------------------------------------------------------------


def feet(value: int) -> str:
    return f"{value:,} ft"


def degrees(value: float) -> str:
    shown = round(value)
    return f"{shown} degree{'' if shown == 1 else 's'}"


def signed_gap(gap_ft: int) -> str:
    if gap_ft == 0:
        return "same height"
    return f"{abs(gap_ft):,} ft {'above' if gap_ft > 0 else 'below'}"


def relative_to(gap_ft: int) -> str:
    return "level with it" if gap_ft == 0 else f"{signed_gap(gap_ft)} it"


def describe_sort(s: BaseSort) -> str:
    if s.sort == Sort.MEASURED and s.station is not None:
        return (
            f"**measured**: {s.station.station.name} ({s.station.station.triplet}) is at the base, "
            f"{s.station.miles:.1f} mi away and {signed_gap(s.station.gap_ft)} it."
        )
    if s.sort == Sort.FITTED:
        return "**fitted**: past depth readings exist (given with --past-readings); fit the estimate from them."
    if s.sort == Sort.NEAREST and s.station is not None:
        return (
            f"**nearest-station**: {s.station.station.name} ({s.station.station.triplet}), "
            f"{s.station.miles:.1f} mi away, {signed_gap(s.station.gap_ft)} the base, "
            f"{degrees(s.station.side_gap_deg)} round the mountain from it."
        )
    return "**none**: no station passes the rule, so this base gets no snow number."


def render_report(
    mountain_id: str,
    name: str | None,
    points: list[Point],
    candidates: list[Candidate],
    sorts: list[BaseSort],
    cells: dict[str, CellCheck],
    config: dict,
    today: dt.date,
    command: str,
    source: str | None,
    nohrsc_read: bool,
) -> str:
    summit = points[0]
    title = name or mountain_id
    out = [
        f"# {title}: setup report",
        "",
        f"Written by `scripts/mountain-setup.py` on {today.isoformat()}, from:",
        "",
        "```",
        command,
        "```",
        "",
        f"Where the points come from: {source or 'not given (pass --source)'}",
        "",
        (
            f"The draft config is `mountains/{mountain_id}.json`. Every field the script could not decide is a "
            '`{"draft": "..."}` object, which the config reader refuses, so the draft cannot run until a person '
            "has filled them in (the checklist at the end)."
        ),
        "",
        "## Checks",
        "",
        f"- Every point lies in UTM zone {UTM_ZONE} (the satellite grid's zone).",
        "- Every point is inside NWS coverage (api.weather.gov `/points` answered for each).",
        f"- Forecast office: **{summit.nws_office}** (the summit's; its forecast discussion is the one to quote).",
    ]
    offices = sorted({p.nws_office for p in points})
    if len(offices) > 1:
        out.append(f"- The points fall under more than one office: {', '.join(offices)}. The summit's is used.")
    out += [
        "",
        "## Points",
        "",
        "| Point | Lat, lon | Elevation | From | USGS 3DEP there | NWS grid | Office | State (nearest town) |",
        "| --- | --- | --- | --- | --- | --- | --- | --- |",
    ]
    for p in points:
        dep = feet(p.elev_3dep_ft) if p.elev_3dep_ft is not None else "not fetched"
        out.append(
            f"| {p.key} | {p.lat}, {p.lon} | {feet(p.elev_ft)} | {p.elev_from} | {dep} | {p.nws_grid} "
            f"| {p.nws_office} | {p.state} ({p.near_city}) |"
        )
    gfs, hrrr = config["nomads"]["gfs_box"], config["nomads"]["hrrr_box"]
    out += [
        "",
        "## NWS grid cells",
        "",
        (
            "Each base's and station's NWS forecast comes from one grid cell, chosen here once and kept in the "
            "config, never looked up by a refresh (ADR-0021). A cell's forecast is for its own ground height, so "
            f"where the cell a place sits in stands more than {CELL_GAP_FLAG_FT} ft above or below it, the neighbor "
            "closest to its height is chosen instead. The summit keeps its own cell: the pipeline moves the "
            "forecast's temperature up to each level."
        ),
        "",
    ] + [f"- {describe_cell(c)}" for c in cells.values()]
    out += [
        "",
        "## NOMADS boxes",
        "",
        (
            f"- GFS: north {gfs['north']}, south {gfs['south']}, west {gfs['west']}, east {gfs['east']}: "
            f"the 0.25 degree grid lines with at least one cell beyond every point."
        ),
        (
            f"- HRRR: north {hrrr['north']}, south {hrrr['south']}, west {hrrr['west']}, east {hrrr['east']}: "
            f"at least {HRRR_MARGIN_CELLS} of HRRR's 3 km cells beyond every point (the pipeline reads the 4 nearest "
            f"grid points), rounded outward to {HRRR_SNAP_DEG} degrees."
        ),
        "",
        "## SNOTEL candidates",
        "",
        (
            f"Active stations within {CANDIDATE_RADIUS_KM:.0f} km ({CANDIDATE_RADIUS_KM / KM_PER_MILE:.0f} mi) of the "
            "summit, nearest first, from NRCS AWDB station metadata. The draft lists them all; keep the ones the page "
            "uses. NOHRSC id: the AWDB shefId, kept only when NOAA NOHRSC's Northwest snow depth file of "
            f"{(today - dt.timedelta(days=1)).isoformat()} carries it (the pipeline's fallback when AWDB fails)."
        ),
        "",
    ]
    if not nohrsc_read:
        out += ["NOHRSC's file could not be read, so every NOHRSC id is left null; check them by hand.", ""]
    out += [
        "| # | Station | Triplet | From summit | Bearing | Elevation | Record since | Seasons | NOHRSC id |",
        "| --- | --- | --- | --- | --- | --- | --- | --- | --- |",
    ]
    for rank, c in enumerate(candidates, 1):
        s = c.station
        out.append(
            f"| {rank} | {s.name} | {s.triplet} | {c.distance_km:.1f} km ({c.distance_km / KM_PER_MILE:.1f} mi) "
            f"| {c.bearing_deg:.0f} ({compass_word(c.bearing_deg)}) | {feet(s.elev_ft)} | {s.begin.isoformat()} "
            f"| {seasons_of_record(s.begin, today)} | {c.nohrsc_id or 'none'} |"
        )
    out += [
        "",
        "## Snow at each base",
        "",
        (
            "Q-0013 (Peter, 2026-12-04). A base is **measured** when a station is at it (here: within "
            f"{AT_BASE_MAX_MILES:.0f} mile and {AT_BASE_MAX_GAP_FT} ft), **fitted** when past depth readings exist, "
            f"**nearest-station** when a station is within {NEAREST_MAX_MILES:.0f} miles, within "
            f"{NEAREST_MAX_GAP_FT:,} ft of the base ({RAIN_SNOW_MAX_GAP_FT} ft for a Washington or Oregon base below "
            f"{RAIN_SNOW_BELOW_FT:,} ft) and on the same side of the mountain (bearings from the summit within "
            f"{SAME_SIDE_MAX_DEG:.0f} degrees), preferring the smallest height gap; otherwise **none**."
        ),
    ]
    for s in sorts:
        base = s.base
        out += [
            "",
            f"### {base.key}",
            "",
            (
                f"{feet(base.elev_ft)}, {bearing_deg(summit.place, base.place):.0f} degrees "
                f"({compass_word(bearing_deg(summit.place, base.place))}) from the summit; height gap allowed "
                f"{s.allowed_gap_ft:,} ft."
            ),
            "",
            describe_sort(s),
            "",
            f"Stations within {NEARBY_LISTED_MILES:.0f} miles of the base:",
            "",
            "| Station | Distance | Height | Round the mountain | Passes the nearest-station rule |",
            "| --- | --- | --- | --- | --- |",
        ]
        for n in s.nearby:
            verdict = "yes" if n.passes else "no: " + ", ".join(n.misses)
            out.append(
                f"| {n.station.name} ({n.station.triplet}) | {n.miles:.1f} mi | {signed_gap(n.gap_ft)} "
                f"| {degrees(n.side_gap_deg)} | {verdict} |"
            )
        if not s.nearby:
            out.append("| none | | | | |")
    out += ["", "## Still to pick", ""] + [f"- [ ] {item}" for item in checklist(config, points, sorts)] + [""]
    return "\n".join(out)


def checklist(config: dict, points: list[Point], sorts: list[BaseSort]) -> list[str]:
    items = []
    if isinstance(config["name"], dict):
        items.append("The mountain's name (`name`).")
    summit = points[0]
    if summit.elev_3dep_ft is not None:
        items.append(
            f"The summit's height: {feet(summit.elev_ft)} is USGS 3DEP's ground at the summit point; use the "
            "published summit height if there is one (pass it as the third number of --summit)."
        )
    items += [
        "Each level's place name (`levels[].place`), in a climber's words.",
        "The mid level's height (`levels[1].elev_ft`) and the place it stands for.",
    ]
    if len(sorts) > 1:
        items.append("Which bases are levels, and each one's season (`winter`, `summer` or null).")
    items.append("Which SNOTEL stations the page shows: trim `stations` to them, and give each a short key.")
    for s in sorts:
        if s.sort == Sort.FITTED:
            items.append(f"{s.base.key}: fit the estimate with `scripts/fit-estimate.py` and name the sno-park.")
        elif s.sort in (Sort.MEASURED, Sort.NEAREST) and s.station is not None:
            items.append(
                f"{s.base.key}: keep {s.station.station.name} in `stations`; the config has no field yet that says "
                f"a base's snow is {s.sort} (plan 08)."
            )
    items += [
        "The access block (a land manager's status page), if the mountain has one; otherwise leave it out.",
        "The written sources to summarize, each with its row in `docs/Data-sources.md`, approved by Peter.",
        "The terrain files (`r2/terrain/<id>/`, `r2/ground/<id>/`, uploaded to the R2 bucket, never "
        "committed), skyline, viewpoint and routes.",
        "Run `python3 -I scripts/mountain-setup.py --check <id>` until it passes.",
    ]
    return items


# --- The run --------------------------------------------------------------------------------


def run_setup(
    fetch: Fetch,
    mountain_id: str,
    name: str | None,
    specs: list[PointSpec],
    past_readings: set[str],
    source: str | None,
    today: dt.date,
    command: str,
) -> tuple[dict, str]:
    """The draft config and the report, from the fetches. The clock comes in as today."""
    unknown = past_readings - {s.key for s in specs[1:]}
    if unknown:
        raise SystemExit(f"{FLAG_PAST} names {sorted(unknown)}, which are not bases")
    points = resolve_points(fetch, specs)
    summit = points[0]
    log("SNOTEL station metadata from NRCS AWDB")
    stations = parse_stations(fetch(AWDB_STATIONS_URL))
    yesterday = today - dt.timedelta(days=1)
    log("NOHRSC's Northwest snow depth file, for the stations' NOHRSC ids")
    try:
        nohrsc: set[str] | None = nohrsc_ids(fetch(NOHRSC_DEPTH_URL.format(day=yesterday)))
    except urllib.error.URLError as error:
        log(f"could not read NOHRSC's file ({error}); NOHRSC ids left null")
        nohrsc = None
    candidates = rank_candidates(stations, summit.place, today, nohrsc)
    sorts = [sort_base(b, summit.place, stations, today, b.key in past_readings) for b in points[1:]]
    cells = {b.key: choose_cell(fetch, b.key, b.elev_ft, b.nws_grid) for b in points[1:]}
    cells |= {c.station.triplet: station_cell(fetch, c.station) for c in candidates}
    config = build_config(mountain_id, name, points, candidates, sorts, cells)
    report = render_report(
        mountain_id, name, points, candidates, sorts, cells, config, today, command, source,
        nohrsc_read=nohrsc is not None,
    )
    return config, report


def write_outputs(out_dir: Path, mountain_id: str, config: dict, report: str) -> tuple[Path, Path]:
    config_path = out_dir / f"{mountain_id}{CONFIG_SUFFIX}"
    report_path = out_dir / mountain_id / REPORT_FILE
    report_path.parent.mkdir(parents=True, exist_ok=True)
    config_path.write_text(json.dumps(config, indent=2) + "\n")
    report_path.write_text(report)
    return config_path, report_path


# --- --check -----------------------------------------------------------------------------------


@dataclass(frozen=True)
class SourceRow:
    source: str  # the table's first column, bold marks removed
    text: str  # the whole row, lowercased


def read_source_rows(path: Path) -> list[SourceRow]:
    """The rows of the first table in docs/Data-sources.md, header and rule left out."""
    rows = []
    in_table = False
    for line in path.read_text().splitlines():
        if line.startswith("|"):
            cells = [c.strip() for c in line.strip("|").split("|")]
            if not in_table:
                in_table = True  # the header row
                continue
            if set(cells[0]) <= {"-", ":"}:
                continue
            rows.append(SourceRow(cells[0].replace("**", ""), line.lower()))
        elif in_table:
            break
    return rows


def normalized(text: str) -> str:
    return re.sub(r"[^a-z0-9]", "", text.lower())


# Every mountain's refresh fetches these (forecast.py and update.py).
ALWAYS_FETCHED = (
    ("the GFS and HRRR models (nomads)", "NOAA NOMADS"),
    ("the ECMWF models", "ECMWF open data"),
    ("the NWS gridpoints and forecast discussion (nws_office, points)", "api.weather.gov"),
)
STATIONS_SOURCE = ("SNOTEL depths (stations)", "USDA NRCS SNOTEL")
NOHRSC_SOURCE = ("NOHRSC fallback (stations[].nohrsc_id)", "NOAA NOHRSC")
TERRAIN_SOURCE = ("terrain files (r2/terrain/<id>/)", "USGS 3DEP")
FOREST_SERVICE_HOST = "www.fs.usda.gov"
FOREST_PATH_INDEX = 1  # /r06/<forest>/...
PATH_LIKE = re.compile(r"^[\w.-]+(/[\w.-]+)+\.[a-z0-9]+$")


def has_row(rows: list[SourceRow], name: str) -> bool:
    return any(row.source.startswith(name) for row in rows)


def url_has_row(rows: list[SourceRow], url: str) -> bool:
    """A Forest Service page needs a row naming its forest; any other page a row naming its host."""
    parts = urllib.parse.urlsplit(url)
    host = parts.hostname or ""
    segments = [s for s in parts.path.split("/") if s]
    if host == FOREST_SERVICE_HOST and len(segments) > FOREST_PATH_INDEX:
        forest = normalized(segments[FOREST_PATH_INDEX])
        return any(forest in normalized(row.source) for row in rows)
    return any(host.removeprefix("www.") in row.text for row in rows)


def fit_has_row(rows: list[SourceRow], fit: str) -> bool:
    """An estimate's fit names its past readings' source: a row's name, up to its first comma."""
    return any(row.source.split(",")[0] in fit for row in rows)


def strings_in(value: object) -> list[str]:
    if isinstance(value, str):
        return [value]
    if isinstance(value, dict):
        return [s for item in value.values() for s in strings_in(item)]
    if isinstance(value, list):
        return [s for item in value for s in strings_in(item)]
    return []


def check_shape(config_path: Path) -> str | None:
    """The pipeline's reader on the config, through uv; the error, or None when it passes."""
    code = (
        "import sys; from pathlib import Path; from pipeline.mountain_read import read_mountain; "
        "read_mountain(Path(sys.argv[1]))"
    )
    result = subprocess.run(
        ["uv", "run", "--quiet", "--project", str(PIPELINE_DIR), "python", "-c", code, str(config_path.resolve())],
        capture_output=True,
        text=True,
        check=False,
    )
    if result.returncode == 0:
        return None
    lines = [line for line in result.stderr.strip().splitlines() if line]
    return lines[-1] if lines else f"exit {result.returncode}"


def check_sources(config: dict, rows: list[SourceRow], terrain_dir: Path) -> list[str]:
    """What the config makes the refresh fetch that has no row in docs/Data-sources.md."""
    missing = [f"{what}: no row starting {row!r}" for what, row in ALWAYS_FETCHED if not has_row(rows, row)]
    stations = config.get("stations") or []
    if stations and not has_row(rows, STATIONS_SOURCE[1]):
        missing.append(f"{STATIONS_SOURCE[0]}: no row starting {STATIONS_SOURCE[1]!r}")
    if any(isinstance(s, dict) and s.get("nohrsc_id") for s in stations) and not has_row(rows, NOHRSC_SOURCE[1]):
        missing.append(f"{NOHRSC_SOURCE[0]}: no row starting {NOHRSC_SOURCE[1]!r}")
    access = config.get("access")
    if isinstance(access, dict) and isinstance(access.get("url"), str) and not url_has_row(rows, access["url"]):
        missing.append(f"the access page {access['url']}: no row names its site or forest")
    for park in config.get("parks") or []:
        estimate = park.get("estimate") if isinstance(park, dict) else None
        fit = estimate.get("fit") if isinstance(estimate, dict) else None
        if isinstance(fit, str) and not fit_has_row(rows, fit):
            missing.append(f"{park.get('key')}'s past readings ({fit[:60]}...): no row names their source")
    if terrain_dir.exists() and not has_row(rows, TERRAIN_SOURCE[1]):
        missing.append(f"{TERRAIN_SOURCE[0]}: no row starting {TERRAIN_SOURCE[1]!r}")
    return missing


def drafts_in(value: object, where: str = "") -> list[str]:
    """Where each {"draft": "..."} placeholder is, and what it asks for."""
    if isinstance(value, dict):
        if set(value) == {Draft.KEY}:
            return [f"{where}: {value[Draft.KEY]}"]
        return [d for key, item in value.items() for d in drafts_in(item, f"{where}.{key}" if where else key)]
    if isinstance(value, list):
        return [d for index, item in enumerate(value) for d in drafts_in(item, f"{where}[{index}]")]
    return []


def check_files(config: dict, repo: Path) -> list[str]:
    """Every string in the config that looks like a repo path names a file that exists."""
    return [
        f"{text}: no such file" for text in strings_in(config) if PATH_LIKE.match(text) and not (repo / text).exists()
    ]


def run_check(mountain_id: str, out_dir: Path) -> int:
    config_path = out_dir / f"{mountain_id}{CONFIG_SUFFIX}"
    if not config_path.exists():
        raise SystemExit(f"--check {mountain_id}: {config_path} does not exist")
    config = json.loads(config_path.read_text())
    problems = []
    shape = check_shape(config_path)
    if shape is not None:
        problems.append(f"shape: {shape}")
    problems += [f"still a draft: {d}" for d in drafts_in(config)]
    problems += [f"file: {p}" for p in check_files(config, REPO)]
    problems += [
        f"source: {p}"
        for p in check_sources(config, read_source_rows(DATA_SOURCES), REPO / "r2" / "terrain" / mountain_id)
    ]
    if problems:
        print(f"{config_path}: {len(problems)} problem(s)")
        for problem in problems:
            print(f"- {problem}")
        return 1
    print(f"{config_path}: shape, files and source rows all pass")
    return 0


# --- Command line -----------------------------------------------------------------------------


def parse_coordinates(text: str, flag: str) -> tuple[float, float, int | None]:
    parts = text.split(",")
    if len(parts) not in (2, 3):
        raise SystemExit(f"{flag} {text!r}: expected lat,lon or lat,lon,elev_ft")
    try:
        lat, lon = float(parts[0]), float(parts[1])
        elev = int(parts[2]) if len(parts) == 3 else None
    except ValueError as error:
        raise SystemExit(f"{flag} {text!r}: {error}") from error
    return lat, lon, elev


def parse_base(text: str) -> PointSpec:
    key, sep, rest = text.partition(":")
    if not sep or not KEY_PATTERN.match(key) or key == SUMMIT_KEY:
        raise SystemExit(f"{FLAG_BASE} {text!r}: expected key:lat,lon[,elev_ft], key lowercase letters and digits")
    lat, lon, elev = parse_coordinates(rest, FLAG_BASE)
    return PointSpec(key, lat, lon, elev)


USAGE = __doc__.split("Usage:")[1].split("--record saves")[0]


def main(argv: list[str]) -> int:
    if not argv:
        raise SystemExit("usage:" + USAGE)
    out_dir = MOUNTAINS_DIR
    if argv[0] == FLAG_CHECK:
        if len(argv) not in (2, 4) or (len(argv) == 4 and argv[2] != FLAG_OUT):
            raise SystemExit("usage:" + USAGE)
        return run_check(argv[1], Path(argv[3]) if len(argv) == 4 else out_dir)
    mountain_id, rest = argv[0], argv[1:]
    if not ID_PATTERN.match(mountain_id):
        raise SystemExit(f"{mountain_id!r}: the id is lowercase words joined by hyphens, like mt-hood")
    if len(rest) % 2:
        raise SystemExit("usage:" + USAGE)
    summit = None
    name = source = record = None
    bases: list[PointSpec] = []
    past: set[str] = set()
    for flag, value in zip(rest[::2], rest[1::2]):
        if flag == FLAG_SUMMIT:
            lat, lon, elev = parse_coordinates(value, FLAG_SUMMIT)
            summit = PointSpec(SUMMIT_KEY, lat, lon, elev)
        elif flag == FLAG_NAME:
            name = value
        elif flag == FLAG_BASE:
            bases.append(parse_base(value))
        elif flag == FLAG_PAST:
            past.add(value)
        elif flag == FLAG_SOURCE:
            source = value
        elif flag == FLAG_OUT:
            out_dir = Path(value)
        elif flag == FLAG_RECORD:
            record = Path(value)
        else:
            raise SystemExit(f"unknown option {flag}\nusage:" + USAGE)
    if summit is None:
        raise SystemExit(f"{FLAG_SUMMIT} is required\nusage:" + USAGE)
    keys = [b.key for b in bases]
    if len(set(keys)) != len(keys):
        raise SystemExit(f"base keys repeat: {keys}")
    shown = [a for i, a in enumerate(argv) if FLAG_RECORD not in argv[max(i - 1, 0) : i + 1]]
    command = "python3 -I scripts/mountain-setup.py " + " ".join(f'"{a}"' if " " in a else a for a in shown)
    config, report = run_setup(
        polite_fetcher(record), mountain_id, name, [summit, *bases], past, source, dt.date.today(), command
    )
    config_path, report_path = write_outputs(out_dir, mountain_id, config, report)
    log(f"wrote {config_path} and {report_path}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
