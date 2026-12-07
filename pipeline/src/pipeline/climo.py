"""Past seasons of snow depth at each of a mountain's SNOTEL stations, for climo.json.

Moved from the old page's tools/climo_stations.py (plan 08) without changing a
number: each finished season since SEASONS_FROM, Nov 1 to the end of April,
every SEASON_STEP_DAYS days, as [day index from Nov 1, depth in inches].
Readings outside 0 to READING_MAX_IN are dropped as sensor glitches, and a
season with fewer than SEASON_MIN_READINGS readings is left out. The season in
progress is never included.

The rest of climo.json (each sno-park's past seasons and its calibration) is
kept as it is; a new mountain's file starts with the stations alone. Run once
a year, after the season ends, then upload with
`npx tsx src/scripts/ground/uploadGround.ts` (Peter runs it).

    uv run --project pipeline python -m pipeline.climo --out r2/data/<id>/climo.json [--mountain ID]
"""

import argparse
import datetime as dt
import json
import logging
from collections.abc import Callable, Mapping
from enum import StrEnum
from pathlib import Path
from urllib.parse import urlencode

from pipeline.json_shape import (
    JsonObject,
    ShapeError,
    as_list,
    as_object,
    as_str,
    parse_json,
    read_json,
)
from pipeline.mountain import Mountain, Station
from pipeline.mountain_read import config_path, read_mountain
from pipeline.settings import AWDB_DATA_URL, DEFAULT_MOUNTAIN
from pipeline.web import SourceError, fetch_bytes

log = logging.getLogger("climo")

type Fetch = Callable[[str], bytes]
type Season = list[tuple[int, float]]

SEASONS_FROM = 2008  # the first season, 2008-09
RECORD_BEGIN = "10-01"  # fetched from Oct 1 of SEASONS_FROM
RECORD_END = "07-01"  # to Jul 1 after the last finished season
SEASON_START_MONTH = 11  # Nov 1 is day 0
SEASON_LAST_DAY = 180
SEASON_STEP_DAYS = 3
READING_MAX_IN = 400
SEASON_MIN_READINGS = 40
NEW_SEASON_MONTH = 10  # from October the season just ended counts as finished

SNOW_DEPTH = "SNWD"
DAILY = "DAILY"


class ClimoField(StrEnum):
    """climo.json's fields, as the page reads them (src/lib/climo.ts)."""

    STATIONS = "stations"
    SEASONS = "seasons"


class AwdbField(StrEnum):
    STATION_TRIPLET = "stationTriplet"
    DATA = "data"
    VALUES = "values"
    DATE = "date"
    VALUE = "value"


def last_finished_season_start(today: dt.date) -> int:
    """The year the newest finished season began: before October, the one before last."""
    return today.year if today.month >= NEW_SEASON_MONTH else today.year - 1


def daily_depths_url(station: Station, end_year: int) -> str:
    query = {
        "stationTriplets": station.triplet,
        "elements": SNOW_DEPTH,
        "duration": DAILY,
        "beginDate": f"{SEASONS_FROM}-{RECORD_BEGIN}",
        "endDate": f"{end_year}-{RECORD_END}",
    }
    return f"{AWDB_DATA_URL}?{urlencode(query, safe=':,')}"


def parse_depths(body: bytes, station: Station) -> dict[str, float | None]:
    """The station's depth on each date AWDB answered, None where it has no value."""
    where = f"AWDB {station.triplet}"
    answered = as_list(parse_json(body, where), where)
    for index, item in enumerate(answered):
        entry = as_object(item, f"{where}[{index}]")
        if entry.get(AwdbField.STATION_TRIPLET) != station.triplet:
            continue
        data = as_list(entry.get(AwdbField.DATA, []), f"{where} data")
        if not data:
            return {}
        values = as_list(as_object(data[0], f"{where} data[0]").get(AwdbField.VALUES), where)
        return {_date(value, where): _depth(value, where) for value in values}
    return {}


def _date(value: object, where: str) -> str:
    return as_str(as_object(value, where).get(AwdbField.DATE), f"{where} date")


def _depth(value: object, where: str) -> float | None:
    depth = as_object(value, where).get(AwdbField.VALUE)
    if depth is None:
        return None
    if isinstance(depth, bool) or not isinstance(depth, int | float):
        raise ShapeError(f"{where}: expected a depth, got {depth!r}")
    return float(depth)


def season_series(depths: Mapping[str, float | None], start_year: int) -> Season:
    nov1 = dt.date(start_year, SEASON_START_MONTH, 1)
    series: Season = []
    for day in range(0, SEASON_LAST_DAY + 1, SEASON_STEP_DAYS):
        depth = depths.get((nov1 + dt.timedelta(days=day)).isoformat())
        if depth is not None and 0 <= depth < READING_MAX_IN:
            series.append((day, depth))
    return series


def station_seasons(depths: Mapping[str, float | None], last_start: int) -> dict[str, Season]:
    """Each finished season with enough readings, keyed like 2008-09."""
    seasons: dict[str, Season] = {}
    for year in range(SEASONS_FROM, last_start):
        series = season_series(depths, year)
        if len(series) >= SEASON_MIN_READINGS:
            seasons[f"{year}-{str(year + 1)[2:]}"] = series
    return seasons


def stations_climo(mountain: Mountain, fetch: Fetch, today: dt.date) -> JsonObject:
    last_start = last_finished_season_start(today)
    out: JsonObject = {}
    for station in mountain.stations:
        depths = parse_depths(fetch(daily_depths_url(station, last_start)), station)
        seasons = station_seasons(depths, last_start)
        out[station.key] = {ClimoField.SEASONS: seasons}
        log.info("%s: %d seasons", station.key, len(seasons))
    return out


def write_climo(path: Path, stations: JsonObject) -> None:
    """Replace the stations in climo.json, keeping everything else as it was."""
    climo: JsonObject = as_object(read_json(path), str(path)) if path.exists() else {}
    climo[ClimoField.STATIONS] = stations
    _ = path.write_text(json.dumps(climo, separators=(",", ":")))


def main(argv: list[str] | None = None) -> int:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    parser = argparse.ArgumentParser(prog="python -m pipeline.climo", description=__doc__)
    _ = parser.add_argument("--out", type=Path, required=True, help="the climo.json to update")
    _ = parser.add_argument(
        "--mountain", default=DEFAULT_MOUNTAIN, help="the mountain's id, its config in mountains/"
    )
    args = parser.parse_args(argv)
    out = Path(str(args.out))  # pyright: ignore[reportAny]
    mountain = read_mountain(config_path(str(args.mountain)))  # pyright: ignore[reportAny]
    try:
        stations = stations_climo(mountain, fetch_bytes, dt.datetime.now(dt.UTC).date())
    except (SourceError, ShapeError) as error:
        log.error("climo.json not written: %s", error)  # noqa: TRY400 (the message is the whole story)
        return 1
    out.parent.mkdir(parents=True, exist_ok=True)
    write_climo(out, stations)
    log.info("Wrote %s", out)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
