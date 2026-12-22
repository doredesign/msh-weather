"""Sanity checks on a refresh's output before it is published (plan 01, step 5).

    msh-check OUT_DIR --log LOG --previous-log PREVIOUS
              [--estimate-log ELOG --previous-estimate-log EPREVIOUS] [--mountain ID]
        reads OUT_DIR/data.json and OUT_DIR/forecast.json, and compares the
        forecast log this run wrote (LOG) with the one it downloaded
        (PREVIOUS), and, when both are given, the estimate log this run wrote
        (ELOG) with the one it downloaded (EPREVIOUS)

Fails (exit 1) naming every check that did not pass:
  - every mountain level has at least two models in its chart series
  - forecast.json has the main sno-park's daily forecast (the first sno-park
    in the mountain's config: parks.marble.days for Mount St. Helens)
  - every sno-park's estimated depth series reaches today (Pacific time)
  - data.json has every SNOTEL station in the mountain's config
  - the forecast log holds no fewer issued forecasts than the one downloaded
    from R2 at the start of the run (plan 06). forecast.py starts an empty log
    when it cannot read one, and uploading that would erase the history.
  - the estimate log holds no fewer entries than the one downloaded (plan 09),
    so a log that was lost or cut short is never uploaded over the history.

With no data.json, msh-update made no estimate because NRCS could not be read
(ADR-0033): the two checks on it are skipped with a warning, and the rest of
the run is checked and published.

Warns, without failing, about each reported depth far from the formula on its
day (report_gap.py), so a misread page shows up in the run's log.

Checks each part under OUT_DIR/parts/ (the ones msh-parts split out, and the
station readings msh-stations wrote) against the data contract
(contract_check.py, plan 11): a part that does not fit is removed, so it is not
published and its last good copy stays live, with a ::warning:: line naming
each field and value. Fails when every part this run produced is held.

Holds the stations part to one rule its schema cannot say (check_station_lists,
plan 14): its lists are read by position, so every daily list must hold the
same days and every hourly list the same hours (stations_check.py).
"""

import argparse
import datetime as dt
import logging
from collections.abc import Callable
from pathlib import Path

from pipeline.contract_check import (
    MISSING,
    WHOLE_PART,
    Mismatch,
    PartRule,
    check_and_hold_parts,
)
from pipeline.json_shape import ShapeError, as_list, as_object, as_str, field, read_json
from pipeline.mountain import Mountain
from pipeline.mountain_read import config_path, read_mountain
from pipeline.parts_settings import PartId
from pipeline.report_gap import report_gap_warnings
from pipeline.settings import (
    DATA_FILE,
    DEFAULT_MOUNTAIN,
    ESTIMATE_LOG_FILE,
    FORECAST_FILE,
    FORECAST_LOG_FILE,
    MIN_MODELS_PER_LEVEL,
    PACIFIC,
    DataField,
    LogField,
)
from pipeline.stations_check import rule_problems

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
    for key in (park.key for park in mountain.parks):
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


def check_estimate_log_kept(previous_log: object, estimate_log: object) -> list[str]:
    where = ESTIMATE_LOG_FILE
    try:
        before = as_list(field(as_object(previous_log, where), LogField.ENTRIES, where), where)
        after = as_list(field(as_object(estimate_log, where), LogField.ENTRIES, where), where)
    except ShapeError as error:
        return [str(error)]
    if len(after) >= len(before):
        return []
    return [f"{where}: {len(after)} entries, fewer than the {len(before)} downloaded at the start"]


def check_station_lists(part: object) -> tuple[Mismatch, ...]:
    """The stations part's lists line up: the same days in every daily list, the same hours
    in every hourly one (stations_check.py). A break holds the part, as a contract mismatch does."""
    try:
        problems = rule_problems(part)
    except ValueError as error:  # a ShapeError, or a time that is not one
        return (Mismatch(WHOLE_PART, MISSING, f"its lists could not be checked: {error}"),)
    return tuple(Mismatch(p.path, p.found, p.problem) for p in problems)


# The rules no schema can say, by part; contract_check applies each to a part
# that fits its schema.
PART_RULES: dict[PartId, PartRule] = {PartId.STATIONS: check_station_lists}


def find_problems(data: object, forecast: object, today: dt.date, mountain: Mountain) -> list[str]:
    return [
        *forecast_problems(forecast, mountain),
        *run_checks(
            [
                lambda: check_park_series(data, today, mountain),
                lambda: check_stations(data, mountain),
            ]
        ),
    ]


