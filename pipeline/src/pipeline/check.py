"""Sanity checks on a refresh's output before it is published (plan 01, step 5).

    msh-check OUT_DIR --log LOG --previous-log PREVIOUS [--mountain ID]
        reads OUT_DIR/data.json and OUT_DIR/forecast.json, and compares the
        forecast log this run wrote (LOG) with the one it downloaded (PREVIOUS)

Fails (exit 1) naming every check that did not pass:
  - every mountain level has at least two models in its chart series
  - forecast.json has the main sno-park's daily forecast (the first sno-park
    in the mountain's config: parks.marble.days for Mount St. Helens)
  - every sno-park with a depth of its own (a fit, or a station at it) has a
    series that reaches today (Pacific time)
  - data.json has every SNOTEL station in the mountain's config
  - the forecast log holds no fewer issued forecasts than the one downloaded
    from R2 at the start of the run (plan 06). forecast.py starts an empty log
    when it cannot read one, and uploading that would erase the history.
"""

import argparse
import datetime as dt
import logging
from pathlib import Path
from typing import TYPE_CHECKING

from pipeline.json_shape import ShapeError, as_list, as_object, as_str, field, read_json
from pipeline.mountain import Mountain
from pipeline.mountain_read import config_path, read_mountain
from pipeline.park_estimate import gives_base_number
from pipeline.settings import (
    DATA_FILE,
    DEFAULT_MOUNTAIN,
    FORECAST_FILE,
    FORECAST_LOG_FILE,
    MIN_MODELS_PER_LEVEL,
    PACIFIC,
    DataField,
)

if TYPE_CHECKING:
    from collections.abc import Callable

log = logging.getLogger("check")


def check_mountain_levels(forecast: object) -> list[str]:
    where = FORECAST_FILE
    mountain = as_object(field(as_object(forecast, where), DataField.MOUNTAIN, where), where)
    levels = as_list(field(mountain, DataField.LEVELS, where), f"{where} mountain.levels")
    if not levels:
        return [f"{where}: mountain.levels is empty"]
    problems: list[str] = []
    for index, value in enumerate(levels):
        level = as_object(value, f"{where} mountain.levels[{index}]")
        name = as_str(field(level, DataField.ID, where), f"{where} level id")
        series = as_object(field(level, DataField.SERIES, where), f"{where} level {name}")
        models = as_object(field(series, DataField.MODELS, where), f"{where} level {name}")
        if len(models) < MIN_MODELS_PER_LEVEL:
            counted = f"{len(models)} models ({sorted(models)})"
            needed = f"needs at least {MIN_MODELS_PER_LEVEL}"
            problems.append(f"{where}: mountain level {name} has {counted}, {needed}")
    return problems


def check_main_park_days(forecast: object, mountain: Mountain) -> list[str]:
    where = FORECAST_FILE
    key = mountain.parks[0].key
    parks = as_object(field(as_object(forecast, where), DataField.PARKS, where), where)
    main_park = as_object(field(parks, key, where), f"{where} parks.{key}")
    days = as_list(field(main_park, DataField.DAYS, where), f"{where} parks.{key}.days")
    return [] if days else [f"{where}: parks.{key}.days is empty"]


def check_park_series(data: object, today: dt.date, mountain: Mountain) -> list[str]:
    where = DATA_FILE
    parks = as_object(field(as_object(data, where), DataField.PARKS, where), where)
    problems: list[str] = []
    # A base shown from the nearest station, or with none, has no series of its own.
    for key in (park.key for park in mountain.parks if gives_base_number(park.snow)):
        park = as_object(field(parks, key, where), f"{where} parks.{key}")
        series = as_list(field(park, DataField.SERIES, where), f"{where} parks.{key}.series")
        if not series:
            problems.append(f"{where}: parks.{key}.series is empty")
            continue
        last = as_list(series[-1], f"{where} parks.{key}.series[-1]")
        last_date = as_str(last[0] if last else None, f"{where} parks.{key}.series[-1] date")
        if last_date < today.isoformat():
            problems.append(f"{where}: parks.{key}.series ends {last_date}, before today {today}")
    return problems


def check_stations(data: object, mountain: Mountain) -> list[str]:
    where = DATA_FILE
    stations = as_object(field(as_object(data, where), DataField.STATIONS, where), where)
    expected = sorted(station.key for station in mountain.stations)
    if sorted(stations) == expected:
        return []
    return [f"{where}: stations are {sorted(stations)}, expected {expected}"]


def check_log_kept(previous_log: object, log: object) -> list[str]:
    where = FORECAST_LOG_FILE
    try:
        before = as_object(field(as_object(previous_log, where), DataField.FORECASTS, where), where)
        after = as_object(field(as_object(log, where), DataField.FORECASTS, where), where)
    except ShapeError as error:
        return [str(error)]
    if len(after) >= len(before):
        return []
    shrunk = f"{len(after)} issued forecasts, fewer than the {len(before)} downloaded"
    return [f"{where}: {shrunk} at the start"]


def find_problems(data: object, forecast: object, today: dt.date, mountain: Mountain) -> list[str]:
    checks: list[Callable[[], list[str]]] = [
        lambda: check_mountain_levels(forecast),
        lambda: check_main_park_days(forecast, mountain),
        lambda: check_park_series(data, today, mountain),
        lambda: check_stations(data, mountain),
    ]
    problems: list[str] = []
    for check in checks:
        try:
            problems.extend(check())
        except ShapeError as error:
            problems.append(str(error))
    return problems


def check_folder(folder: Path, today: dt.date, mountain: Mountain) -> list[str]:
    try:
        data = read_json(folder / DATA_FILE)
        forecast = read_json(folder / FORECAST_FILE)
    except (OSError, ShapeError) as error:
        return [f"Reading the refresh output in {folder}: {error}"]
    return find_problems(data, forecast, today, mountain)


def check_log_files(previous_path: Path, path: Path) -> list[str]:
    try:
        previous_log = read_json(previous_path)
        log = read_json(path)
    except (OSError, ShapeError) as error:
        return [f"Reading the forecast logs {previous_path} and {path}: {error}"]
    return check_log_kept(previous_log, log)


def main(argv: list[str] | None = None) -> int:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    parser = argparse.ArgumentParser(prog="msh-check", description=__doc__)
    _ = parser.add_argument("folder", type=Path, help="holds data.json and forecast.json")
    _ = parser.add_argument(
        "--log", type=Path, required=True, help="the forecast log this run wrote"
    )
    _ = parser.add_argument(
        "--previous-log", type=Path, required=True, help="the forecast log as downloaded"
    )
    _ = parser.add_argument(
        "--mountain", default=DEFAULT_MOUNTAIN, help="the mountain's id, its config in mountains/"
    )
    args = parser.parse_args(argv)
    mountain = read_mountain(config_path(str(args.mountain)))  # pyright: ignore[reportAny]
    folder = Path(str(args.folder))  # pyright: ignore[reportAny]
    log_path = Path(str(args.log))  # pyright: ignore[reportAny]
    previous_path = Path(str(args.previous_log))  # pyright: ignore[reportAny]
    problems = check_folder(folder, dt.datetime.now(PACIFIC).date(), mountain)
    problems.extend(check_log_files(previous_path, log_path))
    for problem in problems:
        log.error("Check failed: %s", problem)
    if problems:
        return 1
    log.info("All checks passed on %s", folder)
    return 0
