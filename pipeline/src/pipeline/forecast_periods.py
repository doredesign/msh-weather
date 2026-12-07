"""The forecast's periods: daylight and night at the summit, and whole days at the sno-parks.

Sunrise and sunset follow the NOAA (suncalc) method. Moved from the
artifact's forecast.py without changing a formula.
"""

import datetime as dt
import math
from dataclasses import dataclass

from pipeline.forecast_settings import DAILY_DAYS, PT, SUMMIT_DAYS, UTC, PeriodName
from pipeline.mountain import Summit

RAD = math.pi / 180
J1970 = 2440588
J2000 = 2451545
J0 = 0.0009
SECONDS_PER_DAY = 86400
NOON = dt.time(12)
MIDNIGHT = dt.time(0)
SUN_ALTITUDE_DEG = -0.833  # the sun's center at sunrise and sunset, with refraction
OBLIQUITY_DEG = 23.4397
PERIHELION_DEG = 102.9372


@dataclass(frozen=True)
class Period:
    date: dt.date
    name: PeriodName
    start: dt.datetime
    end: dt.datetime


@dataclass(frozen=True)
class _Sun:
    """The sun's mean anomaly and ecliptic longitude on a day, and the day's numbers."""

    anomaly: float
    ecliptic: float
    declination: float
    cycle: int
    approx_transit: float


def _transit(a: float, sun: _Sun) -> float:
    return J2000 + a + 0.0053 * math.sin(sun.anomaly) - 0.0069 * math.sin(2 * sun.ecliptic)


def _to_dt(j: float) -> dt.datetime:
    return dt.datetime.fromtimestamp((j + 0.5 - J1970) * SECONDS_PER_DAY, UTC)


def _sun(day: dt.date, lw: float) -> _Sun:
    noon = dt.datetime.combine(day, NOON, PT).astimezone(UTC)
    d = noon.timestamp() / SECONDS_PER_DAY - 0.5 + J1970 - J2000
    n = round(d - J0 - lw / (2 * math.pi))
    ds = J0 + lw / (2 * math.pi) + n
    m = RAD * (357.5291 + 0.98560028 * ds)
    c = RAD * (1.9148 * math.sin(m) + 0.02 * math.sin(2 * m) + 0.0003 * math.sin(3 * m))
    ecliptic = m + c + RAD * PERIHELION_DEG + math.pi
    dec = math.asin(math.sin(RAD * OBLIQUITY_DEG) * math.sin(ecliptic))
    return _Sun(anomaly=m, ecliptic=ecliptic, declination=dec, cycle=n, approx_transit=ds)


def sun_times(day: dt.date, lat: float, lon: float) -> tuple[dt.datetime, dt.datetime]:
    """Sunrise and sunset (UTC) for a local date.

    Standard -0.833 deg altitude (NOAA / suncalc method).
    """
    lw, phi = -lon * RAD, lat * RAD
    sun = _sun(day, lw)
    dec = sun.declination
    w = math.acos(
        (math.sin(SUN_ALTITUDE_DEG * RAD) - math.sin(phi) * math.sin(dec))
        / (math.cos(phi) * math.cos(dec))
    )
    jnoon = _transit(sun.approx_transit, sun)
    jset = _transit(J0 + (w + lw) / (2 * math.pi) + sun.cycle, sun)
    jrise = jnoon - (jset - jnoon)
    return _to_dt(jrise), _to_dt(jset)


def periods_summit(now_pt: dt.datetime, summit: Summit) -> list[Period]:
    """Day = sunrise to sunset, Night = sunset to the next sunrise.

    The two are unequal lengths, as in reality.
    """
    out: list[Period] = []
    day0 = now_pt.date()
    now = now_pt.astimezone(UTC)
    for i in range(SUMMIT_DAYS + 1):
        d = day0 + dt.timedelta(days=i)
        rise, sset = sun_times(d, summit.lat, summit.lon)
        next_rise, _ = sun_times(d + dt.timedelta(days=1), summit.lat, summit.lon)
        for name, s, e in ((PeriodName.DAY, rise, sset), (PeriodName.NIGHT, sset, next_rise)):
            if e > now:
                out.append(Period(d, name, s, e))
    return out


def periods_daily(now_pt: dt.datetime) -> list[Period]:
    out: list[Period] = []
    for i in range(DAILY_DAYS):
        d = now_pt.date() + dt.timedelta(days=i)
        s = dt.datetime.combine(d, MIDNIGHT, PT)
        e = s + dt.timedelta(days=1)
        out.append(Period(d, PeriodName.WHOLE_DAY, s.astimezone(UTC), e.astimezone(UTC)))
    return out
