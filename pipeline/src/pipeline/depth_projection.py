"""A depth projected through the forecast, its range from the models, and the depth's verdict.

Moved from the artifact's update.py without changing a formula or a threshold.
"""

from collections.abc import Sequence
from enum import StrEnum
from typing import TypedDict

from pipeline.nws_daily import ForecastDay

type Projection = list[tuple[str, float]]  # (date, depth in)
type ProjectionRange = list[tuple[str, float, float]]  # (date, low, high)

SETTLED_SHARE = 0.6  # new snow settles to ~60%
MELT_IN_PER_F = 0.25  # degree-day melt per deg F above freezing (daily mean)
FREEZING_F = 32
RAIN_MELT_IN_PER_IN = 1.0  # rain compacts/melts ~1 in per in
SNOW_TO_WATER = 10.0
SNOWY_DAY_IN = 0.5
COLD_DAY_F = 34
COLD_RAIN_SHARE = 0.3  # on a snowy, cold day, most of the "rain" is snow already counted


class Verdict(StrEnum):
    UNKNOWN = "unknown"
    GOOD = "good"
    FAIR = "fair"
    THIN = "thin"
    BARE = "bare"


GOOD_IN = 24
FAIR_IN = 12
THIN_IN = 4


class ModelSnow(TypedDict):
    lo: float
    hi: float


class ModelDay(TypedDict):
    """One day of forecast.json's stations or parks: the models' snow range."""

    date: str
    snow: ModelSnow | None


def verdict(d: float | None) -> Verdict:
    if d is None:
        return Verdict.UNKNOWN
    if d >= GOOD_IN:
        return Verdict.GOOD
    if d >= FAIR_IN:
        return Verdict.FAIR
    if d >= THIN_IN:
        return Verdict.THIN
    return Verdict.BARE


def project(start: float, fdays: Sequence[ForecastDay]) -> Projection:
    """Rough depth projection: new snow settles to ~60%; degree-day melt of
    0.25 in per deg F above 32 (daily mean); rain compacts/melts ~1 in per in."""
    d = start
    out: Projection = []
    for f in fdays:
        rain = max(0.0, f["precip_in"] - f["snow_in"] / SNOW_TO_WATER)
        if f["snow_in"] >= SNOWY_DAY_IN and f["tmean_f"] <= COLD_DAY_F:
            rain = rain * COLD_RAIN_SHARE
        d = max(
            0.0,
            d
            + SETTLED_SHARE * f["snow_in"]
            - MELT_IN_PER_F * max(0.0, f["tmean_f"] - FREEZING_F)
            - RAIN_MELT_IN_PER_IN * rain,
        )
        out.append((f["date"], round(d, 1)))
    return out


def project_range(
    start: float, fdays: Sequence[ForecastDay], model_days: list[ModelDay] | None
) -> ProjectionRange:
    """Projection band: same melt/settle rules, with each day's lowest and highest model snow."""
    by = {d["date"]: d for d in (model_days or []) if d.get("snow")}
    if not by:
        return []
    lo_days: list[ForecastDay] = []
    hi_days: list[ForecastDay] = []
    for f in fdays:
        m = by.get(f["date"])
        lo = f.copy()
        hi = f.copy()
        snow = m["snow"] if m else None
        if snow:
            lo["snow_in"] = snow["lo"]
            hi["snow_in"] = snow["hi"]
        lo_days.append(lo)
        hi_days.append(hi)
    lo_p, hi_p = project(start, lo_days), project(start, hi_days)
    return [(a[0], a[1], b[1]) for a, b in zip(lo_p, hi_p, strict=True)]
