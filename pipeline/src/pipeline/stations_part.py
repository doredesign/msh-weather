"""The stations part: what each SNOTEL station sent this season (plan 14, decision 2).

    msh-stations OUT_DIR [--mountain ID] [--nrcs-down FILE]
        fetches from NRCS AWDB, in two requests (station_readings.py), the
        daily depth, water, precipitation total, high and low since the
        season's start (Oct 1) and the hourly depth, water, precipitation
        total and temperature of the last 14 days, for every station in the
        mountain's config (`stations` and `context_stations`), and writes
        OUT_DIR/parts/stations.json

A part of its own, like the satellite view's: msh-parts does not write it.

    {
      "refreshed_utc": when this step ran,
      "daily_from": the calendar date of the first entry of every daily list,
      "hourly_from_utc": the hour of the first entry of every hourly list, in UTC,
      "stations": {
        key: {                           every station in the config, always
          "name", "elev", "triplet", "lat", "lon",
          "daily":  {"depth", "water", "precip_total", "high", "low"},
          "hourly": {"depth", "water", "precip_total", "temp"}
        }
      }
    }

Every daily list has one entry for each day from `daily_from` through the
refresh's Pacific date, and every hourly list one for each hour from
`hourly_from_utc` through the newest hour any station sent. An entry is inches
(degrees F for high, low and temp) or null, and null means exactly "the station
sent no value for that day or hour". Values are as NRCS sent them, provisional
and unchecked: nothing is smoothed, filled or dropped here, so a spike or a
plainly wrong depth is published as it came, and the page's own rules decide
how to show it. station_readings.py says what a daily value's date means.

When the fetch fails, the answer is not AWDB's shape, no station sent a value,
or the lists do not line up (stations_check.py), it writes no file, removes any
older one from OUT_DIR, logs why and exits 1. The workflow carries on, and the
part's live copy stays.
"""

import argparse
import datetime as dt
import json
import logging
import time
from collections.abc import Callable
from pathlib import Path
from typing import cast

from pipeline import update
from pipeline.json_shape import JsonObject, ShapeError
from pipeline.mountain import ContextStation, Mountain, Station
from pipeline.mountain_read import config_path, read_mountain
from pipeline.nrcs_outage import ask_unless_down
from pipeline.parts import stamp
from pipeline.parts_settings import PART_FILE, PartField, PartId
from pipeline.settings import DEFAULT_MOUNTAIN, PACIFIC
from pipeline.station_readings import (
    Days,
    Fetch,
    Hours,
    Readings,
    Sleep,
    Values,
    fetch_station_readings,
    with_retries,
)
from pipeline.station_settings import (
    AWDB_REQUEST_GAP_S,
    DAILY_READINGS,
    HOURLY_DAYS,
    HOURLY_READINGS,
    Element,
    ReadingField,
    StationsField,
)
from pipeline.stations_check import rule_problems
from pipeline.web import SourceError, fetch_bytes

log = logging.getLogger("stations")

COMPACT = (",", ":")

type Clock = Callable[[], dt.datetime]
type ShownStation = Station | ContextStation

# The season rule is update.py's own, so the part and the estimate's series
# start on the same day. update.py is outside the type checker, so its type is
# stated here.
_SEASON_START = cast("Callable[[dt.date], dt.date]", update.season_start)


class StationsError(Exception):
    """The stations part could not be made; no file is written."""


def shown_stations(mountain: Mountain) -> tuple[ShownStation, ...]:
    """Every station the page shows: the estimate's, then the ones for context."""
    return (*mountain.stations, *mountain.context_stations)


def _any_sent(values: dict[str, dict[str, Values]], index: int) -> bool:
    return any(
        readings[index] is not None for station in values.values() for readings in station.values()
    )


def through_newest[Time](readings: Readings[Time]) -> Readings[Time]:
    """The readings cut to end at the newest time any station sent a value."""
    sent = [index for index in range(len(readings.times)) if _any_sent(readings.values, index)]
    if not sent:
        raise StationsError(f"no station sent a {readings.duration} value in the window asked")
    end = sent[-1] + 1
    cut = {
        key: {code: values[:end] for code, values in station.items()}
        for key, station in readings.values.items()
    }
    return Readings(readings.duration, readings.times[:end], cut)


def _as_sent(value: float | None) -> float | int | None:
    """A whole number without its ".0", as NRCS writes a depth; the number is the same."""
    return int(value) if value is not None and value.is_integer() else value


