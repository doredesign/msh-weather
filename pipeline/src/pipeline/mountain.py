"""One mountain's settings, read from its config in mountains/ (plan 08).

Everything that differs between mountains lives in mountains/<id>.json: the
summit, the points the models are read at, the levels of the mountain
forecast, the SNOTEL stations, the sno-parks and where each one's snow depth
comes from, the NWS office and the NOMADS boxes, the written sources Claude
summarizes, and the ground the satellite view and the 3D view cover. The code
keeps only what is the same for all (thresholds, models, the User-Agent).
The site checks the same file against the same shape in
src/lib/mountainConfig.ts.
"""

from dataclasses import dataclass
from enum import StrEnum

from pipeline.mountain_page import PageCopy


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
class MeasuredAtBase:
    """A SNOTEL station sits at the base (within 1 mile and 500 ft, Q-0015).

    Its measured depth is the base's, and there is no estimate.
    """

    station: str


@dataclass(frozen=True)
class NearestStation:
    """No station at the base and no past readings to fit a formula to.

    The page names this station, the nearest that passes ADR-0018's rule, with
    how far and how much higher or lower it is, and never calls its depth the
    base's.
    """

    station: str


@dataclass(frozen=True)
class NoSnowNumber:
    """No station passes ADR-0018's rule: the page shows no snow number."""


class SnowKind(StrEnum):
    """Where a base's snow depth comes from, as the config's snow.kind names it."""

    ESTIMATE = "estimate"
    MEASURED = "measured"
    NEAREST_STATION = "nearest_station"
    NONE = "none"


type BaseSnow = Estimate | MeasuredAtBase | NearestStation | NoSnowNumber


@dataclass(frozen=True)
class Park:
    key: str
    name: str
    point: str
    elev_ft: int
    snow: BaseSnow


@dataclass(frozen=True)
class MonthDay:
    month: int
    day: int


@dataclass(frozen=True)
class Access:
    """A Forest Service page whose status says whether a base is open.

    When the page cannot be read, the base counts as closed from
    usually_closed_from to usually_closed_to, both days included.
    """

    key: str
    url: str
    usually_closed_from: MonthDay
    usually_closed_to: MonthDay


@dataclass(frozen=True)
class Nomads:
    gfs_box: Box
    hrrr_box: Box


class NoteFor(StrEnum):
    """Who a written source's note is for, when it is not one sno-park's."""

    FORECASTERS = "forecasters"


class SourceKind(StrEnum):
    PAGE = "page"
    BLOG_FEED = "blog_feed"


@dataclass(frozen=True)
class TextWindow:
    """Keep only the text from `start` up to the first of `ends`."""

    start: str
    ends: tuple[str, ...]


@dataclass(frozen=True)
class NoteSource:
    """One written source Claude summarizes (docs/Data-sources.md has its row).

    note_for is a sno-park's key (its note goes in notes.json under that key)
    or NoteFor.FORECASTERS (forecasters.json).
    """

    key: str
    source: str
    who: str | None
    fetch_url: str
    link_prefix: str
    note_for: str
    kind: SourceKind
    brief: str
    max_chars: int
    window: TextWindow | None


@dataclass(frozen=True)
class LatLon:
    lat: float
    lon: float


@dataclass(frozen=True)
class HeaderView:
    """Where the header's skyline and the satellite still are seen from."""

    viewpoint: LatLon
    eye_m: float  # the eye's height above sea level
    half_width_deg: float  # half the view's width, either side of the summit


@dataclass(frozen=True)
class Ground:
    """The square of ground the satellite view and the 3D view cover.

    center is the mountain's own center, fitted to its contours by
    scripts/mountain-setup.py; the grid runs grid_half_m each way from it, in
    UTM zone 10 north, and the views keep the ground within radius_m of it.
    """

    center: LatLon
    grid_half_m: float
    radius_m: float
    view: HeaderView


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
    parks: tuple[Park, ...]
    access: Access | None
    notes: tuple[NoteSource, ...]
    ground: Ground
    page: PageCopy
