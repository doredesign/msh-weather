"""ECMWF IFS and AIFS from ECMWF's open data, read at every point.

Each step's index lists where each field sits in the step's GRIB file, so only
the needed fields are downloaded, by byte range. Moved from the artifact's
forecast.py without changing a formula or a request.
"""

import concurrent.futures as cf
import datetime as dt
import json
from collections.abc import Sequence
from dataclasses import dataclass, field
from typing import cast

from pipeline import forecast_fetch
from pipeline.forecast_settings import (
    CYCLE_H,
    ECMWF_GRIB_SUFFIX,
    ECMWF_INDEX_SUFFIX,
    ECMWF_LEVELS,
    ECMWF_LOOKBACK_H,
    ECMWF_STEM,
    ECMWF_WORKERS,
    KELVIN,
    RUN_DAY_FORMAT,
    UTC,
)
from pipeline.grib_read import (
    HEIGHT,
    PRECIP,
    TEMPERATURE,
    U_WIND,
    V_WIND,
    WIND_10M,
    bilinear_many,
    complete_levels,
    message_from,
    ten_meter_wind,
)
from pipeline.model_steps import Level, ModelStep, Steps, lat_lon
from pipeline.shared_models import ModelPoints

# The index's field names and values.
LEVEL_TYPE = "levtype"
PRESSURE_LEVEL = "pl"
SURFACE = "sfc"
PARAM = "param"
LEVEL = "levelist"
OFFSET = "_offset"
LENGTH = "_length"
UPPER_PARAMS = (HEIGHT, TEMPERATURE, U_WIND, V_WIND)
SURFACE_PARAMS = (PRECIP, *WIND_10M)
METERS_UNITS = ("m",)  # IFS gives metres of water, AIFS gives kg/m2 (= mm)
MM_PER_M = 1000

type IndexEntry = dict[str, object]


@dataclass
class _PointFields:
    levels: dict[str, dict[str, float]] = field(default_factory=dict)
    surface: dict[str, float] = field(default_factory=dict)


def _stem(model_path: str, init: dt.datetime, step: int) -> str:
    d = init.strftime(RUN_DAY_FORMAT)
    return ECMWF_STEM.format(day=d, cycle=init.hour, path=model_path, step=step)


def latest_ecmwf(model_path: str, last_step: int, now: dt.datetime) -> dt.datetime:
    for back in range(0, ECMWF_LOOKBACK_H, CYCLE_H):
        t = now - dt.timedelta(hours=back)
        cyc = (t.hour // CYCLE_H) * CYCLE_H
        d = t.strftime(RUN_DAY_FORMAT)
        url = ECMWF_STEM.format(day=d, cycle=cyc, path=model_path, step=last_step)
        if forecast_fetch.exists(url + ECMWF_INDEX_SUFFIX):
            return dt.datetime.strptime(d, RUN_DAY_FORMAT).replace(hour=cyc, tzinfo=UTC)
    raise RuntimeError(f"no complete {model_path} run found")


def _wanted(x: IndexEntry) -> bool:
    return (
        x.get(LEVEL_TYPE) == PRESSURE_LEVEL
        and x[PARAM] in UPPER_PARAMS
        and x.get(LEVEL) in ECMWF_LEVELS
    ) or (x.get(LEVEL_TYPE) == SURFACE and x[PARAM] in SURFACE_PARAMS)


def _index(stem: str) -> list[IndexEntry]:
    lines = forecast_fetch.get(stem + ECMWF_INDEX_SUFFIX).decode().splitlines()
    return [cast("IndexEntry", json.loads(line)) for line in lines if line.strip()]


def _store(fields: _PointFields, x: IndexEntry, value: float, units: str) -> None:
    param = cast("str", x[PARAM])
    if param == PRECIP:
        fields.surface[PRECIP] = value * MM_PER_M if units in METERS_UNITS else value
    elif param in WIND_10M:
        fields.surface[param] = value
    else:
        fields.levels.setdefault(cast("str", x[LEVEL]), {})[param] = value


def fetch_ecmwf_step(
    model_path: str, init: dt.datetime, step: int, points: ModelPoints
) -> tuple[int, dict[str, _PointFields]]:
    stem = _stem(model_path, init, step)
    want = [x for x in _index(stem) if _wanted(x)]
    vals = {k: _PointFields() for k in points}
    keys = list(points)
    for x in want:
        byte_range = (cast("int", x[OFFSET]), cast("int", x[LENGTH]))
        m = message_from(forecast_fetch.get(stem + ECMWF_GRIB_SUFFIX, byte_range))
        at = bilinear_many(m, [lat_lon(points[k], k) for k in keys])
        for k, v in zip(keys, at, strict=True):
            _store(vals[k], x, v, m.units)
    return step, vals


def _step_row(init: dt.datetime, step: int, fields: _PointFields) -> ModelStep:
    prof: list[Level] = [
        (lv[HEIGHT], lv[TEMPERATURE] - KELVIN, lv[U_WIND], lv[V_WIND])
        for lv in complete_levels(fields.levels.values())
    ]
    return {
        "valid": init + dt.timedelta(hours=step),
        "prof": prof,
        "acc": fields.surface.get(PRECIP, 0.0),
        "w10": ten_meter_wind({k: fields.surface[k] for k in WIND_10M if k in fields.surface}),
    }


def fetch_ecmwf(
    model_path: str, init: dt.datetime, hours: Sequence[int], points: ModelPoints
) -> Steps:
    out: Steps = {k: [] for k in points}

    def one_step(s: int) -> tuple[int, dict[str, _PointFields]]:
        return fetch_ecmwf_step(model_path, init, s, points)

    with cf.ThreadPoolExecutor(ECMWF_WORKERS) as ex:
        res = dict(ex.map(one_step, hours))
    for s in hours:
        for k in points:
            out[k].append(_step_row(init, s, res[s][k]))
    return out
