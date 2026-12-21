"""The pairs of the source scores: what a source said beside what was measured (plan 13).

One pair is one source's number for one station's day from one refresh. Both
refreshes of a day make their own pairs, at different lead days; they share
the measurement, so the scorecard also counts the distinct station days
behind a group of pairs. A pair whose measurement the rules in source_truth.py
turn down keeps its place and its reason. A pair whose forecast side is
missing (a source that stopped short of the day, a null number) is counted as
a gap, never filled. Pure.
"""

import datetime as dt
from collections import Counter
from collections.abc import Iterator, Mapping, Sequence
from dataclasses import dataclass
from dataclasses import field as dataclass_field

from pipeline.source_entries import DayNumbers, Entry, PlaceDay
from pipeline.source_log_settings import MIDDLE
from pipeline.source_score_settings import (
    READINGS_LAG_HOURS,
    SCORED_SOURCES,
    SOURCE_WET_MIN_IN,
    Gap,
    LeftOut,
    Question,
)
from pipeline.source_truth import (
    HighLow,
    StationHours,
    Window,
    high_low,
    precip_rise,
    snow_share,
    whole_hour,
    without_spikes,
)

STATION_QUESTIONS = (Question.HIGH, Question.LOW, Question.PRECIP, Question.RAIN_OR_SNOW)
NO_READINGS = StationHours({}, {}, {})


@dataclass(frozen=True)
class PairKey:
    """Which number a pair is about."""

    place: str  # a station key, or the balloon's station
    date: dt.date  # the Pacific day that was forecast
    refresh_utc: str
    source: str
    lead_day: int


@dataclass(frozen=True)
class Scored:
    """Our number beside the measurement."""

    key: PairKey
    ours: float
    actual: float

    @property
    def miss(self) -> float:
        return self.ours - self.actual


@dataclass(frozen=True)
class Unscored:
    """Our number, with the reason its measurement was turned down."""

    key: PairKey
    reason: LeftOut


@dataclass
class Tally:
    """One question's pairs, and the pairs that could not be made."""

    scored: list[Scored] = dataclass_field(default_factory=list[Scored])
    left_out: list[Unscored] = dataclass_field(default_factory=list[Unscored])
    gaps: Counter[Gap] = dataclass_field(default_factory=Counter[Gap])
    not_due: int = 0  # the day had not ended, or its readings were not in yet
    not_wet: int = 0  # rain or snow only: the station measured too little to score

    def add(self, key: PairKey, ours: float | None, actual: float | LeftOut) -> None:
        if ours is None:
            self.gaps[Gap.NO_NUMBER] += 1
        elif isinstance(actual, LeftOut):
            self.left_out.append(Unscored(key, actual))
        else:
            self.scored.append(Scored(key, ours, actual))


@dataclass(frozen=True)
class Measured:
    """What a station measured over one window, each part a value or why not."""

    temperatures: HighLow | LeftOut
    precip_in: float | LeftOut
    snow_share: float | LeftOut | None  # None: too little fell to score rain or snow


def scored_window(day: PlaceDay, refresh: dt.datetime) -> Window:
    """The part of the day a source's numbers cover: from the refresh's hour when it is under way.

    forecast.py's summarize counts a period already under way from the hour
    of the refresh, so the measurement does the same.
    """
    return Window(max(whole_hour(day.start), whole_hour(refresh)), whole_hour(day.end))


def is_due(window: Window, now: dt.datetime) -> bool:
    return window.end + dt.timedelta(hours=READINGS_LAG_HOURS) <= now


def measure(readings: StationHours, window: Window) -> Measured:
    """The station's side of every question for one window. `readings` has its spikes out."""
    return Measured(
        high_low(readings.temperature_f, window),
        precip_rise(readings.precip_total_in, window),
        snow_share(readings, window),
    )


def source_names(numbers: Mapping[str, object]) -> list[str]:
    """The scored sources in the scorecard's order, then any other the entry names."""
    return [*SCORED_SOURCES, *sorted(name for name in numbers if name not in SCORED_SOURCES)]