def _lists(
    values: dict[str, Values], fields: dict[ReadingField, Element]
) -> dict[str, list[float | int | None]]:
    return {name: [_as_sent(value) for value in values[code]] for name, code in fields.items()}


def build_part(
    stations: tuple[ShownStation, ...],
    daily: Readings[dt.date],
    hourly: Readings[dt.datetime],
    now: dt.datetime,
) -> JsonObject:
    """Pure: the part, from one daily and one hourly fetch of the same stations."""
    return {
        PartField.REFRESHED_UTC: stamp(now),
        StationsField.DAILY_FROM: daily.times[0].isoformat(),
        StationsField.HOURLY_FROM_UTC: hourly.times[0].isoformat(),
        StationsField.STATIONS: {
            station.key: {
                StationsField.NAME: station.name,
                StationsField.ELEV: station.elev_ft,
                StationsField.TRIPLET: station.triplet,
                StationsField.LAT: station.lat,
                StationsField.LON: station.lon,
                StationsField.DAILY: _lists(daily.values[station.key], DAILY_READINGS),
                StationsField.HOURLY: _lists(hourly.values[station.key], HOURLY_READINGS),
            }
            for station in stations
        },
    }


def lined_up(part: JsonObject) -> JsonObject:
    """The part, once its lists are known to line up (stations_check.py); otherwise it fails."""
    problems = rule_problems(part)
    if problems:
        listed = "; ".join(f"{p.path}: {p.problem} (found {p.found})" for p in problems)
        raise StationsError(f"the part's lists do not line up: {listed}")
    return part


def stations_part(fetch: Fetch, mountain: Mountain, now: dt.datetime, pause: Sleep) -> JsonObject:
    """The part as of `now`: two requests through `fetch`, with `pause` between them."""
    stations = shown_stations(mountain)
    today = now.astimezone(PACIFIC).date()
    daily = fetch_station_readings(
        fetch, stations, tuple(DAILY_READINGS.values()), Days(_SEASON_START(today), today)
    )
    if not any(_any_sent(daily.values, index) for index in range(len(daily.times))):
        raise StationsError(f"no station sent a {daily.duration} value in the window asked")
    pause(AWDB_REQUEST_GAP_S)
    hourly = fetch_station_readings(
        fetch,
        stations,
        tuple(HOURLY_READINGS.values()),
        Hours(now - dt.timedelta(days=HOURLY_DAYS), now),
    )
    return lined_up(build_part(stations, daily, through_newest(hourly), now))


def _utc_now() -> dt.datetime:
    return dt.datetime.now(dt.UTC)


def main(
    argv: list[str] | None = None,
    clock: Clock = _utc_now,
    fetch: Fetch = fetch_bytes,
    sleep: Sleep = time.sleep,
) -> int:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    parser = argparse.ArgumentParser(prog="msh-stations", description=__doc__)
    _ = parser.add_argument("folder", type=Path, help="the run's out folder; parts/ goes under it")
    _ = parser.add_argument(
        "--mountain", default=DEFAULT_MOUNTAIN, help="the mountain's id, its config in mountains/"
    )
    _ = parser.add_argument(
        "--nrcs-down", type=Path, help="where a step of this refresh marks NRCS down"
    )
    args = parser.parse_args(argv)
    marker = cast("Path | None", args.nrcs_down)
    path = Path(str(args.folder)) / PART_FILE[PartId.STATIONS]  # pyright: ignore[reportAny]
    mountain = read_mountain(config_path(str(args.mountain)))  # pyright: ignore[reportAny]
    asked = ", ".join(f"{s.key} ({s.triplet})" for s in shown_stations(mountain))
    now = clock().astimezone(dt.UTC)
    try:
        part = stations_part(
            ask_unless_down(with_retries(fetch, sleep), marker), mountain, now, sleep
        )
        text = json.dumps(part, separators=COMPACT, allow_nan=False)
    except (SourceError, ShapeError, StationsError) as error:
        path.unlink(missing_ok=True)
        log.error(  # noqa: TRY400 (the error is the message)
            "Held the %s part: reading %s's stations %s from NRCS AWDB as of %s: %s",
            PartId.STATIONS,
            mountain.id,
            asked,
            stamp(now),
            error,
        )
        return 1
    path.parent.mkdir(parents=True, exist_ok=True)
    _ = path.write_text(text, encoding="utf-8")
    log.info("Wrote %s, refreshed %s, %d bytes", path, part[PartField.REFRESHED_UTC], len(text))
    return 0