def forecast_problems(forecast: object, mountain: Mountain) -> list[str]:
    return run_checks(
        [
            lambda: check_mountain_levels(forecast),
            lambda: check_main_park_days(forecast, mountain),
        ]
    )


def run_checks(checks: list[Callable[[], list[str]]]) -> list[str]:
    problems: list[str] = []
    for check in checks:
        try:
            problems.extend(check())
        except ShapeError as error:
            problems.append(str(error))
    return problems


def check_folder(folder: Path, today: dt.date, mountain: Mountain) -> list[str]:
    try:
        forecast = read_json(folder / FORECAST_FILE)
        if not (folder / DATA_FILE).exists():
            log.warning("No %s in %s: this run made no estimate", DATA_FILE, folder)
            return forecast_problems(forecast, mountain)
        data = read_json(folder / DATA_FILE)
    except (OSError, ShapeError) as error:
        return [f"Reading the refresh output in {folder}: {error}"]
    return find_problems(data, forecast, today, mountain)


def warn_report_gaps(folder: Path) -> None:
    """Log each reported depth far from the formula; a file check_folder could not read is
    already a failed check, so it is not reported twice."""
    try:
        warnings = report_gap_warnings(read_json(folder / DATA_FILE))
    except (OSError, ShapeError):
        return
    for warning in warnings:
        log.warning("Reported depth far from the formula: %s", warning)


def check_log_files(previous_path: Path, path: Path) -> list[str]:
    try:
        previous_log = read_json(previous_path)
        log = read_json(path)
    except (OSError, ShapeError) as error:
        return [f"Reading the forecast logs {previous_path} and {path}: {error}"]
    return check_log_kept(previous_log, log)


def check_estimate_log_files(previous_path: Path, path: Path) -> list[str]:
    try:
        previous_log = read_json(previous_path)
        estimate_log = read_json(path)
    except (OSError, ShapeError) as error:
        return [f"Reading the estimate logs {previous_path} and {path}: {error}"]
    return check_estimate_log_kept(previous_log, estimate_log)


def parse_args(argv: list[str] | None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(prog="msh-check", description=__doc__)
    _ = parser.add_argument("folder", type=Path, help="holds data.json and forecast.json")
    _ = parser.add_argument(
        "--log", type=Path, required=True, help="the forecast log this run wrote"
    )
    _ = parser.add_argument(
        "--previous-log", type=Path, required=True, help="the forecast log as downloaded"
    )
    _ = parser.add_argument("--estimate-log", type=Path, help="the estimate log this run wrote")
    _ = parser.add_argument(
        "--previous-estimate-log", type=Path, help="the estimate log as downloaded"
    )
    _ = parser.add_argument(
        "--mountain", default=DEFAULT_MOUNTAIN, help="the mountain's id, its config in mountains/"
    )
    args = parser.parse_args(argv)
    if (args.estimate_log is None) != (args.previous_estimate_log is None):  # pyright: ignore[reportAny]
        parser.error("--estimate-log and --previous-estimate-log go together: give both or neither")
    return args


def main(argv: list[str] | None = None) -> int:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    args = parse_args(argv)
    mountain = read_mountain(config_path(str(args.mountain)))  # pyright: ignore[reportAny]
    folder = Path(str(args.folder))  # pyright: ignore[reportAny]
    log_path = Path(str(args.log))  # pyright: ignore[reportAny]
    previous_path = Path(str(args.previous_log))  # pyright: ignore[reportAny]
    problems = check_folder(folder, dt.datetime.now(PACIFIC).date(), mountain)
    warn_report_gaps(folder)
    problems.extend(check_and_hold_parts(folder, rules=PART_RULES))
    problems.extend(check_log_files(previous_path, log_path))
    if args.estimate_log is not None:  # pyright: ignore[reportAny]
        estimate_path = Path(str(args.estimate_log))  # pyright: ignore[reportAny]
        previous_estimate_path = Path(str(args.previous_estimate_log))  # pyright: ignore[reportAny]
        problems.extend(check_estimate_log_files(previous_estimate_path, estimate_path))
    for problem in problems:
        log.error("Check failed: %s", problem)
    if problems:
        return 1
    log.info("All checks passed on %s", folder)
    return 0
