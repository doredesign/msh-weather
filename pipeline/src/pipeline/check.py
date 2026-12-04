"""Sanity checks on a refresh's output before it is published (plan 01, step 5).

    msh-check OUT_DIR --log LOG --previous-log PREVIOUS
        reads OUT_DIR/data.json and OUT_DIR/forecast.json, and compares the
        forecast log this run wrote (LOG) with the one it downloaded (PREVIOUS)

Fails (exit 1) naming every check that did not pass:
  - every mountain level has at least two models in its chart series
  - forecast.json has the Marble Mountain daily forecast (parks.marble.days)
  - both sno-parks' estimated depth series reach today (Pacific time)
  - data.json has all six SNOTEL stations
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
from pipeline.settings import (
    DATA_FILE,
    FORECAST_FILE,
    FORECAST_LOG_FILE,
    MIN_MODELS_PER_LEVEL,
    PACIFIC,
    PARK_KEYS,
    PARK_MARBLE,
    STATION_KEYS,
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


def check_marble_days(forecast: object) -> list[str]:
    where = FORECAST_FILE
    parks = as_object(field(as_object(forecast, where), DataField.PARKS, where), where)
    marble = as_object(field(parks, PARK_MARBLE, where), f"{where} parks.{PARK_MARBLE}")
    days = as_list(field(marble, DataField.DAYS, where), f"{where} parks.{PARK_MARBLE}.days")
    return [] if days else [f"{where}: parks.{PARK_MARBLE}.days is empty"]


def check_park_series(data: object, today: dt.date) -> list[str]:
    where = DATA_FILE
    parks = as_object(field(as_object(data, where), DataField.PARKS, where), where)
    problems: list[str] = []
    for key in PARK_KEYS:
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


def check_stations(data: object) -> list[str]:
    where = DATA_FILE
    stations = as_object(field(as_object(data, where), DataField.STATIONS, where), where)
    if sorted(stations) == sorted(STATION_KEYS):
        return []
    return [f"{where}: stations are {sorted(stations)}, expected {sorted(STATION_KEYS)}"]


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


def find_problems(data: object, forecast: object, today: dt.date) -> list[str]:
    checks: list[Callable[[], list[str]]] = [
        lambda: check_mountain_levels(forecast),
        lambda: check_marble_days(forecast),
        lambda: check_park_series(data, today),
        lambda: check_stations(data),
    ]
    problems: list[str] = []
    for check in checks:
        try:
            problems.extend(check())
        except ShapeError as error:
            problems.append(str(error))
    return problems


def check_folder(folder: Path, today: dt.date) -> list[str]:
    try:
        data = read_json(folder / DATA_FILE)
        forecast = read_json(folder / FORECAST_FILE)
    except (OSError, ShapeError) as error:
        return [f"Reading the refresh output in {folder}: {error}"]
    return find_problems(data, forecast, today)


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
    args = parser.parse_args(argv)
    folder = Path(str(args.folder))  # pyright: ignore[reportAny]
    log_path = Path(str(args.log))  # pyright: ignore[reportAny]
    previous_path = Path(str(args.previous_log))  # pyright: ignore[reportAny]
    problems = check_folder(folder, dt.datetime.now(PACIFIC).date())
    problems.extend(check_log_files(previous_path, log_path))
    for problem in problems:
        log.error("Check failed: %s", problem)
    if problems:
        return 1
    log.info("All checks passed on %s", folder)
    return 0
