"""The source log's entries, narrowed to what the source scores read (plan 13, stage B).

One entry is one refresh: what every source, and the middle forecast, said for
seven days at each SNOTEL station and sno-park, the summit's freezing level
every three hours, and the Salem balloon's recent flights. The whole shape is
in source_log_settings.py. A source that did not cover a day is absent from
it and any number may be null; both are kept as missing, never as an error.
Pure: parsed JSON in.
"""

import datetime as dt
from collections.abc import Mapping
from dataclasses import dataclass

from pipeline.json_shape import (
    JsonObject,
    ShapeError,
    as_list,
    as_number,
    as_object,
    as_str,
    field,
)
from pipeline.mountain import Mountain
from pipeline.score_inputs import parse_date
from pipeline.settings import PACIFIC
from pipeline.source_log_settings import (
    MIDDLE,
    EntryField,
    FlightField,
    NumberField,
    PlaceKind,
    SeriesField,
)
from pipeline.source_score_settings import MAX_LEAD_DAY


@dataclass(frozen=True)
class DayNumbers:
    """One source's numbers for a day, each None when the source did not give it."""

    tmax_f: float | None
    tmin_f: float | None
    precip_in: float | None
    snow_share: float | None  # never given for the middle forecast


@dataclass(frozen=True)
class PlaceDay:
    """One forecast day at a station or sno-park: midnight to midnight, Pacific."""

    date: dt.date
    lead_day: int  # 1 for the day the refresh ran on
    start: dt.datetime
    end: dt.datetime
    numbers: Mapping[str, DayNumbers]  # by source, the middle forecast among them


@dataclass(frozen=True)
class FreezingSeries:
    """The summit level's freezing level in ft at each time, by source."""

    times: tuple[dt.datetime, ...]
    by_source: Mapping[str, tuple[float | None, ...]]


@dataclass(frozen=True)
class Flight:
    station: str
    time: dt.datetime
    levels_ft: tuple[float, ...]  # every crossing of freezing, lowest first


@dataclass(frozen=True)
class Entry:
    refresh_utc: str
    refresh: dt.datetime
    today: dt.date  # the refresh's Pacific date
    stations: Mapping[str, tuple[PlaceDay, ...]]  # the stations the forecast covered
    parks: Mapping[str, tuple[PlaceDay, ...]]
    freezing: FreezingSeries
    flights: tuple[Flight, ...]


def parse_time(text: str, where: str) -> dt.datetime:
    """An ISO time with a time zone, in UTC."""
    try:
        moment = dt.datetime.fromisoformat(text)
    except ValueError as error:
        raise ShapeError(f"{where}: {text!r} is not a time ({error})") from error
    if moment.tzinfo is None:
        raise ShapeError(f"{where}: {text!r} has no time zone")
    return moment.astimezone(dt.UTC)


def _time(container: JsonObject, name: str, where: str) -> dt.datetime:
    return parse_time(as_str(field(container, name, where), f"{where}.{name}"), f"{where}.{name}")


def _number(numbers: JsonObject, name: NumberField, where: str) -> float | None:
    value = numbers.get(name)
    return None if value is None else as_number(value, f"{where}.{name}")


def _numbers(value: object, where: str) -> DayNumbers:
    numbers = as_object(value, where)
    return DayNumbers(
        _number(numbers, NumberField.TMAX_F, where),
        _number(numbers, NumberField.TMIN_F, where),
        _number(numbers, NumberField.PRECIP_IN, where),
        _number(numbers, NumberField.SNOW_SHARE, where),
    )


def _day(value: object, today: dt.date, where: str) -> PlaceDay:
    day = as_object(value, where)
    date = parse_date(as_str(field(day, EntryField.DATE, where), f"{where}.date"), f"{where}.date")
    lead_day = (date - today).days + 1
    if not 1 <= lead_day <= MAX_LEAD_DAY:
        allowed = f"outside 1 to {MAX_LEAD_DAY}"
        raise ShapeError(
            f"{where}: {date} is lead day {lead_day} of a refresh on {today}, {allowed}"
        )
    start, end = _time(day, EntryField.START, where), _time(day, EntryField.END, where)
    if start.astimezone(PACIFIC).date() != date or end <= start:
        raise ShapeError(f"{where}: {start.isoformat()} to {end.isoformat()} is not the day {date}")
    sources = as_object(field(day, EntryField.SOURCES, where), f"{where}.sources")
    if MIDDLE in sources:
        raise ShapeError(f"{where}.sources: a source may not be named {MIDDLE!r}")
    numbers = {name: _numbers(given, f"{where}.sources.{name}") for name, given in sources.items()}
    numbers[MIDDLE] = _numbers(field(day, EntryField.MIDDLE, where), f"{where}.middle")
    return PlaceDay(date, lead_day, start, end, numbers)


