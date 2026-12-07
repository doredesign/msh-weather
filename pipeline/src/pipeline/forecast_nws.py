"""The National Weather Service gridpoint forecast, hour by hour at every point.

Each point's grid cell is chosen once and kept in the config (ADR-0021), never
looked up here. Moved from the artifact's forecast.py without changing a
formula or a request.
"""

import datetime as dt
import json
import math
import re
from typing import cast

from pipeline import forecast_fetch
from pipeline.forecast_settings import FT, KMH_PER_MS, NWS_GRIDPOINT, UTC
from pipeline.model_steps import NwsHour, NwsMeta, Wind, nws_grid
from pipeline.shared_models import ModelPoints

type JsonObject = dict[str, object]
type Hourly = dict[dt.datetime, dict[str, float]]

# api.weather.gov's field names.
PROPERTIES = "properties"
ELEVATION = "elevation"
VALUES = "values"
VALUE = "value"
VALID_TIME = "validTime"
UPDATE_TIME = "updateTime"
INTERVAL_SEPARATOR = "/"
TIME_MARK = "T"
DAY_MARK = "D"
HOUR_MARK = "H"
DURATION_PARTS = re.compile(r"(\d+)([HM])")
HOURS_PER_DAY = 24

# Each gridpoint series, the key it is kept under, and whether its value is a
# total over its interval (shared out by hour) or holds for every hour of it.
TEMPERATURE, QPF, SNOW, SNOW_LEVEL, WIND_SPEED, WIND_DIRECTION = (
    "t",
    "qpf",
    "snow",
    "sl",
    "ws",
    "wd",
)
SERIES = (
    ("temperature", TEMPERATURE, False),
    ("quantitativePrecipitation", QPF, True),
    ("snowfallAmount", SNOW, True),
    ("snowLevel", SNOW_LEVEL, False),
    ("windSpeed", WIND_SPEED, False),  # km/h, 20 ft above ground
    ("windDirection", WIND_DIRECTION, False),
)


def parse_valid(v: str) -> tuple[dt.datetime, int]:
    """The start and whole hours of an ISO 8601 interval such as 2026-12-05T00:00:00+00:00/PT6H."""
    start, dur = v.split(INTERVAL_SEPARATOR)
    t = dt.datetime.fromisoformat(start)
    d = dur[1:]
    dpart, tpart = [*d.split(TIME_MARK), ""][:2] if TIME_MARK in d else (d, "")
    hours = HOURS_PER_DAY * int(dpart[:-1]) if dpart.endswith(DAY_MARK) else 0
    for num, unit in cast("list[tuple[str, str]]", DURATION_PARTS.findall(tpart)):
        if unit == HOUR_MARK:
            hours += int(num)
    return t, max(1, hours)


def _spread(hourly: Hourly, series: JsonObject, key: str, *, shared: bool) -> None:
    for it in cast("list[JsonObject]", series.get(VALUES, [])):
        if it[VALUE] is None:
            continue
        value = cast("float", it[VALUE])
        t, h = parse_valid(cast("str", it[VALID_TIME]))
        for i in range(h):
            hh = (
                (t + dt.timedelta(hours=i))
                .astimezone(UTC)
                .replace(minute=0, second=0, microsecond=0)
            )
            hourly.setdefault(hh, {})[key] = value / h if shared else value


def _wind(h: dict[str, float]) -> Wind | None:
    if h.get(WIND_SPEED) is None or h.get(WIND_DIRECTION) is None:
        return None
    ms = h[WIND_SPEED] / KMH_PER_MS
    rad = math.radians(h[WIND_DIRECTION])
    return (-ms * math.sin(rad), -ms * math.cos(rad))


def _hours(hourly: Hourly) -> list[NwsHour]:
    series: list[NwsHour] = []
    acc, sacc = 0.0, 0.0
    for hh in sorted(hourly):
        h = hourly[hh]
        acc += h.get(QPF, 0.0)
        sacc += h.get(SNOW, 0.0)
        if TEMPERATURE not in h:
            continue
        series.append(
            {
                "valid": hh,
                "t_grid": h[TEMPERATURE],
                "acc": acc,
                "snow_acc": sacc,
                "sl": h.get(SNOW_LEVEL),
                "w10": _wind(h),
            }
        )
    return series


def fetch_nws(points: ModelPoints) -> tuple[dict[str, list[NwsHour]], dict[str, NwsMeta]]:
    out: dict[str, list[NwsHour]] = {}
    meta: dict[str, NwsMeta] = {}
    for k, p in points.items():
        grid = nws_grid(p, k)
        body = forecast_fetch.get(NWS_GRIDPOINT.format(grid=grid))
        g = cast("JsonObject", cast("JsonObject", json.loads(body))[PROPERTIES])
        elev = cast("float", cast("JsonObject", g[ELEVATION])[VALUE])
        hourly: Hourly = {}
        for name, key, shared in SERIES:
            _spread(hourly, cast("JsonObject", g.get(name, {})), key, shared=shared)
        out[k] = _hours(hourly)
        meta[k] = {
            "grid": grid,
            "elev_ft": round(elev / FT),
            "updated": cast("str | None", g.get(UPDATE_TIME)),
        }
    return out, meta
