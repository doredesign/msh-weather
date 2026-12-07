"""HRRR 3 km from NOAA, through the NOMADS grib filter, for the first 48 hours.

Moved from the artifact's forecast.py without changing a formula or a request.
"""

import datetime as dt
import math
from dataclasses import dataclass, field

from pipeline import forecast_fetch
from pipeline.forecast_settings import (
    CYCLE_H,
    HRRR_CENTRAL_LON,
    HRRR_FILE,
    HRRR_FILTER,
    HRRR_HOURS,
    HRRR_QUERY,
    HRRR_RUN_INDEX,
    HRRR_TRUE_LAT,
    KELVIN,
    NOMADS_LOOKBACK_H,
    RUN_DAY_FORMAT,
    UTC,
)
from pipeline.grib_read import (
    ABOVE_GROUND,
    HEIGHT,
    ISOBARIC,
    OROGRAPHY,
    PRECIP,
    TEMPERATURE,
    TEMPERATURE_2M,
    U_WIND,
    U_WIND_10M,
    V_WIND,
    V_WIND_10M,
    WIND_10M,
    Message,
    complete_levels,
    grib_path,
    idw4,
    read_messages,
)
from pipeline.model_steps import Level, ModelStep, Steps, lat_lon
from pipeline.mountain import Box
from pipeline.shared_models import ModelPoints

SCREEN_TEMPERATURES = (TEMPERATURE_2M, TEMPERATURE)
FROM_RUN_START = "0-"  # a precipitation field summed from the run's start
SCREEN_HEIGHT_M = 2
NO_LEVEL_M = 9e9  # higher than any level, when the profile is empty


@dataclass
class _PointFields:
    levels: dict[int, dict[str, float]] = field(default_factory=dict)
    t2: float | None = None
    orog: float | None = None
    tp: float = 0.0
    w10: dict[str, float] = field(default_factory=dict)


def latest_hrrr(now: dt.datetime) -> dt.datetime:
    for back in range(0, NOMADS_LOOKBACK_H, CYCLE_H):
        t = now - dt.timedelta(hours=back)
        cyc = (t.hour // CYCLE_H) * CYCLE_H
        d = t.strftime(RUN_DAY_FORMAT)
        if forecast_fetch.exists(HRRR_RUN_INDEX.format(day=d, cycle=cyc)):
            return dt.datetime.strptime(d, RUN_DAY_FORMAT).replace(hour=cyc, tzinfo=UTC)
    raise RuntimeError("no complete HRRR run found")


def hrrr_rotate(u: float, v: float, lon: float) -> tuple[float, float]:
    """HRRR winds are relative to its Lambert grid; turn them to true north/east."""
    a = math.sin(math.radians(HRRR_TRUE_LAT)) * math.radians(lon + HRRR_CENTRAL_LON)
    return math.cos(a) * u + math.sin(a) * v, -math.sin(a) * u + math.cos(a) * v


def _read_point(msgs: list[Message], lat: float, lon: float) -> _PointFields:
    got = _PointFields()
    for m in msgs:
        if m.typeOfLevel == ISOBARIC:
            got.levels.setdefault(m.level, {})[m.shortName] = idw4(m, lat, lon)
        elif m.typeOfLevel == ABOVE_GROUND and m.shortName in WIND_10M:
            got.w10[m.shortName] = idw4(m, lat, lon)
        elif m.shortName in SCREEN_TEMPERATURES and m.typeOfLevel == ABOVE_GROUND:
            got.t2 = idw4(m, lat, lon) - KELVIN
        elif m.shortName == OROGRAPHY:
            got.orog = idw4(m, lat, lon)
        elif m.shortName == PRECIP and str(m.stepRange).startswith(FROM_RUN_START):
            got.tp = idw4(m, lat, lon)
    return got


def _profile(got: _PointFields, lon: float) -> list[Level]:
    prof: list[Level] = []
    for lv in complete_levels(got.levels.values()):
        ue, ve = hrrr_rotate(lv[U_WIND], lv[V_WIND], lon)
        prof.append((lv[HEIGHT], lv[TEMPERATURE] - KELVIN, ue, ve))
    if got.t2 is not None and got.orog is not None:
        # 2 m temperature on HRRR's 3 km terrain: the best low-elevation signal it has
        lowest = min(prof)[0] if prof else NO_LEVEL_M
        if got.orog < lowest:
            w = min(prof) if prof else (got.orog, got.t2, 0, 0)
            prof.append((got.orog + SCREEN_HEIGHT_M, got.t2, w[2], w[3]))
    return prof


def _wind(got: _PointFields, lon: float) -> tuple[float, float] | None:
    if len(got.w10) != len(WIND_10M):
        return None
    return hrrr_rotate(got.w10[U_WIND_10M], got.w10[V_WIND_10M], lon)


def fetch_hrrr(init: dt.datetime, points: ModelPoints, box: Box) -> Steps:
    d, c = init.strftime(RUN_DAY_FORMAT), init.hour
    q = HRRR_QUERY.format(north=box.north, south=box.south, west=box.west, east=box.east)
    out: Steps = {k: [] for k in points}
    forecast_fetch.prefetch(
        [
            (
                HRRR_FILTER.format(day=d, cycle=c, hour=fh, query=q),
                grib_path(HRRR_FILE.format(hour=fh)),
            )
            for fh in HRRR_HOURS
        ]
    )
    for fh in HRRR_HOURS:
        msgs = read_messages(grib_path(HRRR_FILE.format(hour=fh)))
        for k, p in points.items():
            lat, lon = lat_lon(p, k)
            got = _read_point(msgs, lat, lon)
            step: ModelStep = {
                "valid": init + dt.timedelta(hours=fh),
                "prof": _profile(got, lon),
                "acc": got.tp,
                "w10": _wind(got, lon),
            }
            out[k].append(step)
    return out
