"""The estimate log: every refresh's estimates, their inputs and projections (plan 09, stage A).

    msh-log DATA_JSON --log LOG [--mountain ID]
        reads this run's data.json and adds one entry to the estimate log
        (state/estimate_log.json), keyed by data.json's generated_utc

Each entry holds, for each sno-park, the stations its formulas name with
their latest depths and times, the estimate, its method, typical error and
verdict, the projection day by day with the NWS gridpoint forecast it ran on
(snow, precipitation and mean temperature) and the projection range, and the
basis once data.json carries one; and for each station its latest depth and
time and its projection. No season series: those live in the stations' own
records.

A rerun of the same refresh replaces its entry rather than adding a second,
and entries stay in refresh order. The log must exist (the workflow seeds an
empty one): a missing or unreadable log fails (exit 1) and is never started
over, since uploading a fresh log would erase the history in R2.
"""

import argparse
import json
import logging
from collections.abc import Callable
from pathlib import Path

from pipeline.json_shape import (
    JsonObject,
    ShapeError,
    as_int,
    as_list,
    as_number,
    as_object,
    as_str,
    field,
    read_json,
)
from pipeline.mountain import Mountain, Park
from pipeline.mountain_read import config_path, read_mountain
from pipeline.settings import DATA_FILE, DEFAULT_MOUNTAIN, ESTIMATE_LOG_FILE, DataField, LogField

log = logging.getLogger("estimate_log")

COMPACT = (",", ":")


class EstimateLogError(Exception):
    """The log could not be read, built or added to; it is left as it was."""


def optional[T](value: object, narrow: Callable[[object, str], T], where: str) -> T | None:
    return None if value is None else narrow(value, where)


def formula_stations(park: Park) -> tuple[str, ...]:
    """The stations named in a sno-park's estimate formulas, each once, in order."""
    keys = (
        term.station for part in park.estimate.parts for formula in part for term in formula.terms
    )
    return tuple(dict.fromkeys(keys))


def latest_reading(station: JsonObject, where: str) -> JsonObject:
    """A station's latest depth and time, both null when it has none."""
    latest = optional(field(station, DataField.LATEST, where), as_object, f"{where}.latest")
    if latest is None:
        return {LogField.DEPTH: None, LogField.TIME_UTC: None}
    return {
        LogField.DEPTH: as_number(field(latest, DataField.DEPTH, where), f"{where}.latest.depth"),
        LogField.TIME_UTC: as_str(
            field(latest, DataField.TIME_UTC, where), f"{where}.latest.time_utc"
        ),
    }


def dated_rows(value: object, width: int, where: str) -> list[tuple[str, list[float]]]:
    """Rows of [date, number, ...] with `width` numbers after the date."""
    rows: list[tuple[str, list[float]]] = []
    for index, item in enumerate(as_list(value, where)):
        row = as_list(item, f"{where}[{index}]")
        if len(row) != width + 1:
            raise ShapeError(f"{where}[{index}]: expected a date and {width} numbers, got {row}")
        date = as_str(row[0], f"{where}[{index}] date")
        rows.append((date, [as_number(cell, f"{where}[{index}]") for cell in row[1:]]))
    return rows


def forecast_days(park: JsonObject, where: str) -> dict[str, JsonObject]:
    """A sno-park's NWS gridpoint forecast days, by date."""
    forecast = as_object(field(park, DataField.FORECAST, where), f"{where}.forecast")
    days = as_list(field(forecast, DataField.DAYS, where), f"{where}.forecast.days")
    by_date: dict[str, JsonObject] = {}
    for index, item in enumerate(days):
        day = as_object(item, f"{where}.forecast.days[{index}]")
        by_date[as_str(field(day, DataField.DATE, where), f"{where}.forecast.days date")] = day
    return by_date


def projection_days(park: JsonObject, where: str) -> list[JsonObject]:
    """The projection joined, day by day, to its range and the forecast it ran on."""
    projection = dated_rows(field(park, DataField.PROJECTION, where), 1, f"{where}.projection")
    ranges = dict(
        dated_rows(field(park, DataField.PROJECTION_RANGE, where), 2, f"{where}.projection_range")
    )
    days = forecast_days(park, where)
    rows: list[JsonObject] = []
    for date, (depth,) in projection:
        day = days.get(date)
        if day is None:
            raise ShapeError(f"{where}.projection: {date} has no forecast day")
        low_high = ranges.get(date)
        here = f"{where}.forecast.days {date}"
        rows.append(
            {
                LogField.DATE: date,
                LogField.DEPTH: depth,
                LogField.LOW: None if low_high is None else low_high[0],
                LogField.HIGH: None if low_high is None else low_high[1],
                LogField.SNOW_IN: as_number(field(day, DataField.SNOW_IN, here), f"{here} snow_in"),
                LogField.PRECIP_IN: as_number(
                    field(day, DataField.PRECIP_IN, here), f"{here} precip_in"
                ),
                LogField.TMEAN_F: as_number(field(day, DataField.TMEAN_F, here), f"{here} tmean_f"),
            }
        )
    return rows


