"""Replay the check on station depths over past seasons (plan 16).

    uv run --project pipeline python pipeline/scripts/replay_depth_check.py [--first YEAR]

Reads each season's raw hourly readings (October through June) for the
estimate's stations from NRCS AWDB, one request a season, and runs the check at
the time of every refresh, on the days a refresh would be given. Prints how
often the newest depth sent was refused, and every refusal that looks like a
mistake: the station was still near the refused depth, and never back near the
one used, over the next five days. Run it before changing a limit in
depth_check_settings.py. Takes about 15 seconds a season.
"""

import argparse
import datetime as dt
import logging
import sys
import time
from bisect import bisect_right
from collections import Counter

from pipeline.depth_check import CHECK_ELEMENTS, DepthReading, check_depths, depth_readings
from pipeline.depth_check_settings import CHECK_DAYS, LATEST_DAYS
from pipeline.mountain_read import config_path, read_mountain
from pipeline.settings import DEFAULT_MOUNTAIN
from pipeline.station_readings import Hours, fetch_station_readings, with_retries
from pipeline.web import fetch_bytes

log = logging.getLogger("replay")

FIRST_SEASON = 2021
REFRESH_TIMES = (dt.time(12, 52, tzinfo=dt.UTC), dt.time(22, 52, tzinfo=dt.UTC))
NEAR_IN = 12.0
LOOK_AHEAD = dt.timedelta(days=5)


def is_mistake(readings: tuple[DepthReading, ...], end: int, used: float) -> bool:
    """Whether what came next says the refused depth at readings[end - 1] was real."""
    sent = readings[end - 1]
    later = [r.depth_in for r in readings[end:] if r.time - sent.time <= LOOK_AHEAD]
    is_back = any(abs(depth - used) <= NEAR_IN for depth in later)
    return bool(later) and not is_back


def replay(station: str, readings: tuple[DepthReading, ...]) -> Counter[str]:
    counts: Counter[str] = Counter()
    times = [reading.time for reading in readings]
    day, last = times[0].date(), times[-1].date()
    while day <= last:
        for clock in REFRESH_TIMES:
            now = dt.datetime.combine(day, clock)
            start = bisect_right(times, now - dt.timedelta(days=CHECK_DAYS))
            end = bisect_right(times, now)
            given = readings[start:end]
            if not given or now - given[-1].time > dt.timedelta(days=LATEST_DAYS):
                continue
            counts["refreshes"] += 1
            used = check_depths(given).kept[-1]
            if used == given[-1]:
                continue
            counts["refused"] += 1
            mistake = is_mistake(readings, end, used.depth_in)
            counts["mistakes"] += mistake
            log.info(
                "%s %s: sent %.0f in, used %.0f in from %s%s",
                station,
                f"{now:%Y-%m-%d %H:%M}Z",
                given[-1].depth_in,
                used.depth_in,
                f"{used.time:%m-%d %H:%M}Z",
                "  LOOKS LIKE A MISTAKE" if mistake else "",
            )
        day += dt.timedelta(days=1)
    return counts


def main() -> int:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(message)s", stream=sys.stdout)
    parser = argparse.ArgumentParser(description=__doc__)
    _ = parser.add_argument("--first", type=int, default=FIRST_SEASON, help="the first season")
    first = int(str(parser.parse_args().first))  # pyright: ignore[reportAny]
    now = dt.datetime.now(dt.UTC)
    stations = read_mountain(config_path(DEFAULT_MOUNTAIN)).stations
    fetch = with_retries(fetch_bytes, time.sleep)
    totals: Counter[str] = Counter()
    seasons = range(first, now.year + (now.month >= 10))  # noqa: PLR2004 (October)
    for done, year in enumerate(seasons, start=1):
        window = Hours(
            dt.datetime(year, 10, 1, 8, tzinfo=dt.UTC),
            min(now, dt.datetime(year + 1, 7, 1, 7, tzinfo=dt.UTC)),
        )
        season = fetch_station_readings(fetch, stations, CHECK_ELEMENTS, window)
        for station in stations:
            readings = depth_readings(season.times, season.values[station.key])
            if readings:
                totals += replay(station.name, readings)
        log.info("Season %d done, %d of %d: %s so far", year, done, len(seasons), dict(totals))
    return 0


if __name__ == "__main__":
    sys.exit(main())
