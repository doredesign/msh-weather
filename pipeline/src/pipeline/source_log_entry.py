"""One refresh's entry in the source log, built from the run's own files (plan 13, stage A).

The shape is in source_log_settings.py. Every number is copied as the
forecast wrote it: nothing is worked out here, so the scores read what the
page's own math said. Pure.
"""

import datetime as dt
from collections.abc import Callable
from dataclasses import dataclass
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
)
from pipeline.mountain import Mountain
from pipeline.settings import FORECAST_FILE
from pipeline.source_log_settings import (
    CANDIDATES_FILE,
    ENTRY_MONTH_FORMAT,
    ENTRY_STAMP_FORMAT,
    ENTRY_SUFFIX,
    MIDDLE_NUMBERS,
    ROW_COLUMNS,
    ROWS_FILE,
    CandidateField,
    EntryField,
    ForecastField,
    NumberField,
    PlaceKind,
    RowsField,
    SeriesField,
)


@dataclass(frozen=True)
class Extras:
    """What a refresh adds beside its forecast: both may be missing."""

    candidates: object | None  # candidates.json, as read
    flights: tuple[JsonObject, ...]


def optional[T](value: object, narrow: Callable[[object, str], T], where: str) -> T | None:
    return None if value is None else narrow(value, where)


def source_numbers(value: object, where: str) -> JsonObject:
    """One source's numbers for a day or period: each field it gave, checked."""
    given = as_object(value, where)
    numbers: JsonObject = {}
    for name in NumberField:
        if name not in given:
            continue
        narrow = as_str if name == NumberField.WIND_DIR else as_number
        numbers[name] = optional(given[name], narrow, f"{where}.{name}")
    return numbers


def middle_numbers(block: JsonObject, where: str) -> JsonObject:
    """The middle forecast of a day or period: the `mid` of each combined number."""
    numbers: JsonObject = {}
    for name, key in MIDDLE_NUMBERS.items():
        combined = optional(field(block, key, where), as_object, f"{where}.{key}")
        numbers[name] = (
            None
            if combined is None
            else as_number(field(combined, ForecastField.MID, where), f"{where}.{key}.mid")
        )
    numbers[NumberField.WIND_DIR] = optional(
        field(block, ForecastField.WIND_DIR, where), as_str, f"{where}.wind_dir"
    )
    return numbers


def period_entry(period: object, where: str) -> JsonObject:
    """A station's or sno-park's day, or a level's day or night period."""
    block = as_object(period, where)
    models = as_object(field(block, ForecastField.MODELS, where), f"{where}.models")
    times = {
        ours: as_str(field(block, theirs, where), f"{where}.{theirs}")
        for ours, theirs in (
            (EntryField.DATE, ForecastField.DATE),
            (EntryField.PERIOD, ForecastField.PERIOD),
            (EntryField.START, ForecastField.START),
            (EntryField.END, ForecastField.END),
        )
    }
    return {
        **times,
        EntryField.MIDDLE: middle_numbers(block, where),
        EntryField.SOURCES: {
            source: source_numbers(numbers, f"{where}.models.{source}")
            for source, numbers in models.items()
        },
    }


def rows_block(value: object, where: str) -> JsonObject:
    """One source's steps at a place, every column as long as `hours`."""
    block = as_object(value, where)
    hours = [
        as_int(hour, f"{where}.hours")
        for hour in as_list(field(block, RowsField.HOURS, where), f"{where}.hours")
    ]
    checked: JsonObject = {
        RowsField.START_UTC: as_str(field(block, RowsField.START_UTC, where), f"{where}.start_utc"),
        RowsField.HOURS: hours,
    }
    for column in ROW_COLUMNS:
        values = as_list(field(block, column, where), f"{where}.{column}")
        if len(values) != len(hours):
            raise ShapeError(f"{where}.{column}: {len(values)} values for {len(hours)} hours")
        checked[column] = [optional(value, as_number, f"{where}.{column}") for value in values]
    return checked


def place_entry(
    kind: PlaceKind, forecast_place: object, rows_place: object, key: str
) -> JsonObject:
    where = f"{FORECAST_FILE} {key}"
    place = as_object(forecast_place, where)
    days = as_list(field(place, ForecastField.DAYS, where), f"{where}.days")
    rows_where = f"{ROWS_FILE} places.{key}"
    sources = as_object(
        field(as_object(rows_place, rows_where), RowsField.SOURCES, rows_where),
        f"{rows_where}.sources",
    )
    return {
        EntryField.KIND: kind,
        EntryField.ELEV_FT: as_number(
            field(place, ForecastField.ELEV_FT, where), f"{where}.elev_ft"
        ),
        EntryField.DAYS: [
            period_entry(day, f"{where}.days[{index}]") for index, day in enumerate(days)
        ],
        EntryField.ROWS: {
            source: rows_block(block, f"{rows_where}.sources.{source}")
            for source, block in sources.items()
        },
    }


def number_list(value: object, where: str) -> list[float | None]:
    return [optional(item, as_number, where) for item in as_list(value, where)]


def series_columns(block: JsonObject, where: str) -> JsonObject:
    return {name: number_list(field(block, name, where), f"{where}.{name}") for name in SeriesField}


