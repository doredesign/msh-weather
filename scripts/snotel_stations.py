"""SNOTEL candidates from NRCS AWDB, and each base sorted by the Q-0013 rule (ADR-0018, Q-0015)."""

import datetime as dt
import json
import re
from dataclasses import dataclass, field
from enum import StrEnum

from great_circle import KM_PER_MILE, bearing_deg, bearing_gap_deg, distance_km
from nws_points import CellCheck, NwsField, Point, PointSpec, choose_cell, fetch_nws_point
from polite_fetch import Fetch

AWDB_STATIONS_URL = (
    "https://wcc.sc.egov.usda.gov/awdbRestApi/services/v1/stations"
    "?stationTriplets=*:*:SNTL&returnForecastPointMetadata=false"
    "&returnReservoirMetadata=false&returnStationElements=false"
)
NOHRSC_DEPTH_URL = (
    "https://www.nohrsc.noaa.gov/nsa/discussions_text/Northwest/snowdepth/{day:%Y%m}/snowdepth_{day:%Y%m%d}06_e.txt"
)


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


AWDB_DATE_FORMAT = "%Y-%m-%d %H:%M"
TRIPLET_SEPARATOR = ":"  # a station triplet is id:state:network
TRIPLET_STATE_INDEX = 1
NOHRSC_SEPARATOR = "|"
NOHRSC_ID_COLUMN = 0
NOHRSC_COMMENT = "!"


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


def rule_measures(
    station_place: tuple[float, float],
    station_ft: int,
    base_place: tuple[float, float],
    base_ft: int,
    summit: tuple[float, float],
    gap_limit: int,
) -> tuple[float, int, float, tuple[Miss, ...]]:
    """Miles from the base, height gap (station minus base), degrees round the mountain, and the rule's misses."""
    miles = distance_km(base_place, station_place) / KM_PER_MILE
    gap = station_ft - base_ft
    side = bearing_gap_deg(bearing_deg(summit, base_place), bearing_deg(summit, station_place))
    misses = []
    if miles > NEAREST_MAX_MILES:
        misses.append(Miss.FAR)
    if abs(gap) > gap_limit:
        misses.append(Miss.HEIGHT)
    if side > SAME_SIDE_MAX_DEG:
        misses.append(Miss.SIDE)
    return miles, gap, side, tuple(misses)


def measure_from_base(station: Station, base: Point, summit: tuple[float, float], gap_limit: int) -> Nearby:
    miles, gap, side, misses = rule_measures(
        station.place, station.elev_ft, base.place, base.elev_ft, summit, gap_limit
    )
    return Nearby(station, miles, gap, side, misses)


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


def station_cell(fetch: Fetch, station: "Station") -> CellCheck:
    props = fetch_nws_point(fetch, PointSpec(station.name, station.lat, station.lon, station.elev_ft))
    own = f"{props[NwsField.GRID_ID]}/{props[NwsField.GRID_X]},{props[NwsField.GRID_Y]}"
    return choose_cell(fetch, station.name, station.elev_ft, own)
