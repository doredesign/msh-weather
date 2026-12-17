"""The scorecard's readings and estimate log, narrowed into typed values (plan 10).

The actuals are this refresh's own readings, never refetched: data.json's
station series are the season's daily readings (each the depth at midnight at
the end of its date; Q-0021) fetched from NRCS
AWDB on this very refresh (so NRCS's corrections are in), and its sno-park
series are the formula over those readings for each date. The last point of
each series is today's latest hourly reading, not a midnight one, so only
dates before the refresh's Pacific date are kept. Pure: parsed JSON in.
"""

import datetime as dt
from collections.abc import Mapping
from dataclasses import dataclass
from enum import StrEnum

from pipeline.estimate_log import dated_rows, formula_stations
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
from pipeline.report_settings import BasisField, Way
from pipeline.score_settings import STATION_SPIKE_IN
from pipeline.settings import DATA_FILE, ESTIMATE_LOG_FILE, PACIFIC, DataField, LogField


class Missing(StrEnum):
    """Why a series has no value on a date."""

    NOT_DUE = "not_due"  # the date's reading is not in yet
    NOT_THIS_SEASON = "not_this_season"  # before this season's series starts
    NO_VALUE = "no_value"  # in the season, but nothing that day: a gap


@dataclass(frozen=True)
class DailySeries:
    """One series of daily values from this refresh, glitches kept but marked."""

    values: Mapping[dt.date, float]  # every date before `until`
    glitches: frozenset[dt.date]
    start: dt.date | None  # the season series' first date; None when it is empty
    until: dt.date  # the refresh's Pacific date

    def value_at(self, day: dt.date) -> float | Missing:
        if day >= self.until:
            return Missing.NOT_DUE
        if self.start is None or day < self.start:
            return Missing.NOT_THIS_SEASON
        value = self.values.get(day)
        return Missing.NO_VALUE if value is None else value

    def clean_at(self, day: dt.date) -> float | None:
        """The value on `day` if there is one and it is not a glitch."""
        return None if day in self.glitches else self.values.get(day)


@dataclass(frozen=True)
class Readings:
    refresh_utc: str
    today: dt.date
    stations: Mapping[str, DailySeries]
    parks: Mapping[str, DailySeries]  # glitches: dates a formula station glitched
    depths_by_date: Mapping[dt.date, Mapping[str, float]]  # every station's reading


@dataclass(frozen=True)
class ParkRow:
    """One day of a sno-park's logged projection: depth at the end of `date`."""

    date: dt.date
    depth: float
    tmean_f: float  # the NWS gridpoint mean temperature the projection ran on


@dataclass(frozen=True)
class ParkLog:
    method: str
    way: Way
    projection: tuple[ParkRow, ...]


@dataclass(frozen=True)
class LogEntry:
    refresh_utc: str
    utc_date: dt.date
    today: dt.date  # the refresh's Pacific date
    parks: Mapping[str, ParkLog]  # the sno-parks that had an estimate
    stations: Mapping[str, tuple[tuple[dt.date, float], ...]]  # each station's projection


def parse_date(text: str, where: str) -> dt.date:
    try:
        return dt.date.fromisoformat(text)
    except ValueError as error:
        raise ShapeError(f"{where}: {text!r} is not a date") from error


def refresh_dates(utc_text: str, where: str) -> tuple[dt.date, dt.date]:
    """A refresh's UTC date and its Pacific date, from its UTC time."""
    try:
        moment = dt.datetime.fromisoformat(utc_text)
    except ValueError as error:
        raise ShapeError(f"{where}: {utc_text!r} is not a time") from error
    if moment.tzinfo is None:
        raise ShapeError(f"{where}: {utc_text!r} has no time zone")
    return moment.astimezone(dt.UTC).date(), moment.astimezone(PACIFIC).date()


def glitch_dates(values: Mapping[dt.date, float]) -> frozenset[dt.date]:
    """Dates whose reading sits more than STATION_SPIKE_IN beyond both neighbors, the same way."""
    one_day = dt.timedelta(days=1)
    glitches: set[dt.date] = set()
    for day, value in values.items():
        before, after = values.get(day - one_day), values.get(day + one_day)
        if before is None or after is None:
            continue
        up = min(value - before, value - after)
        down = min(before - value, after - value)
        if max(up, down) > STATION_SPIKE_IN:
            glitches.add(day)
    return frozenset(glitches)


def _daily(container: JsonObject, key: str, until: dt.date, where: str) -> DailySeries:
    here = f"{where}.{key}"
    holder = as_object(field(container, key, where), here)
    rows = dated_rows(field(holder, DataField.SERIES, here), 1, f"{here}.series")
    dated = [(parse_date(date, f"{here}.series"), value) for date, (value,) in rows]
    values = {day: value for day, value in dated if day < until}
    start = min((day for day, _ in dated), default=None)
    return DailySeries(values, glitch_dates(values), start, until)