def series_entry(series: object, where: str) -> JsonObject:
    block = as_object(series, where)
    models = as_object(field(block, ForecastField.MODELS, where), f"{where}.models")
    middle: JsonObject = {}
    for name in SeriesField:
        combined = as_object(field(block, name, where), f"{where}.{name}")
        middle[name] = number_list(field(combined, ForecastField.MID, where), f"{where}.{name}.mid")
    return {
        EntryField.TIMES: [
            as_str(time, f"{where}.times")
            for time in as_list(field(block, ForecastField.TIMES, where), f"{where}.times")
        ],
        EntryField.MIDDLE: middle,
        EntryField.SOURCES: {
            source: series_columns(
                as_object(columns, f"{where}.models.{source}"), f"{where}.models.{source}"
            )
            for source, columns in models.items()
        },
    }


def level_entries(forecast: JsonObject) -> JsonObject:
    where = f"{FORECAST_FILE} mountain.levels"
    mountain = as_object(field(forecast, ForecastField.MOUNTAIN, FORECAST_FILE), where)
    levels: JsonObject = {}
    for index, item in enumerate(as_list(field(mountain, ForecastField.LEVELS, where), where)):
        here = f"{where}[{index}]"
        level = as_object(item, here)
        periods = as_list(field(level, ForecastField.PERIODS, here), f"{here}.periods")
        levels[as_str(field(level, ForecastField.ID, here), f"{here}.id")] = {
            EntryField.ELEV_FT: as_number(
                field(level, ForecastField.ELEV_FT, here), f"{here}.elev_ft"
            ),
            EntryField.PERIODS: [
                period_entry(period, f"{here}.periods[{at}]") for at, period in enumerate(periods)
            ],
            EntryField.SERIES: series_entry(
                field(level, ForecastField.SERIES, here), f"{here}.series"
            ),
        }
    return levels


def place_entries(forecast: JsonObject, rows: JsonObject, mountain: Mountain) -> JsonObject:
    """Every station and sno-park the forecast covered this run; one it left out is left out."""
    rows_places = as_object(field(rows, RowsField.PLACES, ROWS_FILE), f"{ROWS_FILE} places")
    stations = as_object(
        field(forecast, ForecastField.STATIONS, FORECAST_FILE), f"{FORECAST_FILE} stations"
    )
    parks = as_object(field(forecast, ForecastField.PARKS, FORECAST_FILE), f"{FORECAST_FILE} parks")
    wanted = [(PlaceKind.STATION, station.key, stations) for station in mountain.stations]
    wanted += [(PlaceKind.SNO_PARK, park.key, parks) for park in mountain.parks]
    return {
        key: place_entry(kind, covered[key], field(rows_places, key, f"{ROWS_FILE} places"), key)
        for kind, key, covered in wanted
        if key in covered
    }


def candidate_sets(candidates: object) -> JsonObject:
    """The sets of candidates.json, each an object; the step that makes them checks the numbers."""
    where = CANDIDATES_FILE
    sets = as_object(field(as_object(candidates, where), CandidateField.SETS, where), where)
    return {name: as_object(block, f"{where} sets.{name}") for name, block in sets.items()}


def log_entry(forecast: object, rows: object, mountain: Mountain, extras: Extras) -> JsonObject:
    """One refresh's entry; raises ShapeError naming the file and the field."""
    root = as_object(forecast, FORECAST_FILE)
    rows_root = as_object(rows, ROWS_FILE)
    refresh = as_str(
        field(root, ForecastField.GENERATED_UTC, FORECAST_FILE), f"{FORECAST_FILE} generated_utc"
    )
    rows_stamp = as_str(
        field(rows_root, RowsField.GENERATED_UTC, ROWS_FILE), f"{ROWS_FILE} generated_utc"
    )
    if rows_stamp != refresh:
        raise ShapeError(
            f"{ROWS_FILE} is from the forecast of {rows_stamp}, not this one of {refresh}"
        )
    runs = as_object(field(root, ForecastField.RUNS, FORECAST_FILE), f"{FORECAST_FILE} runs")
    entry: JsonObject = {
        EntryField.REFRESH_UTC: refresh,
        EntryField.MOUNTAIN: mountain.id,
        EntryField.RUNS: {
            source: optional(run, as_str, f"{FORECAST_FILE} runs.{source}")
            for source, run in runs.items()
        },
        EntryField.PLACES: place_entries(root, rows_root, mountain),
        EntryField.LEVELS: level_entries(root),
    }
    if extras.candidates is not None:
        entry[EntryField.CANDIDATES] = candidate_sets(extras.candidates)
    entry[EntryField.FLIGHTS] = list(extras.flights)
    return entry


def entry_path(folder: Path, refresh_utc: str) -> Path:
    """Where a refresh's entry lives: <folder>/<YYYY-MM>/<its time in UTC>.json."""
    try:
        refresh = dt.datetime.fromisoformat(refresh_utc)
    except ValueError as error:
        raise ShapeError(f"refresh_utc {refresh_utc!r} is not a time ({error})") from error
    if refresh.tzinfo is None:
        raise ShapeError(f"refresh_utc {refresh_utc!r} has no time zone")
    in_utc = refresh.astimezone(dt.UTC)
    name = in_utc.strftime(ENTRY_STAMP_FORMAT) + ENTRY_SUFFIX
    return folder / in_utc.strftime(ENTRY_MONTH_FORMAT) / name
