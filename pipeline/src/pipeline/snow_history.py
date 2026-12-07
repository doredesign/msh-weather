"""SNOTEL snow depths for the season so far, and each station's latest reading.

From the NRCS AWDB web service, falling back to NOAA NOHRSC's relay when it
fails. Moved from the artifact's update.py without changing a request or a
reading.
"""

import concurrent.futures as cf
import datetime as dt
import json
import logging
from collections.abc import Sequence
from dataclasses import dataclass
from functools import partial
from typing import cast

from pipeline import update_fetch
from pipeline.mountain import Station
from pipeline.settings import AWDB_DATA_URL

log = logging.getLogger("update")

type JsonObject = dict[str, object]
type History = dict[str, dict[str, float]]  # date -> station key -> depth, in
type Latest = dict[str, tuple[float, str]]  # station key -> (depth, UTC hour "YYYY-MM-DD HH")

AWDB_DEPTHS = AWDB_DATA_URL + (
    "?stationTriplets={triplets}&elements=SNWD&duration={duration}&beginDate={begin}&endDate={end}"
)
DAILY = "DAILY"
HOURLY = "HOURLY"
AWDB_TIMEOUT_S = 90
MAX_DEPTH_IN = 400  # a reading at or above this is a sensor fault
# AWDB hourly times are local standard time (UTC-8).
AWDB_HOURLY_ZONE = dt.timezone(dt.timedelta(hours=-8))
AWDB_HOUR_FORMAT = "%Y-%m-%d %H:%M"
LATEST_FORMAT = "%Y-%m-%d %H"
HOURLY_DAYS_BACK = 2
SPACE = " "
URL_SPACE = "%20"

# AWDB's field names.
STATION_TRIPLET = "stationTriplet"
DATA = "data"
VALUES = "values"
DATE = "date"
VALUE = "value"

NOHRSC_FILE = (
    "https://www.nohrsc.noaa.gov/nsa/discussions_text/Northwest/snowdepth/"
    "{day:%Y%m}/snowdepth_{day:%Y%m%d}{hour}_e.txt"
)
NOHRSC_SEPARATOR = "|"
NOHRSC_MIN_PARTS = 9
NOHRSC_ID, NOHRSC_TIME, NOHRSC_DEPTH = 0, 6, 7
DAILY_HOURS = ("06", "12", "00", "18")  # the 06Z file normally carries the midnight depth
LATEST_HOURS = ("18", "12", "06", "00")
LATEST_DAYS_BACK = 3
NOHRSC_WORKERS = 8
SEASON_START_MONTH = 10


@dataclass(frozen=True)
class SnowReadings:
    history: History
    latest: Latest


def _nohrsc_depth(parts: list[str]) -> float | None:
    try:
        return float(parts[NOHRSC_DEPTH])
    except ValueError:
        return None


def nohrsc_file(day: dt.date, hh: str, nohrsc_keys: dict[str, str]) -> Latest:
    """nohrsc_keys: NOHRSC station id -> the station's key."""
    try:
        txt = update_fetch.get(NOHRSC_FILE.format(day=day, hour=hh))
    except Exception:  # noqa: BLE001 (a missing file is no readings)
        return {}
    out: Latest = {}
    for line in txt.splitlines():
        p = line.split(NOHRSC_SEPARATOR)
        if len(p) >= NOHRSC_MIN_PARTS and p[NOHRSC_ID] in nohrsc_keys:
            depth = _nohrsc_depth(p)
            if depth is not None:
                out[nohrsc_keys[p[NOHRSC_ID]]] = (depth, p[NOHRSC_TIME])
    return out


def daily_reading(day: dt.date, nohrsc_keys: dict[str, str]) -> tuple[str, dict[str, float]]:
    """Midnight-ish SNOTEL depth for a day: the 06Z file normally carries it."""
    got: Latest = {}
    for hh in DAILY_HOURS:
        for k, v in nohrsc_file(day, hh, nohrsc_keys).items():
            _ = got.setdefault(k, v)
        if len(got) == len(nohrsc_keys):
            break
    return day.isoformat(), {k: v[0] for k, v in got.items()}


