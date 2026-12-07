"""A model's steps at one place turned into rows of weather at one elevation.

The temperature and wind at a height from a model's profile, the freezing
level, the share of precipitation falling as snow and how fluffy it is
(Kuchera). Moved from the artifact's forecast.py without changing a formula.
"""

import datetime as dt
from dataclasses import dataclass
from itertools import pairwise

import numpy as np

from pipeline.forecast_settings import (
    ALL_RAIN_C,
    ALL_SNOW_C,
    FT,
    KELVIN,
    KUCHERA_MAX,
    KUCHERA_MIN,
    KUCHERA_PIVOT_K,
    LAPSE,
    SNOW_LEVEL_TO_FREEZING_M,
    SURFACE_WIND_BELOW_FT,
    Model,
)
from pipeline.model_steps import (
    HEIGHT,
    TEMPERATURE,
    ModelStep,
    NwsStep,
    Profile,
    U,
    V,
    Wind,
    complete,
    model_steps,
    nws_steps,
)

KUCHERA_BASE = 12


@dataclass(frozen=True)
class _Reading:
    valid: dt.datetime
    t: float
    wind: Wind | None
    frz: float | None
    ratio: float
    acc: float
    nws_snow_acc: float | None  # the NWS's own snow total, for the NWS only


@dataclass(frozen=True)
class PointRow:
    """One step of weather at one elevation, with what fell since the step before."""

    valid: dt.datetime
    t: float  # C
    wind: Wind | None  # m/s
    frz: float | None  # freezing level, m
    acc: float  # precipitation since the run began, mm
    p_inc: float  # precipitation since the step before, mm
    s_inc: float  # snow since the step before, mm
    nws_s_inc: float  # the NWS's own snow since the step before, mm (0 for other models)


def profile_at(prof: Profile, z: float) -> tuple[float, float, float] | None:
    """Interpolate T (C), u, v (m/s) at height z (m) from [(height, T, u, v), ...]."""
    levels = sorted(p for p in prof if complete(p))
    if not levels:
        return None
    zs = [p[HEIGHT] for p in levels]
    if z <= zs[0]:  # below the lowest level: extend with a standard lapse rate
        _, t, u, v = levels[0]
        return t + (zs[0] - z) * LAPSE, u, v
    if z >= zs[-1]:
        _, t, u, v = levels[-1]
        return t - (z - zs[-1]) * LAPSE, u, v

    def at(k: int) -> float:
        return float(np.interp(z, zs, [p[k] for p in levels]))

    return at(TEMPERATURE), at(U), at(V)


def freezing_level(prof: Profile) -> float | None:
    pts = sorted((p[HEIGHT], p[TEMPERATURE]) for p in prof if complete(p))
    for (z1, t1), (z2, t2) in pairwise(pts):
        if t1 >= 0 > t2:
            return z1 + (z2 - z1) * t1 / (t1 - t2)
    if pts and pts[0][1] < 0:
        return pts[0][0]  # already below freezing at the lowest level
    return None


def kuchera_ratio(prof: Profile, z: float, t_point: float) -> float:
    """Snow-to-liquid ratio (Kuchera method): colder columns give fluffier snow."""
    temps = [t_point, *(p[TEMPERATURE] for p in prof if complete(p) and p[HEIGHT] >= z)]
    tmax = max(temps) + KELVIN
    if tmax <= KUCHERA_PIVOT_K:
        r = KUCHERA_BASE + (KUCHERA_PIVOT_K - tmax)
    else:
        r = KUCHERA_BASE + 2 * (KUCHERA_PIVOT_K - tmax)
    return min(KUCHERA_MAX, max(KUCHERA_MIN, r))


def snow_fraction(t: float) -> float:
    """Share of precipitation falling as snow, from air temperature at the spot (C)."""
    if t <= ALL_SNOW_C:
        return 1.0
    if t >= ALL_RAIN_C:
        return 0.0
    return (ALL_RAIN_C - t) / 2.0


def _model_readings(steps: list[ModelStep], elev_m: float) -> list[_Reading]:
    surface = elev_m / FT < SURFACE_WIND_BELOW_FT
    readings: list[_Reading] = []
    for s in steps:
        pa = profile_at(s["prof"], elev_m)
        if pa is None:
            continue
        t, u, v = pa
        wind = s["w10"] if surface and s["w10"] else (u, v)
        frz = freezing_level(s["prof"])
        ratio = kuchera_ratio(s["prof"], elev_m, t)
        readings.append(_Reading(s["valid"], t, wind, frz, ratio, s["acc"], None))
    return readings


def _nws_readings(steps: list[NwsStep], elev_m: float) -> list[_Reading]:
    surface = elev_m / FT < SURFACE_WIND_BELOW_FT
    readings: list[_Reading] = []
    for s in steps:
        t = s["t_grid"] - (elev_m - s["grid_elev_m"]) * LAPSE
        wind = s["w10"] if surface else None  # NWS winds are near-ground: only right at the base
        sl = s["sl"]
        frz = sl + SNOW_LEVEL_TO_FREEZING_M if sl is not None else None
        ratio = kuchera_ratio([], elev_m, t)
        readings.append(_Reading(s["valid"], t, wind, frz, ratio, s["acc"], s["snow_acc"]))
    return readings


def _row(reading: _Reading, prev: PointRow | None, prev_reading: _Reading | None) -> PointRow:
    p_inc = s_inc = nws_s_inc = 0.0
    if prev is not None and prev_reading is not None:
        p_inc = max(0.0, reading.acc - prev.acc)
        tm = (reading.t + prev.t) / 2
        s_inc = p_inc * snow_fraction(tm) * reading.ratio  # mm of snow
        if reading.nws_snow_acc is not None and prev_reading.nws_snow_acc is not None:
            nws_s_inc = max(0.0, reading.nws_snow_acc - prev_reading.nws_snow_acc)
    return PointRow(
        valid=reading.valid,
        t=reading.t,
        wind=reading.wind,
        frz=reading.frz,
        acc=reading.acc,
        p_inc=p_inc,
        s_inc=s_inc,
        nws_s_inc=nws_s_inc,
    )


def point_rows(model: str, steps: object, elev_m: float) -> list[PointRow]:
    """Turn a model's raw steps at one place into rows of weather at one elevation."""
    if model == Model.NWS:
        readings = _nws_readings(nws_steps(steps), elev_m)
    else:
        readings = _model_readings(model_steps(steps), elev_m)
    rows: list[PointRow] = []
    prev: PointRow | None = None
    prev_reading: _Reading | None = None
    for reading in readings:
        prev = _row(reading, prev, prev_reading)
        prev_reading = reading
        rows.append(prev)
    return rows
