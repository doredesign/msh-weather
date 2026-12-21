"""One mountain's settings, read from its config in mountains/ (plan 08).

Everything that differs between mountains lives in mountains/<id>.json: the
summit, the points the models are read at, the levels of the mountain
forecast, the SNOTEL stations, the sno-parks and their fitted estimates, the
NWS office and the NOMADS boxes. The code keeps only what is the same for all
(thresholds, models, the User-Agent). The site checks the same file against
the same shape in src/lib/mountainConfig.ts.
"""

from dataclasses import dataclass
from enum import StrEnum


class Season(StrEnum):
    """When a base level is the one in use: the road's winter gate decides."""

    WINTER = "winter"
    SUMMER = "summer"


@dataclass(frozen=True)
class Box:
    """A latitude and longitude box, longitudes east of Greenwich negative."""

    north: float
    south: float
    west: float
    east: float


@dataclass(frozen=True)
class Summit:
    lat: float
    lon: float
    elev_ft: int


@dataclass(frozen=True)
class Point:
    """A place every model is read at, with the NWS grid cell its forecast comes from.

    The cell is chosen once and kept (ADR-0021): the one the point sits in, or
    the neighbor closest to its height when that one's ground is far off.
    """

    key: str
    lat: float
    lon: float
    nws_grid: str


@dataclass(frozen=True)
class Level:
    """One elevation of the mountain forecast, read at one of the points."""

    id: str
    name: str
    place: str
    point: str
    elev_ft: int
    season: Season | None


@dataclass(frozen=True)
class Station:
    key: str
    name: str
    triplet: str
    lat: float
    lon: float
    elev_ft: int
    nws_grid: str  # the NWS grid cell of its own forecast, chosen as for a Point
    nohrsc_id: str | None  # NOAA NOHRSC's id, for the fallback when AWDB fails


@dataclass(frozen=True)
class ContextStation:
    """A SNOTEL station the page shows for context (plan 14).

    No estimate and no forecast uses it, so it has no NWS grid cell and no
    NOHRSC id: forecast.py and update.py never read it.
    """

    key: str
    name: str
    triplet: str
    lat: float
    lon: float
    elev_ft: int


@dataclass(frozen=True)
class Term:
    station: str
    coefficient: float


@dataclass(frozen=True)
class Formula:
    """depth = sum of coefficient x station depth, plus intercept."""

    terms: tuple[Term, ...]
    intercept: float
    readings: int  # how many past readings it was fitted to
    loo_error_in: float  # its leave-one-out mean absolute error


@dataclass(frozen=True)
class Outcome:
    """The method and typical error for one combination of formulas used.

    formulas holds, for each part, the index of the formula used, or None
    when that part could not be worked out.
    """

    formulas: tuple[int | None, ...]
    method: str
    typical_error_in: int


@dataclass(frozen=True)
class Estimate:
    """A sno-park's fitted estimate: the mean of its parts, each the first of
    its formulas whose stations all have a depth."""

    fit: str
    parts: tuple[tuple[Formula, ...], ...]
    outcomes: tuple[Outcome, ...]


@dataclass(frozen=True)
class Park:
    key: str
    name: str
    point: str
    elev_ft: int
    estimate: Estimate


@dataclass(frozen=True)
class Access:
    """A Forest Service page whose status says whether a base is open."""

    key: str
    url: str


@dataclass(frozen=True)
class Nomads:
    gfs_box: Box
    hrrr_box: Box


@dataclass(frozen=True)
class Mountain:
    id: str
    name: str
    summit: Summit
    nws_office: str
    nomads: Nomads
    points: tuple[Point, ...]
    levels: tuple[Level, ...]
    stations: tuple[Station, ...]
    # Shown beside `stations`, used by nothing else; empty when the config has none.
    context_stations: tuple[ContextStation, ...]
    parks: tuple[Park, ...]
    access: Access | None