def season_start(today: dt.date) -> dt.date:
    return dt.date(today.year if today.month >= SEASON_START_MONTH else today.year - 1, 10, 1)


def awdb(
    duration: str, begin: dt.date | str, end: dt.date | str, stations: Sequence[Station]
) -> dict[str, list[tuple[str, float]]]:
    """{key: [(date-or-datetime string, value), ...]} snow depth from NRCS AWDB."""
    triplets = ",".join(s_.triplet for s_ in stations)
    url = AWDB_DEPTHS.format(triplets=triplets, duration=duration, begin=begin, end=end)
    trip = {s_.triplet: s_.key for s_ in stations}
    out: dict[str, list[tuple[str, float]]] = {}
    body = update_fetch.get(url.replace(SPACE, URL_SPACE), timeout=AWDB_TIMEOUT_S)
    for stn in cast("list[JsonObject]", json.loads(body)):
        data = cast("list[JsonObject]", stn.get(DATA))
        vals = cast("list[JsonObject]", data[0][VALUES]) if data else []
        out[trip[cast("str", stn[STATION_TRIPLET])]] = [
            (cast("str", v[DATE]), float(cast("float", v[VALUE])))
            for v in vals
            if v.get(VALUE) is not None and 0 <= cast("float", v[VALUE]) < MAX_DEPTH_IN
        ]
    return out


def _awdb_readings(stations: Sequence[Station], today: dt.date, readings: SnowReadings) -> None:
    """The season's daily depths and the latest hourly one, into readings as they arrive."""
    daily = awdb(DAILY, season_start(today), today, stations)
    for k, rows in daily.items():
        for d, v in rows:
            readings.history.setdefault(d, {})[k] = v
    begin = f"{today - dt.timedelta(days=HOURLY_DAYS_BACK)} 00:00"
    hourly = awdb(HOURLY, begin, f"{today} 23:00", stations)
    for k, rows in hourly.items():
        if rows:
            t_local = dt.datetime.strptime(rows[-1][0], AWDB_HOUR_FORMAT).replace(
                tzinfo=AWDB_HOURLY_ZONE
            )
            readings.latest[k] = (rows[-1][1], t_local.astimezone(dt.UTC).strftime(LATEST_FORMAT))


def _nohrsc_latest(now: dt.datetime, nohrsc_keys: dict[str, str], latest: Latest) -> None:
    for back in range(LATEST_DAYS_BACK):
        day = (now - dt.timedelta(days=back)).date()
        for hh in LATEST_HOURS:
            for k, reading in nohrsc_file(day, hh, nohrsc_keys).items():
                _ = latest.setdefault(k, reading)


def read_snow(
    stations: Sequence[Station], now: dt.datetime, today: dt.date, history_days: int
) -> SnowReadings:
    """Season history (daily, midnight readings) and the latest hourly reading per station."""
    if not stations:  # a mountain with no station: nothing to ask AWDB or NOHRSC for
        return SnowReadings(history={}, latest={})
    nohrsc_keys = {s_.nohrsc_id: s_.key for s_ in stations if s_.nohrsc_id is not None}
    readings = SnowReadings(history={}, latest={})
    try:
        _awdb_readings(stations, today, readings)
    except Exception as e:  # noqa: BLE001 (NOHRSC stands in for whatever AWDB did not give)
        log.warning("AWDB failed, falling back to NOHRSC: %s", e)
    history = readings.history
    if not history:
        days = [today - dt.timedelta(days=i) for i in range(history_days, -1, -1)]
        with cf.ThreadPoolExecutor(NOHRSC_WORKERS) as ex:
            history = dict(ex.map(partial(daily_reading, nohrsc_keys=nohrsc_keys), days))
    latest = readings.latest
    if len(latest) < len(stations):
        _nohrsc_latest(now, nohrsc_keys, latest)
    # today's point = the latest hourly reading (daily values appear after midnight)
    for k, (v, _) in latest.items():
        _ = history.setdefault(today.isoformat(), {}).setdefault(k, v)
    return SnowReadings(history=dict(sorted(history.items())), latest=latest)
