"""One model's numbers for a period, the middle and range across models, and how much they agree.

Moved from the artifact's forecast.py without changing a formula, a rounding
or a threshold.
"""

import datetime as dt
import math
import statistics as st
from collections.abc import Iterable
from dataclasses import dataclass
from typing import NotRequired, TypedDict

from pipeline.forecast_settings import (
    AGREE_MIN_MODELS,
    AGREE_PRECIP_IN,
    AGREE_SHARE,
    AGREE_SNOW_IN,
    AGREE_TEMP_F,
    AGREE_WIND_MPH,
    COMPASS,
    COVERAGE_SLACK,
    FT,
    MM_PER_IN,
    MS_TO_MPH,
    SNOW_SHARE_RAIN,
    SNOW_SHARE_SNOW,
    WET_IN,
    Agreement,
    PrecipType,
)
from pipeline.point_weather import PointRow, snow_fraction

FULL_CIRCLE = 360
COMPASS_STEP = 22.5  # degrees between the 16 points


class ModelPeriod(TypedDict):
    """One model's numbers for one period, as forecast.json lists them."""

    tmax_f: int
    tmin_f: int
    snow_share: float
    precip_in: float
    snow_in: float
    frz_ft: float | None
    wind_mph: NotRequired[int]
    wind_dir: NotRequired[str]
    gust_mph: NotRequired[int]


class Spread(TypedDict):
    """The middle value and the range across models, and how many models gave one."""

    mid: float
    lo: float
    hi: float
    n: int


@dataclass(frozen=True)
class Span:
    start: dt.datetime
    end: dt.datetime


def compass(deg: float) -> str:
    return COMPASS[int((deg % FULL_CIRCLE) / COMPASS_STEP + 0.5) % len(COMPASS)]


def _wind_fields(out: ModelPeriod, winds: list[tuple[float, float]]) -> None:
    spd = st.mean(math.hypot(u, v) for u, v in winds) * MS_TO_MPH
    um, vm = st.mean(u for u, _ in winds), st.mean(v for _, v in winds)
    out["wind_mph"] = round(spd)
    out["wind_dir"] = compass(math.degrees(math.atan2(-um, -vm)))
    out["gust_mph"] = round(max(math.hypot(u, v) for u, v in winds) * MS_TO_MPH)


def _covers(rows: list[PointRow], start: dt.datetime, end: dt.datetime) -> bool:
    span = end - start
    return bool(rows) and not (
        rows[0].valid > start + span * COVERAGE_SLACK
        or rows[-1].valid < end - span * COVERAGE_SLACK
    )


def summarize(
    rows: list[PointRow], period: Span, now: dt.datetime, *, use_nws_snow: bool
) -> ModelPeriod | None:
    """One model's numbers for one period [start, end).

    A period already under way counts from now.
    """
    start, end = period.start, period.end
    if start < now:
        start = now.replace(minute=0, second=0, microsecond=0)
    if not _covers(rows, start, end):
        return None  # model covers too little of the period
    inside = [r for r in rows if start <= r.valid < end]
    accum = [r for r in rows if start < r.valid <= end]
    if not inside:
        return None
    temps = [r.t for r in inside]
    winds = [r.wind for r in inside if r.wind is not None]
    frz = [r.frz for r in inside if r.frz is not None]
    precip = sum(r.p_inc for r in accum)
    snow = sum(r.nws_s_inc for r in accum) if use_nws_snow else sum(r.s_inc for r in accum)
    snow_water = sum(r.p_inc * snow_fraction(r.t) for r in accum)
    out: ModelPeriod = {
        "tmax_f": round(max(temps) * 9 / 5 + 32),
        "tmin_f": round(min(temps) * 9 / 5 + 32),
        "snow_share": round(snow_water / precip, 2) if precip > 0 else 0.0,
        "precip_in": round(precip / MM_PER_IN, 2),
        "snow_in": round(snow / MM_PER_IN, 1),
        "frz_ft": round(st.mean(frz) / FT, -2) if frz else None,
    }
    if winds:
        _wind_fields(out, winds)
    return out


def spread(values: Iterable[float | None]) -> Spread | None:
    vals = [v for v in values if v is not None]
    if not vals:
        return None
    return {"mid": round(st.median(vals), 1), "lo": min(vals), "hi": max(vals), "n": len(vals)}


def agreement(
    tmax: Spread | None, wind: Spread | None, snow: Spread | None, precip: Spread | None
) -> Agreement:
    """How much the models agree, from the spread of the key numbers."""
    if not tmax or tmax["n"] < AGREE_MIN_MODELS:
        return Agreement.SINGLE
    score = 0
    if tmax["hi"] - tmax["lo"] >= AGREE_TEMP_F:
        score += 1
    if wind and wind["hi"] - wind["lo"] >= AGREE_WIND_MPH:
        score += 1
    if snow and snow["hi"] - snow["lo"] >= max(AGREE_SNOW_IN, AGREE_SHARE * snow["hi"]):
        score += 1
    if precip and precip["hi"] - precip["lo"] >= max(AGREE_PRECIP_IN, AGREE_SHARE * precip["hi"]):
        score += 1
    if score == 0:
        return Agreement.HIGH
    return Agreement.MEDIUM if score == 1 else Agreement.LOW


def precip_type(models: dict[str, ModelPeriod]) -> PrecipType:
    """snow / mix / rain / none for a period.

    From the middle model's share of precip falling as snow.
    """
    shares: list[float] = []
    wets: list[float] = []
    for v in models.values():
        if v["precip_in"] >= WET_IN:
            wets.append(v["precip_in"])
            # snow_in / precip_in is ratio * snow share; divide out each model's ratio estimate
            shares.append(min(1.0, v.get("snow_share", 0.0)))
    if not wets or st.median([v["precip_in"] for v in models.values()]) < WET_IN:
        return PrecipType.NONE
    m = st.median(shares)
    if m >= SNOW_SHARE_SNOW:
        return PrecipType.SNOW
    return PrecipType.RAIN if m <= SNOW_SHARE_RAIN else PrecipType.MIX
