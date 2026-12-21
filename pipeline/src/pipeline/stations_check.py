"""The rules of the stations part that JSON Schema cannot say (plan 14).

The part's lists are read by position: entry i of every daily list is the day
`daily_from` + i, and entry i of every hourly list is the hour
`hourly_from_utc` + i. The schema (schemas/stations.schema.json) checks each
list's entries, not that the lists agree, so these rules do:

  - every daily list holds one entry for each calendar day from `daily_from`
    through the refresh's Pacific date
  - every hourly list holds the same number of entries, at least one
  - the hourly lists end at the newest hour any station sent: some list has a
    value in the last entry, and that hour is not after the refresh

msh-stations applies them before it writes the part (stations_part.py), and
msh-check before the part is published (check.py's check_station_lists), where
a problem holds the part back and its last good copy stays live.
"""

import datetime as dt
from dataclasses import dataclass

from pipeline.json_shape import JsonObject, as_list, as_object, as_str, field
from pipeline.parts_settings import PartField
from pipeline.settings import PACIFIC
from pipeline.station_settings import StationsField

ONE_HOUR = dt.timedelta(hours=1)


@dataclass(frozen=True)
class RuleProblem:
    """One place the part breaks a rule."""

    path: str  # "stations.jl.hourly.depth"
    problem: str
    found: str


def _lists(part: JsonObject, kind: StationsField) -> dict[str, list[object]]:
    """Every list of one kind (daily or hourly), by its path in the part."""
    stations = as_object(field(part, StationsField.STATIONS, "the part"), StationsField.STATIONS)
    by_path: dict[str, list[object]] = {}
    for key, value in stations.items():
        where = f"{StationsField.STATIONS}.{key}"
        readings = as_object(field(as_object(value, where), kind, where), f"{where}.{kind}")
        for name, values in readings.items():
            by_path[f"{where}.{kind}.{name}"] = as_list(values, f"{where}.{kind}.{name}")
    return by_path


def _time(part: JsonObject, name: str) -> dt.datetime:
    """A moment the part gives as text; ValueError when it is not one with a time zone."""
    moment = dt.datetime.fromisoformat(as_str(field(part, name, "the part"), name))
    if moment.tzinfo is None:
        raise ValueError(f"{name} has no time zone: {moment.isoformat()!r}")
    return moment


def _daily_problems(part: JsonObject, refreshed: dt.datetime) -> list[RuleProblem]:
    first = dt.date.fromisoformat(
        as_str(field(part, StationsField.DAILY_FROM, "the part"), StationsField.DAILY_FROM)
    )
    last = refreshed.astimezone(PACIFIC).date()
    days = (last - first).days + 1
    rule = f"expected {days} values, one for each day from {first} through {last}"
    return [
        RuleProblem(path, rule, f"{len(values)} values")
        for path, values in _lists(part, StationsField.DAILY).items()
        if len(values) != days
    ]


def _hourly_problems(part: JsonObject, refreshed: dt.datetime) -> list[RuleProblem]:
    lists = _lists(part, StationsField.HOURLY)
    first = _time(part, StationsField.HOURLY_FROM_UTC)
    hours = max((len(values) for values in lists.values()), default=0)
    if hours < 1:
        return [RuleProblem(StationsField.STATIONS, "expected an hourly reading", "none")]
    rule = f"expected {hours} values, as the longest hourly list holds: one for each hour"
    problems = [
        RuleProblem(path, rule, f"{len(values)} values")
        for path, values in lists.items()
        if len(values) != hours
    ]
    last = first + (hours - 1) * ONE_HOUR
    if last > refreshed:
        late = f"the hourly lists run to {last.isoformat()}, after the refresh"
        problems.append(RuleProblem(StationsField.HOURLY_FROM_UTC, late, first.isoformat()))
    if not problems and all(values[-1] is None for values in lists.values()):
        empty = "the hourly lists must end at the newest hour any station sent"
        problems.append(RuleProblem(StationsField.STATIONS, empty, "no value in the last hour"))
    return problems


def rule_problems(part: object) -> list[RuleProblem]:
    """Every rule the part breaks; empty when its lists line up.

    Raises ShapeError when the part is not even the shape the schema describes,
    and ValueError when one of its times is not a time.
    """
    body = as_object(part, "the part")
    refreshed = _time(body, PartField.REFRESHED_UTC)
    return [*_daily_problems(body, refreshed), *_hourly_problems(body, refreshed)]
