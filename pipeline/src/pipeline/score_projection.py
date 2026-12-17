"""The pairs for the projection question (plan 10, question 3).

A projection row dated d is the depth at the end of day d, so it is scored
against the reading dated d + ACTUAL_DAY_OFFSET, which is d itself: NRCS
dates a daily reading by the day it ends (Q-0021). Its lead day counts the
refresh's own Pacific date as 1, so a 7 row projection has leads 1 to 7.
Two refreshes a day that project the same date make two pairs, one each. Three kinds of pair:

- stations: each logged station projection against the station's own reading;
- sno-parks: each logged sno-park projection against a reported depth or an
  observation there on that date;
- models: each weather model's snow and precipitation for one day, put
  through the projection's rule with the NWS mean temperature the refresh
  used, against the formula's change over that day.

Pure: no network, files or clock.
"""

import datetime as dt
from collections.abc import Callable, Iterator, Mapping, Sequence
from typing import cast

from pipeline import update
from pipeline.mountain import Mountain, Park
from pipeline.score_inputs import LogEntry, Missing, ParkLog, ParkRow, Readings
from pipeline.score_pairs import Pair, Tally, method_on, season_groups
from pipeline.score_reports import ForecastIssue, ModelDay, ScoredReport
from pipeline.score_settings import ACTUAL_DAY_OFFSET, Gap, Grouping, LeftOut
from pipeline.settings import DataField

OFFSET = dt.timedelta(days=ACTUAL_DAY_OFFSET)
ONE_DAY = dt.timedelta(days=1)
CHANGE_DECIMALS = 1

type ProjectRule = Callable[[float, list[dict[str, object]]], list[list[object]]]
# update.py's own rule, so the scorecard can never drift from the page's
# projection. update.py is outside the type checker, so its type is stated here.
_PROJECT = cast("ProjectRule", update.project)


def one_day_change(start: float, snow_in: float, precip_in: float, tmean_f: float) -> float:
    """The change the projection's rule gives over one day, from a depth of `start`."""
    day: dict[str, object] = {
        DataField.DATE: "",
        DataField.SNOW_IN: snow_in,
        DataField.PRECIP_IN: precip_in,
        DataField.TMEAN_F: tmean_f,
    }
    ((_, end),) = _PROJECT(start, [day])
    if not isinstance(end, float):
        raise TypeError(f"update.project({start}, {day}) gave {end!r}, not a depth")
    return round(end - start, CHANGE_DECIMALS)


def _lead(actual_date: dt.date, entry: LogEntry) -> str:
    """The projection row's date less the refresh's date, counting the refresh's own date as 1."""
    return str((actual_date - OFFSET - entry.today).days + 1)


def _station_rows(entries: Sequence[LogEntry]) -> Iterator[tuple[LogEntry, str, dt.date, float]]:
    for entry in entries:
        for key, rows in entry.stations.items():
            for date, depth in rows:
                yield entry, key, date, depth


def station_projection_pairs(readings: Readings, entries: Sequence[LogEntry]) -> Tally:
    """Each logged station projection row against the station's reading the next day."""
    tally = Tally()
    for entry, key, date, depth in _station_rows(entries):
        series = readings.stations[key]
        actual_date = date + OFFSET
        actual = series.value_at(actual_date)
        if isinstance(actual, Missing):
            tally.count_missing(actual, Gap.NO_READING)
            continue
        groups = {
            Grouping.STATION: key,
            Grouping.LEAD_DAY: _lead(actual_date, entry),
            **season_groups(actual_date, actual),
        }
        glitch = LeftOut.GLITCH if actual_date in series.glitches else None
        tally.pairs.append(
            Pair(key, actual_date, depth, actual, groups, entry.refresh_utc, None, glitch)
        )
    return tally


