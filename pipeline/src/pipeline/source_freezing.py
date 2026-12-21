"""Each source's freezing level against the Salem weather balloon's (plan 13, stage B).

The balloon is the one measurement of the free air near the mountain. A flight
that crossed freezing exactly once gives one height to set beside what each
source said for that time over the summit; a flight with several crossings, or
none, has no single freezing level and is only counted. The same flight sits
in several entries and is scored once per refresh that forecast it. Pure.

Two things to keep in mind when reading these pairs. Salem is 156 km from the
summit, in the Willamette Valley, so a miss here is partly the distance. And
the balloon's height is coded in hundreds of feet (balloon_settings.py), while
the sources' are rounded to tens.
"""

from collections.abc import Sequence
from dataclasses import dataclass
from typing import TYPE_CHECKING

from pipeline.settings import PACIFIC
from pipeline.source_entries import Entry, Flight
from pipeline.source_pairs import PairKey, Tally, source_names
from pipeline.source_score_settings import Gap

if TYPE_CHECKING:
    import datetime as dt


@dataclass(frozen=True)
class FlightCounts:
    """The distinct flights in the entries, by how often they crossed freezing."""

    one_crossing: int
    several_crossings: int
    below_freezing: int


def distinct_flights(entries: Sequence[Entry]) -> list[Flight]:
    """Each flight once, as the newest entry that holds it has it, oldest flight first."""
    flights: dict[tuple[str, dt.datetime], Flight] = {}
    for entry in sorted(entries, key=lambda entry: entry.refresh):
        for flight in entry.flights:
            flights[flight.station, flight.time] = flight
    return sorted(flights.values(), key=lambda flight: (flight.time, flight.station))


def flight_counts(flights: Sequence[Flight]) -> FlightCounts:
    crossings = [len(flight.levels_ft) for flight in flights]
    return FlightCounts(
        sum(1 for count in crossings if count == 1),
        sum(1 for count in crossings if count > 1),
        sum(1 for count in crossings if count == 0),
    )


def _forecast_flight(tally: Tally, entry: Entry, flight: Flight) -> None:
    """One refresh's freezing level for one flight's time, by source."""
    at = entry.freezing.times.index(flight.time)
    day = flight.time.astimezone(PACIFIC).date()
    lead_day = (day - entry.today).days + 1
    for source in source_names(entry.freezing.by_source):
        if source not in entry.freezing.by_source:
            tally.gaps[Gap.NO_SOURCE] += 1
            continue
        key = PairKey(flight.station, day, entry.refresh_utc, source, lead_day)
        tally.add(key, entry.freezing.by_source[source][at], flight.levels_ft[0])


def freezing_pairs(entries: Sequence[Entry]) -> Tally:
    """Every source's freezing level at each one-crossing flight a refresh forecast.

    A flight before the refresh was not forecast by it, and one past the end
    of its series is out of its reach; neither is a gap.
    """
    tally = Tally()
    one_crossing = [flight for flight in distinct_flights(entries) if len(flight.levels_ft) == 1]
    for entry in entries:
        for flight in one_crossing:
            if flight.time >= entry.refresh and flight.time in entry.freezing.times:
                _forecast_flight(tally, entry, flight)
    return tally
