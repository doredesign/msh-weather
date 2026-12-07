"""The NWS gridpoint forecast for a sno-park or station, day by day in Pacific time.

Moved from the artifact's update.py without changing a request, a sum or a
rounding.
"""

import datetime as dt
import json
from collections.abc import Callable, Iterator
from dataclasses import dataclass
from enum import Enum, auto
from typing import TypedDict, cast

from pipeline import update_fetch
from pipeline.settings import PACIFIC

type JsonObject = dict[str, object]

NWS_GRIDPOINT = "https://api.weather.gov/gridpoints/{grid}"
FORECAST_SUFFIX = "/forecast"
# api.weather.gov's field names.
PROPERTIES = "properties"
PERIODS = "periods"
VALUES = "values"
VALUE = "value"
VALID_TIME = "validTime"
ELEVATION = "elevation"
UPDATE_TIME = "updateTime"
INTERVAL_SEPARATOR = "/"
TIME_MARK = "T"
DAY_MARK = "D"
HOUR_MARK = "H"
HOURS_PER_DAY = 24
FT_PER_M = 3.28084
MM_PER_IN = 25.4
FORECAST_DAYS = 7


class Rule(Enum):
    """How an hour's value goes into its day."""

    SUM = auto()
    LOW = auto()
    HIGH = auto()
    MEAN = auto()


SNOW_MM, QPF_MM, TMAX_C, TMIN_C, TMEAN_C = "snow_mm", "qpf_mm", "tmax_c", "tmin_c", "tmean_c"
SL_MIN_M, SL_MAX_M, POP = "sl_min_m", "sl_max_m", "pop"
TEMPERATURE = "temperature"
SNOW_LEVEL = "snowLevel"
RULES = (
    ("snowfallAmount", SNOW_MM, Rule.SUM),
    ("quantitativePrecipitation", QPF_MM, Rule.SUM),
    (TEMPERATURE, TMAX_C, Rule.HIGH),
    (TEMPERATURE, TMIN_C, Rule.LOW),
    (TEMPERATURE, TMEAN_C, Rule.MEAN),
    (SNOW_LEVEL, SL_MIN_M, Rule.LOW),
    (SNOW_LEVEL, SL_MAX_M, Rule.HIGH),
    ("probabilityOfPrecipitation", POP, Rule.HIGH),
)


class ForecastDay(TypedDict):
    date: str
    snow_in: float
    precip_in: float
    tmax_f: int
    tmin_f: int
    tmean_f: float
    snowlevel_min_ft: float | None
    snowlevel_max_ft: float | None
    pop: float | None


def gridpoint(grid: str) -> JsonObject:
    """The gridpoint's numbers: its series, its ground's height and when it was updated."""
    body = cast("JsonObject", json.loads(update_fetch.get(NWS_GRIDPOINT.format(grid=grid))))
    return cast("JsonObject", body[PROPERTIES])


def nws(grid: str) -> tuple[JsonObject, list[JsonObject]]:
    """The gridpoint's numbers and its worded forecast periods (none if those fail)."""
    base = NWS_GRIDPOINT.format(grid=grid)
    props = gridpoint(grid)
    try:
        body = cast("JsonObject", json.loads(update_fetch.get(base + FORECAST_SUFFIX)))
        text = cast("list[JsonObject]", cast("JsonObject", body[PROPERTIES])[PERIODS])
    except Exception:  # noqa: BLE001 (the worded forecast is optional)
        text = []
    return props, text


def grid_elev_ft(props: JsonObject) -> int:
    return round(cast("float", cast("JsonObject", props[ELEVATION])[VALUE]) * FT_PER_M)


def parse_valid(v: str) -> tuple[dt.datetime, int]:
    start, dur = v.split(INTERVAL_SEPARATOR)
    t = dt.datetime.fromisoformat(start)
    # ISO-8601 duration like PT6H, P1D, P1DT6H
    hours = 0
    d = dur[1:]
    if TIME_MARK in d:
        dpart, tpart = d.split(TIME_MARK)
    else:
        dpart, tpart = d, ""
    if dpart.endswith(DAY_MARK):
        hours += HOURS_PER_DAY * int(dpart[:-1])
    num = ""
    for ch in tpart:
        if ch.isdigit():
            num += ch
        else:
            if ch == HOUR_MARK:
                hours += int(num)
            num = ""
    return t, max(1, hours)


def _items(grid: JsonObject, series: str) -> Iterator[tuple[dt.datetime, int, float]]:
    for item in cast("list[JsonObject]", cast("JsonObject", grid.get(series, {})).get(VALUES, [])):
        t, h = parse_valid(cast("str", item[VALID_TIME]))
        if item[VALUE] is None:
            continue
        yield t, h, cast("float", item[VALUE])


def _apply(day: dict[str, float], key: str, rule: Rule, val: float) -> None:
    if rule is Rule.LOW:
        day[key] = min(day.get(key, val), val)
    elif rule is Rule.HIGH:
        day[key] = max(day.get(key, val), val)


@dataclass(frozen=True)
class _Days:
    """Each Pacific day's values by key, and its hourly temperatures for the mean."""

    values: dict[str, dict[str, float]]
    temps: dict[str, list[float]]


def _spread(days: _Days, item: tuple[dt.datetime, int, float], key: str, rule: Rule) -> None:
    """One value over each hour it covers, into the day that hour falls in."""
    t, h, val = item
    for i in range(h):
        name = (t + dt.timedelta(hours=i)).astimezone(PACIFIC).date().isoformat()
        day = days.values.setdefault(name, {})
        if rule is Rule.SUM:
            day[key] = day.get(key, 0) + val / h
        elif rule is Rule.MEAN:
            days.temps.setdefault(name, []).append(val)
        else:
            _apply(day, key, rule, val)


def _by_day(grid: JsonObject) -> _Days:
    days = _Days(values={}, temps={})
    for series, key, rule in RULES:
        for item in _items(grid, series):
            _spread(days, item, key, rule)
    return days


def daily_forecast(grid: JsonObject, clock: Callable[[], dt.datetime]) -> list[ForecastDay]:
    by_day = _by_day(grid)
    days, temps = by_day.values, by_day.temps
    today = clock().astimezone(PACIFIC).date().isoformat()
    out: list[ForecastDay] = []
    for k in sorted(days):
        if k < today or k not in temps:
            continue
        d = days[k]
        tm = sum(temps[k]) / len(temps[k])
        out.append(
            {
                "date": k,
                "snow_in": round(d.get(SNOW_MM, 0) / MM_PER_IN, 1),
                "precip_in": round(d.get(QPF_MM, 0) / MM_PER_IN, 2),
                "tmax_f": round(d[TMAX_C] * 9 / 5 + 32),
                "tmin_f": round(d[TMIN_C] * 9 / 5 + 32),
                "tmean_f": round(tm * 9 / 5 + 32, 1),
                "snowlevel_min_ft": round(d[SL_MIN_M] * FT_PER_M, -2) if SL_MIN_M in d else None,
                "snowlevel_max_ft": round(d[SL_MAX_M] * FT_PER_M, -2) if SL_MAX_M in d else None,
                "pop": d.get(POP),
            }
        )
    return out[:FORECAST_DAYS]
