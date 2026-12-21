"""The NWS candidate set: each place's grid cell's temperature and dew point, hour by hour.

api.weather.gov gives a gridpoint's layers as values that each hold for a
stretch of hours ("2026-12-20T10:00:00+00:00/PT5H"). Each is spread over its
hours here, so the set reads like the others. The cell's own height is its
`elevation`, and the forecast's issue time its `updateTime`.

The set's hours count from the earliest hour any place has; its run time is
the newest `updateTime` among the cells (they are issued together).
"""

import datetime as dt
import re
from collections.abc import Sequence
from dataclasses import dataclass

from pipeline.candidate_places import Place
from pipeline.candidate_settings import (
    DECIMALS,
    NWS_CELSIUS,
    NWS_DURATION_PATTERN,
    NWS_GRIDPOINT_URL,
    NWS_LAYERS,
    NWS_METERS,
    NWS_VALID_TIME_SEPARATOR,
    NwsField,
)
from pipeline.candidate_web import Downloads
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
from pipeline.source_log_settings import CandidateField
from pipeline.web import SourceError

HOURS_PER_DAY = 24
SECONDS_PER_HOUR = 3600

type Hourly = dict[dt.datetime, float]


@dataclass(frozen=True)
class Gridpoint:
    """One grid cell's forecast: when it was issued, its height, and each layer by hour."""

    updated: dt.datetime
    elevation_m: float
    layers: dict[CandidateField, Hourly]

    def hours(self) -> list[dt.datetime]:
        return sorted({hour for layer in self.layers.values() for hour in layer})


def read_nws_set(places: Sequence[Place], downloads: Downloads) -> JsonObject:
    """The NWS set of candidates.json, from one fetch per grid cell."""
    cells: dict[str, Gridpoint] = {}
    for grid in dict.fromkeys(place.nws_grid for place in places):
        url = NWS_GRIDPOINT_URL.format(grid=grid)
        cells[grid] = parse_gridpoint(downloads.whole(url), url)
    every_hour = [hour for cell in cells.values() for hour in cell.hours()]
    if not every_hour:
        raise SourceError(
            f"Reading the NWS gridpoints {', '.join(cells)}: no temperature or dew point values"
        )
    start = min(every_hour)
    return {
        CandidateField.RUN_UTC: max(cell.updated for cell in cells.values()).isoformat(),
        CandidateField.START_UTC: start.isoformat(),
        CandidateField.PLACES: {
            place.key: _place_block(cells[place.nws_grid], start) for place in places
        },
    }


def parse_gridpoint(body: bytes, where: str) -> Gridpoint:
    properties = _object(as_object(parse_json(body, where), where), NwsField.PROPERTIES, where)
    elevation = _object(properties, NwsField.ELEVATION, where)
    _check_unit(elevation, NwsField.UNIT_CODE, NWS_METERS, f"{where} {NwsField.ELEVATION}")
    return Gridpoint(
        updated=_utc(
            as_str(field(properties, NwsField.UPDATE_TIME, where), where),
            f"{where} {NwsField.UPDATE_TIME}",
        ),
        elevation_m=as_number(field(elevation, NwsField.VALUE, where), where),
        layers={
            name: _hourly(_object(properties, layer, where), f"{where} {layer}")
            for name, layer in NWS_LAYERS.items()
        },
    )


def spread(valid_time: str, where: str) -> list[dt.datetime]:
    """Each whole hour, in UTC, that a value with this `validTime` holds for."""
    start_text, separator, duration = valid_time.partition(NWS_VALID_TIME_SEPARATOR)
    matched = re.fullmatch(NWS_DURATION_PATTERN, duration)
    if not separator or matched is None:
        raise ShapeError(f"{where}: expected a start and a length in hours, got {valid_time!r}")
    days, hours = (int(part or 0) for part in matched.group("days", "hours"))
    length = days * HOURS_PER_DAY + hours
    if length < 1:
        raise ShapeError(f"{where}: a value that holds for no hours, {valid_time!r}")
    first = _utc(start_text, where).replace(minute=0, second=0, microsecond=0)
    return [first + dt.timedelta(hours=hour) for hour in range(length)]


def _hourly(layer: JsonObject, where: str) -> Hourly:
    _check_unit(layer, NwsField.UNIT, NWS_CELSIUS, where)
    hourly: Hourly = {}
    for index, item in enumerate(as_list(field(layer, NwsField.VALUES, where), where)):
        item_where = f"{where}[{index}]"
        entry = as_object(item, item_where)
        value = field(entry, NwsField.VALUE, item_where)
        if value is None:
            continue
        valid_time = as_str(field(entry, NwsField.VALID_TIME, item_where), item_where)
        number = as_number(value, item_where)
        hourly.update(dict.fromkeys(spread(valid_time, item_where), number))
    return hourly


def _place_block(cell: Gridpoint, start: dt.datetime) -> JsonObject:
    hours = cell.hours()
    block: JsonObject = {
        CandidateField.SURFACE_ELEV_M: round(
            cell.elevation_m, DECIMALS[CandidateField.SURFACE_ELEV_M]
        ),
        CandidateField.HOURS: [
            round((hour - start).total_seconds() / SECONDS_PER_HOUR) for hour in hours
        ],
    }
    for name, layer in cell.layers.items():
        block[name] = [
            round(layer[hour], DECIMALS[name]) if hour in layer else None for hour in hours
        ]
    return block


def _object(container: JsonObject, name: NwsField, where: str) -> JsonObject:
    return as_object(field(container, name, where), f"{where} {name}")


def _check_unit(container: JsonObject, name: NwsField, expected: str, where: str) -> None:
    unit = as_str(field(container, name, where), where)
    if unit != expected:
        raise ShapeError(f"{where}: expected {expected}, got {unit!r}")


def _utc(text: str, where: str) -> dt.datetime:
    try:
        moment = dt.datetime.fromisoformat(text)
    except ValueError as error:
        raise ShapeError(f"{where}: not a time ({error})") from error
    if moment.tzinfo is None:
        raise ShapeError(f"{where}: a time with no zone, {text!r}")
    return moment.astimezone(dt.UTC)
