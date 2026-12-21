"""SNOTEL station readings from NRCS AWDB, one request a call (plan 14, decision 3).

    days = fetch_station_readings(fetch, mountain.stations, [Element.DEPTH], Days(first, last))
    days.values["jl"]["SNWD"][i]    June Lake's depth on days.times[i], or None

    hours = fetch_station_readings(fetch, stations, ["TOBS", "PREC"], Hours(begin, end))
    hours.values["sw"]["TOBS"][i]   Swift Creek's temperature at hours.times[i] (UTC), or None

The one fetch of station readings for every step that needs them: the stations
part (stations_part.py) and plan 13's scoring, each with its own stations,
elements and window. The network comes in as `fetch`; nothing here reads the
clock.

What comes back holds every station and element asked for, each with one value
for every day or hour of the window. None means exactly "the station sent no
value for that day or hour"; a value is never dropped, filled or smoothed, so a
spike or a plainly wrong reading comes back as NRCS sent it (provisional and
unchecked). A station or element missing from the answer is all None, with a
warning in the log.

What a time means (recorded, not assumed):
  - HOURLY: AWDB gives the station's local standard time with no offset
    (Pacific Standard Time, UTC-8, all year for these stations). `times` holds
    the same hours in UTC.
  - DAILY depth, water and precipitation total (SNWD, WTEQ, PREC) dated d are
    the reading at the END of day d: equal to the hourly reading at 00:00
    standard time on d + 1. Checked 2026-12-20 against June Lake and Swift
    Creek, Dec 15 to 19, and it matches Q-0021; tests/test_station_readings.py
    holds it on the saved answers.
  - DAILY TMAX and TMIN dated d are that day's high and low.
"""

import datetime as dt
import logging
import math
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from typing import Protocol, overload
from urllib.parse import quote, urlencode

from pipeline.json_shape import (
    JsonObject,
    ShapeError,
    as_list,
    as_number,
    as_object,
    as_str,
    field,
    parse_json,
)
from pipeline.station_settings import (
    AWDB_DATA_URL,
    AWDB_DAY_FORMAT,
    AWDB_HOUR_FORMAT,
    AWDB_RETRY_WAIT_S,
    AWDB_STANDARD_TIME,
    AWDB_TRIES,
    AwdbField,
    AwdbParam,
    Duration,
)
from pipeline.web import SourceError

log = logging.getLogger("stations")

ONE_DAY = dt.timedelta(days=1)
ONE_HOUR = dt.timedelta(hours=1)
# AWDB's triplets and lists keep their colons and commas in the query.
QUERY_SAFE = ":,"

type Fetch = Callable[[str], bytes]
type Sleep = Callable[[float], None]
# One value for each time of the window; None where the station sent none.
type Values = tuple[float | None, ...]


class StationRef(Protocol):
    """What the fetch needs to know of a station: mountain.Station and ContextStation fit."""

    @property
    def key(self) -> str: ...
    @property
    def triplet(self) -> str: ...


@dataclass(frozen=True)
class Days:
    """A DAILY window: every calendar day from `first` through `last`."""

    first: dt.date
    last: dt.date


@dataclass(frozen=True)
class Hours:
    """An HOURLY window: every hour from `first`'s through `last`'s.

    Both are moments with a time zone, any zone; each is cut down to its hour.
    """

    first: dt.datetime
    last: dt.datetime


@dataclass(frozen=True)
class Readings[Time]:
    """What the stations sent over one window.

    `times` is every day of a Days window (dates), or every hour of an Hours
    window (moments in UTC), in order. `values[station key][element code]` has
    one entry for each of them.
    """

    duration: Duration
    times: tuple[Time, ...]
    values: dict[str, dict[str, Values]]


@dataclass(frozen=True)
class _Grid[Time]:
    """A window's times, and AWDB's own text for each."""

    duration: Duration
    times: tuple[Time, ...]
    labels: tuple[str, ...]