def _reported_rows(
    entries: Sequence[LogEntry], reports: Sequence[ScoredReport]
) -> Iterator[tuple[LogEntry, ParkLog, ParkRow, ScoredReport]]:
    """Each logged sno-park projection row with each report dated the next day."""
    reported: dict[tuple[str, dt.date], list[ScoredReport]] = {}
    for report in reports:
        reported.setdefault((report.park, report.date), []).append(report)
    yield from (
        (entry, park, row, report)
        for entry in entries
        for key, park in entry.parks.items()
        for row in park.projection
        for report in reported.get((key, row.date + OFFSET), [])
    )


def park_projection_pairs(entries: Sequence[LogEntry], reports: Sequence[ScoredReport]) -> Tally:
    """Each logged sno-park projection row against a report or observation the next day.

    Reports are a few a week, so a day with none is not counted as a gap.
    """
    tally = Tally()
    for entry, park, row, report in _reported_rows(entries, reports):
        groups = {
            Grouping.SNO_PARK: report.park,
            Grouping.WAY: park.way,
            Grouping.METHOD: park.method,
            Grouping.LEAD_DAY: _lead(report.date, entry),
            Grouping.SOURCE: report.source,
            **season_groups(report.date, report.depth_in),
        }
        tally.pairs.append(
            Pair(
                report.park,
                report.date,
                row.depth,
                report.depth_in,
                groups,
                entry.refresh_utc,
                report.half_width_in,
            )
        )
    return tally


def _temperatures(entries: Sequence[LogEntry]) -> dict[dt.date, LogEntry]:
    """The latest refresh of each UTC date, the one whose forecast the log kept."""
    latest: dict[dt.date, LogEntry] = {}
    for entry in sorted(entries, key=lambda e: e.refresh_utc):
        latest[entry.utc_date] = entry
    return latest


def _model_pair(
    readings: Readings, parks: Mapping[str, Park], entry: LogEntry | None, day: ModelDay
) -> Pair | Missing | Gap:
    series = readings.parks[day.park]
    # The model's snow on day d is scored against the formula's change across
    # that day: from the reading at its start to the reading at its end.
    actual_date = day.date + OFFSET
    start_date = actual_date - ONE_DAY
    end, start = series.value_at(actual_date), series.value_at(start_date)
    if isinstance(end, Missing):
        return end
    if isinstance(start, Missing):
        return start
    park_log = None if entry is None else entry.parks.get(day.park)
    rows = {} if park_log is None else {row.date: row.tmean_f for row in park_log.projection}
    tmean_f = rows.get(day.date)
    if entry is None or tmean_f is None:
        return Gap.NO_TEMPERATURE
    groups = {
        Grouping.MODEL: day.model,
        Grouping.SNO_PARK: day.park,
        Grouping.METHOD: method_on(parks[day.park], readings, actual_date),
        Grouping.LEAD_DAY: _lead(actual_date, entry),
        **season_groups(actual_date, end),
    }
    glitched = start_date in series.glitches or actual_date in series.glitches
    return Pair(
        day.park,
        actual_date,
        one_day_change(start, day.snow_in, day.precip_in, tmean_f),
        round(end - start, CHANGE_DECIMALS),
        groups,
        entry.refresh_utc,
        None,
        LeftOut.GLITCH if glitched else None,
    )


def model_pairs(
    readings: Readings,
    mountain: Mountain,
    entries: Sequence[LogEntry],
    issues: Sequence[ForecastIssue],
) -> Tally:
    """Each model's one day change at each sno-park against the formula's change that day."""
    by_utc_date = _temperatures(entries)
    parks = {park.key: park for park in mountain.parks}
    tally = Tally()
    for issue in issues:
        entry = by_utc_date.get(issue.issued)
        for day in issue.days:
            made = _model_pair(readings, parks, entry, day)
            if isinstance(made, Pair):
                tally.pairs.append(made)
            elif isinstance(made, Missing):
                tally.count_missing(made, Gap.NO_FORMULA)
            else:
                tally.gaps[made] += 1
    return tally