def _place_days(value: object, kind: PlaceKind, today: dt.date, where: str) -> tuple[PlaceDay, ...]:
    """The days of one station or sno-park, which the entry must hold as that kind."""
    place = as_object(value, where)
    said = as_str(field(place, EntryField.KIND, where), f"{where}.kind")
    if said != kind:
        raise ShapeError(f"{where}.kind: {said!r}, but the mountain has it as a {kind}")
    days = as_list(field(place, EntryField.DAYS, where), f"{where}.days")
    return tuple(_day(day, today, f"{where}.days[{index}]") for index, day in enumerate(days))


def _column(block: object, count: int, where: str) -> tuple[float | None, ...]:
    series = as_object(block, where)
    here = f"{where}.{SeriesField.FRZ}"
    values = as_list(field(series, SeriesField.FRZ, where), here)
    if len(values) != count:
        raise ShapeError(f"{here}: {len(values)} values for {count} times")
    return tuple(None if value is None else as_number(value, here) for value in values)


def _freezing(levels: JsonObject, level_id: str, where: str) -> FreezingSeries:
    here = f"{where}.{level_id}.series"
    level = as_object(field(levels, level_id, where), f"{where}.{level_id}")
    series = as_object(field(level, EntryField.SERIES, here), here)
    times = tuple(
        parse_time(as_str(text, f"{here}.times"), f"{here}.times")
        for text in as_list(field(series, EntryField.TIMES, here), f"{here}.times")
    )
    sources = as_object(field(series, EntryField.SOURCES, here), f"{here}.sources")
    by_source = {
        name: _column(block, len(times), f"{here}.sources.{name}")
        for name, block in sources.items()
    }
    by_source[MIDDLE] = _column(
        field(series, EntryField.MIDDLE, here), len(times), f"{here}.middle"
    )
    return FreezingSeries(times, by_source)


def _flight(value: object, where: str) -> Flight:
    flight = as_object(value, where)
    here = f"{where}.{FlightField.FREEZING_LEVELS_FT}"
    levels = as_list(field(flight, FlightField.FREEZING_LEVELS_FT, where), here)
    return Flight(
        as_str(field(flight, FlightField.STATION, where), f"{where}.station"),
        _time(flight, FlightField.TIME_UTC, where),
        tuple(sorted(as_number(level, here) for level in levels)),
    )


def read_entry(value: object, mountain: Mountain, where: str) -> Entry:
    """One refresh's entry; raises ShapeError naming `where` and the field."""
    entry = as_object(value, where)
    logged_for = as_str(field(entry, EntryField.MOUNTAIN, where), f"{where}.mountain")
    if logged_for != mountain.id:
        raise ShapeError(f"{where}: an entry for {logged_for!r}, not for {mountain.id!r}")
    refresh_utc = as_str(field(entry, EntryField.REFRESH_UTC, where), f"{where}.refresh_utc")
    refresh = parse_time(refresh_utc, f"{where}.refresh_utc")
    today = refresh.astimezone(PACIFIC).date()
    places = as_object(field(entry, EntryField.PLACES, where), f"{where}.places")
    levels = as_object(field(entry, EntryField.LEVELS, where), f"{where}.levels")
    flights = as_list(field(entry, EntryField.FLIGHTS, where), f"{where}.flights")
    here = f"{where}.places"
    return Entry(
        refresh_utc,
        refresh,
        today,
        {
            station.key: _place_days(
                places[station.key], PlaceKind.STATION, today, f"{here}.{station.key}"
            )
            for station in mountain.stations
            if station.key in places
        },
        {
            park.key: _place_days(places[park.key], PlaceKind.SNO_PARK, today, f"{here}.{park.key}")
            for park in mountain.parks
            if park.key in places
        },
        # The summit is the first level of the mountain's forecast.
        _freezing(levels, mountain.levels[0].id, f"{where}.levels"),
        tuple(_flight(flight, f"{where}.flights[{index}]") for index, flight in enumerate(flights)),
    )