def park_entry(park: Park, data_park: JsonObject, data_stations: JsonObject) -> JsonObject:
    where = f"{DATA_FILE} parks.{park.key}"
    stations: JsonObject = {}
    for key in formula_stations(park):
        here = f"{DATA_FILE} stations.{key}"
        stations[key] = latest_reading(as_object(field(data_stations, key, here), here), here)
    entry: JsonObject = {
        LogField.NOW: optional(field(data_park, DataField.NOW, where), as_number, f"{where}.now"),
        LogField.ERR: optional(field(data_park, DataField.ERR, where), as_int, f"{where}.err"),
        LogField.METHOD: optional(
            field(data_park, DataField.METHOD, where), as_str, f"{where}.method"
        ),
        LogField.VERDICT: as_str(field(data_park, DataField.VERDICT, where), f"{where}.verdict"),
        LogField.STATIONS: stations,
        LogField.PROJECTION: projection_days(data_park, where),
    }
    if DataField.BASIS in data_park:
        entry[LogField.BASIS] = as_object(data_park[DataField.BASIS], f"{where}.basis")
    return entry


def station_entry(data_station: JsonObject, where: str) -> JsonObject:
    projection = dated_rows(
        field(data_station, DataField.PROJECTION, where), 1, f"{where}.projection"
    )
    ranges = dated_rows(
        field(data_station, DataField.PROJECTION_RANGE, where), 2, f"{where}.projection_range"
    )
    return {
        **latest_reading(data_station, where),
        LogField.PROJECTION: [[date, *values] for date, values in projection],
        LogField.PROJECTION_RANGE: [[date, *values] for date, values in ranges],
    }


def log_entry(data: object, mountain: Mountain) -> JsonObject:
    """One refresh's entry, built from its data.json."""
    root = as_object(data, DATA_FILE)
    refresh = as_str(field(root, DataField.GENERATED_UTC, DATA_FILE), f"{DATA_FILE} generated_utc")
    data_parks = as_object(field(root, DataField.PARKS, DATA_FILE), f"{DATA_FILE} parks")
    data_stations = as_object(field(root, DataField.STATIONS, DATA_FILE), f"{DATA_FILE} stations")
    parks: JsonObject = {}
    for park in mountain.parks:
        where = f"{DATA_FILE} parks.{park.key}"
        data_park = as_object(field(data_parks, park.key, where), where)
        parks[park.key] = park_entry(park, data_park, data_stations)
    stations: JsonObject = {}
    for station in mountain.stations:
        where = f"{DATA_FILE} stations.{station.key}"
        stations[station.key] = station_entry(
            as_object(field(data_stations, station.key, where), where), where
        )
    return {LogField.REFRESH_UTC: refresh, LogField.PARKS: parks, LogField.STATIONS: stations}


def entry_refresh(entry: JsonObject, where: str) -> str:
    return as_str(field(entry, LogField.REFRESH_UTC, where), f"{where} refresh_utc")


def add_entry(estimate_log: object, entry: JsonObject) -> JsonObject:
    """The log with `entry` added, or put in place of the entry of the same refresh."""
    where = ESTIMATE_LOG_FILE
    root = as_object(estimate_log, where)
    entries = [
        as_object(item, f"{where} entries[{index}]")
        for index, item in enumerate(as_list(field(root, LogField.ENTRIES, where), where))
    ]
    refresh = entry_refresh(entry, "the new entry")
    kept = [item for item in entries if entry_refresh(item, where) != refresh]
    merged = sorted([*kept, entry], key=lambda item: entry_refresh(item, where))
    return {**root, LogField.ENTRIES: merged}


def write_log(path: Path, estimate_log: JsonObject) -> None:
    """Write the log whole, then put it in place, so a failed write leaves the old one."""
    temporary = path.with_suffix(path.suffix + ".tmp")
    _ = temporary.write_text(
        json.dumps(estimate_log, separators=COMPACT, ensure_ascii=False), encoding="utf-8"
    )
    _ = temporary.replace(path)


def update_log(data_path: Path, log_path: Path, mountain: Mountain) -> str:
    """Add data_path's entry to the log at log_path; the refresh it logged."""
    try:
        data = read_json(data_path)
    except (OSError, ShapeError) as error:
        raise EstimateLogError(f"Reading this run's {data_path}: {error}") from error
    try:
        estimate_log = read_json(log_path)
    except (OSError, ShapeError) as error:
        raise EstimateLogError(f"Reading the estimate log {log_path}: {error}") from error
    try:
        entry = log_entry(data, mountain)
    except ShapeError as error:
        raise EstimateLogError(f"Building the log entry from {data_path}: {error}") from error
    try:
        updated = add_entry(estimate_log, entry)
    except ShapeError as error:
        raise EstimateLogError(f"Adding to the estimate log {log_path}: {error}") from error
    write_log(log_path, updated)
    return entry_refresh(entry, "the new entry")


def main(argv: list[str] | None = None) -> int:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    parser = argparse.ArgumentParser(prog="msh-log", description=__doc__)
    _ = parser.add_argument("data", type=Path, help="this run's data.json")
    _ = parser.add_argument(
        "--log", type=Path, required=True, help="the estimate log, as downloaded (must exist)"
    )
    _ = parser.add_argument(
        "--mountain", default=DEFAULT_MOUNTAIN, help="the mountain's id, its config in mountains/"
    )
    args = parser.parse_args(argv)
    mountain = read_mountain(config_path(str(args.mountain)))  # pyright: ignore[reportAny]
    data_path = Path(str(args.data))  # pyright: ignore[reportAny]
    log_path = Path(str(args.log))  # pyright: ignore[reportAny]
    try:
        refresh = update_log(data_path, log_path, mountain)
    except EstimateLogError as error:
        failure = str(error)
    else:
        log.info("Logged the estimates of the refresh at %s in %s", refresh, log_path)
        return 0
    log.error("Estimate log not written: %s", failure)
    return 1