def read_readings(data: object, mountain: Mountain) -> Readings:
    """The fresh station readings and formula series from this refresh's data.json."""
    root = as_object(data, DATA_FILE)
    refresh_utc = as_str(field(root, DataField.GENERATED_UTC, DATA_FILE), f"{DATA_FILE} time")
    _, today = refresh_dates(refresh_utc, f"{DATA_FILE} generated_utc")
    data_stations = as_object(field(root, DataField.STATIONS, DATA_FILE), f"{DATA_FILE} stations")
    data_parks = as_object(field(root, DataField.PARKS, DATA_FILE), f"{DATA_FILE} parks")
    stations = {
        s.key: _daily(data_stations, s.key, today, f"{DATA_FILE} stations")
        for s in mountain.stations
    }
    parks: dict[str, DailySeries] = {}
    for park in mountain.parks:
        series = _daily(data_parks, park.key, today, f"{DATA_FILE} parks")
        glitched = {day for key in formula_stations(park) for day in stations[key].glitches}
        parks[park.key] = DailySeries(
            series.values, frozenset(glitched & set(series.values)), series.start, today
        )
    depths_by_date: dict[dt.date, dict[str, float]] = {}
    for key, series in stations.items():
        for day, value in series.values.items():
            depths_by_date.setdefault(day, {})[key] = value
    return Readings(refresh_utc, today, stations, parks, depths_by_date)


def _park_log(value: object, where: str) -> ParkLog | None:
    """A sno-park's logged projection; None when it had no estimate, so nothing to score."""
    park = as_object(value, where)
    method_value = field(park, LogField.METHOD, where)
    way = Way.FORMULA  # before plan 09's basis, the page always showed the formula
    if LogField.BASIS in park:
        basis = as_object(park[LogField.BASIS], f"{where}.basis")
        way_text = as_str(field(basis, BasisField.WAY, where), f"{where}.basis.way")
        if way_text not in set(Way):
            raise ShapeError(f"{where}.basis.way: {way_text!r} is not one of {list(Way)}")
        way = Way(way_text)
    rows: list[ParkRow] = []
    for index, item in enumerate(as_list(field(park, LogField.PROJECTION, where), where)):
        here = f"{where}.projection[{index}]"
        row = as_object(item, here)
        rows.append(
            ParkRow(
                parse_date(as_str(field(row, LogField.DATE, here), here), here),
                as_number(field(row, LogField.DEPTH, here), f"{here}.depth"),
                as_number(field(row, LogField.TMEAN_F, here), f"{here}.tmean_f"),
            )
        )
    if method_value is None:
        if rows:
            raise ShapeError(f"{where}: a projection with no estimate method")
        return None
    return ParkLog(as_str(method_value, f"{where}.method"), way, tuple(rows))


def _station_projection(value: object, where: str) -> tuple[tuple[dt.date, float], ...]:
    station = as_object(value, where)
    rows = dated_rows(field(station, LogField.PROJECTION, where), 1, f"{where}.projection")
    return tuple((parse_date(date, f"{where}.projection"), depth) for date, (depth,) in rows)


def _entry(value: object, mountain: Mountain, where: str) -> LogEntry:
    entry = as_object(value, where)
    refresh_utc = as_str(field(entry, LogField.REFRESH_UTC, where), f"{where}.refresh_utc")
    parks = as_object(field(entry, LogField.PARKS, where), f"{where}.parks")
    stations = as_object(field(entry, LogField.STATIONS, where), f"{where}.stations")
    utc_date, today = refresh_dates(refresh_utc, f"{where}.refresh_utc")
    logged = {
        p.key: _park_log(parks[p.key], f"{where}.parks.{p.key}")
        for p in mountain.parks
        if p.key in parks
    }
    return LogEntry(
        refresh_utc,
        utc_date,
        today,
        {key: park for key, park in logged.items() if park is not None},
        {
            s.key: _station_projection(stations[s.key], f"{where}.stations.{s.key}")
            for s in mountain.stations
            if s.key in stations
        },
    )


def read_entries(estimate_log: object, mountain: Mountain) -> tuple[LogEntry, ...]:
    """Every refresh in the estimate log, in refresh order."""
    root = as_object(estimate_log, ESTIMATE_LOG_FILE)
    items = as_list(field(root, LogField.ENTRIES, ESTIMATE_LOG_FILE), ESTIMATE_LOG_FILE)
    entries = [
        _entry(item, mountain, f"{ESTIMATE_LOG_FILE} entries[{index}]")
        for index, item in enumerate(items)
    ]
    return tuple(sorted(entries, key=lambda entry: entry.refresh_utc))