def _day_grid(window: Days) -> _Grid[dt.date]:
    count = (window.last - window.first).days + 1
    if count < 1:
        raise ValueError(f"Asking NRCS AWDB for daily readings: {window} ends before it begins")
    days = tuple(window.first + index * ONE_DAY for index in range(count))
    return _Grid(Duration.DAILY, days, tuple(day.strftime(AWDB_DAY_FORMAT) for day in days))


def _standard_hour(moment: dt.datetime, window: Hours) -> dt.datetime:
    if moment.tzinfo is None:
        raise ValueError(f"Asking NRCS AWDB for hourly readings: {window} has no time zone")
    return moment.astimezone(AWDB_STANDARD_TIME).replace(minute=0, second=0, microsecond=0)


def _hour_grid(window: Hours) -> _Grid[dt.datetime]:
    first, last = _standard_hour(window.first, window), _standard_hour(window.last, window)
    count = (last - first) // ONE_HOUR + 1
    if count < 1:
        raise ValueError(f"Asking NRCS AWDB for hourly readings: {window} ends before it begins")
    hours = tuple(first + index * ONE_HOUR for index in range(count))
    return _Grid(
        Duration.HOURLY,
        tuple(hour.astimezone(dt.UTC) for hour in hours),
        tuple(hour.strftime(AWDB_HOUR_FORMAT) for hour in hours),
    )


def _keys_by_triplet(stations: Sequence[StationRef]) -> dict[str, str]:
    keys = {station.triplet: station.key for station in stations}
    if not keys or len(keys) < len(stations) or len(set(keys.values())) < len(keys):
        named = [(station.key, station.triplet) for station in stations]
        raise ValueError(f"Asking NRCS AWDB for readings: no stations, or one twice, in {named}")
    return keys


def _element_codes(elements: Sequence[str]) -> tuple[str, ...]:
    codes = tuple(str(element) for element in elements)
    if not codes or len(set(codes)) < len(codes):
        raise ValueError(f"Asking NRCS AWDB for readings: no elements, or one twice, in {codes}")
    return codes


def readings_url[Time](triplets: Sequence[str], codes: Sequence[str], grid: _Grid[Time]) -> str:
    query = urlencode(
        {
            AwdbParam.STATION_TRIPLETS: ",".join(triplets),
            AwdbParam.ELEMENTS: ",".join(codes),
            AwdbParam.DURATION: grid.duration,
            AwdbParam.BEGIN_DATE: grid.labels[0],
            AwdbParam.END_DATE: grid.labels[-1],
        },
        quote_via=quote,
        safe=QUERY_SAFE,
    )
    return f"{AWDB_DATA_URL}?{query}"


def _finite(value: object, where: str) -> float:
    """A reading as a number; NaN and Infinity, which Python's JSON reader lets through, fail."""
    number = as_number(value, where)
    if not math.isfinite(number):
        raise ShapeError(f"{where}: expected a number, got {number!r}")
    return number


def _values(rows: list[object], slots: dict[str, int], where: str) -> Values:
    """One element's values on the window's grid; a time off the grid, or given twice, fails."""
    values: list[float | None] = [None] * len(slots)
    filled: set[str] = set()
    for item in rows:
        row = as_object(item, where)
        label = as_str(field(row, AwdbField.DATE, where), f"{where} {AwdbField.DATE}")
        if label not in slots or label in filled:
            problem = "is twice in the answer" if label in filled else "is not in the window asked"
            raise ShapeError(f"{where}: the reading at {label!r} {problem}")
        filled.add(label)
        value = row.get(AwdbField.VALUE)
        values[slots[label]] = None if value is None else _finite(value, f"{where} at {label}")
    return tuple(values)