def _rain_or_snow(tally: Tally, key: PairKey, numbers: DayNumbers, measured: Measured) -> None:
    """One source's share of snow against the measured share, on a wet station day."""
    if key.source == MIDDLE:
        return  # the middle forecast has no share of snow
    if measured.snow_share is None:
        tally.not_wet += 1
    elif numbers.precip_in is not None and numbers.precip_in < SOURCE_WET_MIN_IN:
        tally.gaps[Gap.SOURCE_DRY] += 1
    else:
        tally.add(key, numbers.snow_share, measured.snow_share)


def _temperature(found: HighLow | LeftOut, *, high: bool) -> float | LeftOut:
    if isinstance(found, LeftOut):
        return found
    return found.high_f if high else found.low_f


def _count_gap(tallies: dict[Question, Tally], gap: Gap) -> None:
    for tally in tallies.values():
        tally.gaps[gap] += 1


def _add_day(
    tallies: dict[Question, Tally], key: PairKey, numbers: DayNumbers | None, measured: Measured
) -> None:
    """One source's day into every question's tally; a source that skipped the day is a gap."""
    if numbers is None:
        _count_gap(tallies, Gap.NO_SOURCE)
        return
    tallies[Question.HIGH].add(key, numbers.tmax_f, _temperature(measured.temperatures, high=True))
    tallies[Question.LOW].add(key, numbers.tmin_f, _temperature(measured.temperatures, high=False))
    tallies[Question.PRECIP].add(key, numbers.precip_in, measured.precip_in)
    _rain_or_snow(tallies[Question.RAIN_OR_SNOW], key, numbers, measured)


def clean_readings(readings: Mapping[str, StationHours]) -> dict[str, StationHours]:
    """Every station's readings with its temperature spikes taken out."""
    return {
        key: StationHours(
            without_spikes(station.temperature_f), station.precip_total_in, station.water_in
        )
        for key, station in readings.items()
    }


def _covered_days(
    entries: Sequence[Entry], stations: Sequence[str], tallies: dict[Question, Tally]
) -> Iterator[tuple[Entry, str, PlaceDay]]:
    """Each day of each station in each entry; a station an entry lacks is counted as a gap."""
    for entry in entries:
        for station in stations:
            days = entry.stations.get(station)
            if days is None:
                _count_gap(tallies, Gap.NO_PLACE)
                continue
            yield from ((entry, station, day) for day in days)


def station_pairs(
    entries: Sequence[Entry],
    stations: Sequence[str],
    readings: Mapping[str, StationHours],
    now: dt.datetime,
) -> dict[Question, Tally]:
    """The pairs of high, low, precipitation and rain or snow at each station.

    `stations` are the keys of the mountain's stations; `readings` their
    hourly readings, spikes out, over every window an entry covers.
    """
    tallies = {question: Tally() for question in STATION_QUESTIONS}
    for entry, station, day in _covered_days(entries, stations, tallies):
        window = scored_window(day, entry.refresh)
        if not is_due(window, now):
            for tally in tallies.values():
                tally.not_due += len(day.numbers)
            continue
        measured = measure(readings.get(station, NO_READINGS), window)
        for source in source_names(day.numbers):
            key = PairKey(station, day.date, entry.refresh_utc, source, day.lead_day)
            _add_day(tallies, key, day.numbers.get(source), measured)
    return tallies


def wet_station_days(
    entries: Sequence[Entry], readings: Mapping[str, StationHours], now: dt.datetime
) -> dict[tuple[str, dt.date], float]:
    """The measured share of snow of every whole station day an entry covers that was wet.

    Whole days only, midnight to midnight, so a day counts the same whatever
    hour a refresh ran at.
    """
    shares: dict[tuple[str, dt.date], float] = {}
    covered = [
        (station, day)
        for entry in entries
        for station, days in entry.stations.items()
        for day in days
    ]
    for station, day in covered:
        window = Window(whole_hour(day.start), whole_hour(day.end))
        if (station, day.date) in shares or not is_due(window, now):
            continue
        share = snow_share(readings.get(station, NO_READINGS), window)
        if isinstance(share, float):
            shares[station, day.date] = share
    return shares
