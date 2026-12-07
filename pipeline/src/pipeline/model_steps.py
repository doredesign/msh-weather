"""What each model's download holds at one point, step by step (forecast.py).

The fetchers return these as plain dicts, so the model cache (a pickle) and
the recorded run in tests/fixtures/golden/ hold exactly what they did before
the forecast was split into modules.
"""

import datetime as dt
from collections.abc import Sequence
from typing import TypedDict, TypeGuard, cast

from pipeline.json_shape import as_number, as_str
from pipeline.shared_models import POINT_LAT, POINT_LON, POINT_NWS_GRID

type Wind = tuple[float, float]  # toward east and north, m/s
type Level = tuple[float, float, float, float]  # height m, temperature C, u, v m/s
# A level as stored; the forecast skips any with a part missing.
type StoredLevel = tuple[float | None, float | None, float | None, float | None]
type Profile = Sequence[StoredLevel]


class ModelStep(TypedDict):
    """One forecast hour of GFS, ECMWF IFS or AIFS, or HRRR at a point."""

    valid: dt.datetime
    prof: Profile
    acc: float  # precipitation since the run began, mm
    w10: Wind | None


class NwsHour(TypedDict):
    """One hour of the NWS gridpoint forecast at a point."""

    valid: dt.datetime
    t_grid: float
    acc: float
    snow_acc: float
    sl: float | None
    w10: Wind | None


class NwsStep(NwsHour):
    """An NWS hour with the height of its grid cell's ground, added after download."""

    grid_elev_m: float


class NwsMeta(TypedDict):
    grid: str
    elev_ft: int
    updated: str | None


type Steps = dict[str, list[ModelStep]]
type NwsSteps = dict[str, list[NwsStep]]

# The key of a level's part, by position.
HEIGHT, TEMPERATURE, U, V = 0, 1, 2, 3
# A model's update time in NwsMeta.
NWS_UPDATED = "updated"


def complete(level: StoredLevel) -> TypeGuard[Level]:
    return None not in level


def lat_lon(point: dict[str, object], where: str) -> tuple[float, float]:
    return as_number(point[POINT_LAT], where), as_number(point[POINT_LON], where)


def nws_grid(point: dict[str, object], where: str) -> str:
    return as_str(point[POINT_NWS_GRID], where)


def model_steps(rows: object) -> list[ModelStep]:
    """A point's rows from the download, which holds them as the fetchers made them."""
    return cast("list[ModelStep]", rows)


def nws_steps(rows: object) -> list[NwsStep]:
    return cast("list[NwsStep]", rows)


def nws_meta(meta: object) -> NwsMeta:
    return cast("NwsMeta", meta)
