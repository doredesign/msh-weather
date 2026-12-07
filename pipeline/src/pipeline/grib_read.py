"""GRIB files read and their fields worked out at points: the only module that imports pygrib.

Moved from the artifact's forecast.py without changing a formula.
"""

import math
import tempfile
from collections.abc import Iterable
from pathlib import Path
from typing import cast

import numpy as np
import pygrib  # noqa: TID251 (the one module that reads GRIB files)
from numpy.typing import NDArray

type Floats = NDArray[np.float64]
type LatLon = tuple[float, float]
type GridKey = tuple[int | float | str, ...]

# GRIB downloads go to the system temp folder; the tests point it elsewhere.
GRIB_DIR = tempfile.gettempdir()
LON_WRAP = 180  # longitudes above this are west of Greenwich, less 360
FULL_TURN = 360
IDW_NEAREST = 4
IDW_EPSILON = 1e-12
GRID_KEYS = (
    "Ni",
    "Nj",
    "latitudeOfFirstGridPointInDegrees",
    "longitudeOfFirstGridPointInDegrees",
)

Message = pygrib.gribmessage

# GRIB's own names for the fields and levels the forecast reads.
ISOBARIC = "isobaricInhPa"
ABOVE_GROUND = "heightAboveGround"
HEIGHT = "gh"
TEMPERATURE = "t"
TEMPERATURE_2M = "2t"
U_WIND = "u"
V_WIND = "v"
U_WIND_10M = "10u"
V_WIND_10M = "10v"
WIND_10M = (U_WIND_10M, V_WIND_10M)
PRECIP = "tp"
OROGRAPHY = "orog"
LEVEL_PARTS = frozenset({HEIGHT, TEMPERATURE, U_WIND, V_WIND})
STEP_RANGE_SEPARATOR = "-"

_GRID_CACHE: dict[GridKey, tuple[Floats, Floats]] = {}


def grib_path(name: str) -> Path:
    return Path(GRIB_DIR) / name


def read_messages(path: Path) -> list[Message]:
    return list(pygrib.open(str(path)))


def message_from(body: bytes) -> Message:
    return pygrib.fromstring(body)


def _east_lons(lo: Floats) -> Floats:
    return np.where(lo > LON_WRAP, lo - FULL_TURN, lo)


def _grid(msg: Message) -> tuple[Floats, Floats, Floats]:
    """1-D lats/lons (ascending) and values for a regular lat/lon message, decoded once."""
    key = tuple(msg[name] for name in GRID_KEYS)
    if key not in _GRID_CACHE:
        la, lo = msg.latlons()
        lo = _east_lons(lo)
        _GRID_CACHE[key] = (la[:, 0], lo[0])
    lats, lons = _GRID_CACHE[key]
    vals = msg.values
    if lats[0] > lats[-1]:
        lats, vals = lats[::-1], vals[::-1]
    return lats, lons, vals


def _cell(axis: Floats, pos: float) -> tuple[int, float]:
    """The index below pos on an ascending axis, and how far pos is toward the next, 0 to 1."""
    i = int(np.clip(np.searchsorted(axis, pos) - 1, 0, len(axis) - 2))
    low, high = cast("float", axis[i]), cast("float", axis[i + 1])  # numpy floats, kept as such
    return i, (pos - low) / (high - low)


def _corners(vals: Floats, i: int, j: int) -> tuple[float, float, float, float]:
    """The four values around a point, as numpy floats."""
    return (
        cast("float", vals[i, j]),
        cast("float", vals[i, j + 1]),
        cast("float", vals[i + 1, j]),
        cast("float", vals[i + 1, j + 1]),
    )


def bilinear_many(msg: Message, points: list[LatLon]) -> list[float]:
    """Bilinear values at several (lat, lon) points from one decode of the message."""
    lats, lons, vals = _grid(msg)
    out: list[float] = []
    for lat, lon in points:
        i, y = _cell(lats, lat)
        j, x = _cell(lons, lon)
        v00, v01, v10, v11 = _corners(vals, i, j)
        out.append(
            float(v00 * (1 - x) * (1 - y) + v01 * x * (1 - y) + v10 * (1 - x) * y + v11 * x * y)
        )
    return out


def idw4(msg: Message, lat: float, lon: float) -> float:
    """Inverse-distance value from the 4 nearest points (for the HRRR's curved grid)."""
    la, lo = msg.latlons()
    lo = _east_lons(lo)
    d = (la - lat) ** 2 + ((lo - lon) * math.cos(math.radians(lat))) ** 2
    idx = np.argsort(d.ravel())[:IDW_NEAREST]
    w = 1 / np.sqrt(d.ravel()[idx] + IDW_EPSILON)
    return float((msg.values.ravel()[idx] * w).sum() / w.sum())


def complete_levels(levels: Iterable[dict[str, float]]) -> list[dict[str, float]]:
    """The pressure levels that have a height, a temperature and both winds."""
    return [level for level in levels if set(level) >= LEVEL_PARTS]


def ten_meter_wind(w10: dict[str, float]) -> tuple[float, float] | None:
    return (w10[U_WIND_10M], w10[V_WIND_10M]) if len(w10) == len(WIND_10M) else None