def _station_values(
    station: JsonObject, codes: Sequence[str], slots: dict[str, int], where: str
) -> dict[str, Values]:
    """Each element the answer holds for one station; AWDB leaves out one with no values."""
    found: dict[str, Values] = {}
    for item in as_list(station.get(AwdbField.DATA, []), f"{where} {AwdbField.DATA}"):
        block = as_object(item, where)
        element = as_object(field(block, AwdbField.STATION_ELEMENT, where), where)
        code = as_str(field(element, AwdbField.ELEMENT_CODE, where), where)
        if code not in codes or code in found:
            problem = "is twice in the answer" if code in found else "was not asked for"
            raise ShapeError(f"{where}: the element {code!r} {problem}")
        rows = as_list(block.get(AwdbField.VALUES, []), f"{where} {code}")
        found[code] = _values(rows, slots, f"{where} {code}")
    return found


def _read[Time](
    fetch: Fetch, stations: Sequence[StationRef], elements: Sequence[str], grid: _Grid[Time]
) -> Readings[Time]:
    keys = _keys_by_triplet(stations)
    codes = _element_codes(elements)
    url = readings_url(tuple(keys), codes, grid)
    where = f"NRCS AWDB's {grid.duration} answer ({url})"
    answer = as_list(parse_json(fetch(url), where), where)
    slots = {label: index for index, label in enumerate(grid.labels)}
    none_sent: Values = (None,) * len(grid.times)
    values: dict[str, dict[str, Values]] = {
        key: dict.fromkeys(codes, none_sent) for key in keys.values()
    }
    answered: set[str] = set()
    for item in answer:
        station = as_object(item, where)
        triplet = as_str(field(station, AwdbField.STATION_TRIPLET, where), where)
        if triplet not in keys or triplet in answered:
            problem = "is twice in the answer" if triplet in answered else "was not asked for"
            raise ShapeError(f"{where}: the station {triplet!r} {problem}")
        answered.add(triplet)
        values[keys[triplet]].update(
            _station_values(station, codes, slots, f"{where}, station {triplet}")
        )
    for triplet in sorted(keys.keys() - answered):
        log.warning("No readings for %s (%s) in %s", keys[triplet], triplet, where)
    return Readings(grid.duration, grid.times, values)


@overload
def fetch_station_readings(
    fetch: Fetch, stations: Sequence[StationRef], elements: Sequence[str], window: Days
) -> Readings[dt.date]: ...
@overload
def fetch_station_readings(
    fetch: Fetch, stations: Sequence[StationRef], elements: Sequence[str], window: Hours
) -> Readings[dt.datetime]: ...
def fetch_station_readings(
    fetch: Fetch, stations: Sequence[StationRef], elements: Sequence[str], window: Days | Hours
) -> Readings[dt.date] | Readings[dt.datetime]:
    """One request to NRCS AWDB's data endpoint: `elements` at `stations` over `window`.

    The window's type is the duration: Days asks for DAILY values, Hours for
    HOURLY. `elements` are AWDB element codes (station_settings.Element, or any
    other code as text). Raises what `fetch` raises (web.SourceError for
    web.fetch_bytes), ShapeError for an answer that is not AWDB's shape or
    holds a station, element or time that was not asked for, and ValueError
    for a window, station list or element list that cannot be asked.
    """
    if isinstance(window, Days):
        return _read(fetch, stations, elements, _day_grid(window))
    return _read(fetch, stations, elements, _hour_grid(window))


def with_retries(
    fetch: Fetch, sleep: Sleep, tries: int = AWDB_TRIES, wait_s: float = AWDB_RETRY_WAIT_S
) -> Fetch:
    """`fetch`, asked again after a wait when it fails, `tries` times in all.

    AWDB answers 403 or 502 now and then and is fine a moment later.
    """

    def fetch_again(url: str) -> bytes:
        for attempt in range(1, tries):
            try:
                return fetch(url)
            except SourceError as error:
                log.warning(
                    "Try %d of %d failed, waiting %.0f s: %s", attempt, tries, wait_s, error
                )
                sleep(wait_s)
        return fetch(url)

    return fetch_again
