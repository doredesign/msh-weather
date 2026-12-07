"""The 3-hourly chart series at one level: each model's values, and their middle and range.

Moved from the artifact's forecast.py without changing a formula or a rounding.
"""

import datetime as dt
import math
import statistics as st
from typing import TypedDict

from pipeline.forecast_settings import (
    FT,
    MS_TO_MPH,
    SERIES_DAYS,
    SERIES_FIRST_DAY_H,
    SERIES_MIN_MODELS,
    SERIES_STEP_H,
)
from pipeline.point_weather import PointRow

FULL_CIRCLE = 360

type Values = list[float | None]


class ModelSeries(TypedDict):
    t: Values
    wind: Values
    frz: Values


class Band(TypedDict):
    mid: Values
    lo: Values
    hi: Values


class Series(TypedDict):
    times: list[str]
    models: dict[str, ModelSeries]
    t: Band
    wind: Band
    frz: Band
    dir: list[int | None]


type ByTime = dict[dt.datetime, PointRow]


def _times(by_model: dict[str, ByTime], now: dt.datetime) -> list[dt.datetime]:
    start = now.replace(minute=0, second=0, microsecond=0)
    start -= dt.timedelta(hours=start.hour % SERIES_STEP_H)
    times: list[dt.datetime] = []
    t = start
    while True:
        have = [m for m in by_model if t in by_model[m]]
        if len(have) < SERIES_MIN_MODELS and t > start + dt.timedelta(hours=SERIES_FIRST_DAY_H):
            break
        times.append(t)
        t += dt.timedelta(hours=SERIES_STEP_H)
        if t > start + dt.timedelta(days=SERIES_DAYS):
            break
    return times


def _fill_gaps(vals: Values) -> Values:
    """Linear fill for a single missing 3 h step between two values (AIFS is 6-hourly)."""
    out = list(vals)
    for i in range(1, len(out) - 1):
        before, after = out[i - 1], out[i + 1]
        if out[i] is None and before is not None and after is not None:
            out[i] = round((before + after) / 2, 1)
    return out


def _model_series(rows: ByTime, times: list[dt.datetime]) -> ModelSeries:
    tm = _fill_gaps([round(rows[x].t * 9 / 5 + 32, 1) if x in rows else None for x in times])
    wd = _fill_gaps(
        [
            round(math.hypot(*wind) * MS_TO_MPH)
            if x in rows and (wind := rows[x].wind) is not None
            else None
            for x in times
        ]
    )
    wd: Values = [round(v) if v is not None else None for v in wd]
    fz = _fill_gaps(
        [
            round(frz / FT, -1) if x in rows and (frz := rows[x].frz) is not None else None
            for x in times
        ]
    )
    return {"t": tm, "wind": wd, "frz": fz}


def _add_band(band: Band, vals: list[float]) -> None:
    band["mid"].append(round(st.median(vals), 1) if vals else None)
    band["lo"].append(min(vals) if vals else None)
    band["hi"].append(max(vals) if vals else None)


def _direction(by_model: dict[str, ByTime], x: dt.datetime) -> int | None:
    uv = [wind for rows in by_model.values() if x in rows and (wind := rows[x].wind) is not None]
    if not uv:
        return None
    um, vm = st.median(u for u, _ in uv), st.median(v for _, v in uv)
    return round(math.degrees(math.atan2(-um, -vm)) % FULL_CIRCLE)


def _present(vals: Values) -> list[float]:
    return [v for v in vals if v is not None]


def build_timeseries(series: dict[str, list[PointRow]], now: dt.datetime) -> Series:
    """3-hourly values per model plus the middle and range across models."""
    by_model = {m: {r.valid: r for r in rows} for m, rows in series.items()}
    times = _times(by_model, now)
    out: Series = {
        "times": [x.isoformat() for x in times],
        "models": {},
        "t": {"mid": [], "lo": [], "hi": []},
        "wind": {"mid": [], "lo": [], "hi": []},
        "frz": {"mid": [], "lo": [], "hi": []},
        "dir": [],
    }
    for m, rows in by_model.items():
        values = _model_series(rows, times)
        if any(v is not None for v in values["t"]):
            out["models"][m] = values
    for i, x in enumerate(times):
        models = out["models"].values()
        _add_band(out["t"], _present([v["t"][i] for v in models]))
        _add_band(out["wind"], _present([v["wind"][i] for v in models]))
        _add_band(out["frz"], _present([v["frz"][i] for v in models]))
        out["dir"].append(_direction(by_model, x))
    return out
