"""Each source's freezing level against the Salem balloon's (plan 13, stage B)."""

import datetime as dt

from pipeline.source_entries import Entry, Flight, FreezingSeries
from pipeline.source_freezing import distinct_flights, flight_counts, freezing_pairs
from pipeline.source_pairs import PairKey
from pipeline.source_score_settings import Gap

PACIFIC = dt.timezone(dt.timedelta(hours=-8))  # winter: Pacific Standard Time
DEC_17 = dt.date(2026, 12, 17)
MORNING = dt.datetime(2026, 12, 16, 4, 52, tzinfo=PACIFIC)
AFTERNOON = dt.datetime(2026, 12, 16, 14, 52, tzinfo=PACIFIC)


def balloon_entry(refresh: dt.datetime, freezing: FreezingSeries, *flights: Flight) -> Entry:
    in_utc = refresh.astimezone(dt.UTC)
    today = refresh.astimezone(PACIFIC).date()
    return Entry(in_utc.isoformat(), in_utc, today, {}, {}, freezing, flights)


NOON_UTC = dt.datetime(2026, 12, 17, 12, tzinfo=dt.UTC)
TIMES = (NOON_UTC - dt.timedelta(hours=3), NOON_UTC, NOON_UTC + dt.timedelta(hours=3))
ONE_LEVEL = Flight("SLE", NOON_UTC, (5300,))


def test_a_flight_with_one_crossing_scores_each_sources_freezing_level() -> None:
    freezing = FreezingSeries(TIMES, {"gfs": (5000, 5600, 5800), "middle": (5100, None, 5700)})
    tally = freezing_pairs([balloon_entry(MORNING, freezing, ONE_LEVEL)])
    assert [(pair.key, pair.ours, pair.actual) for pair in tally.scored] == [
        (PairKey("SLE", DEC_17, "2026-12-16T12:52:00+00:00", "gfs", 2), 5600, 5300)
    ]
    # ifs, aifs, hrrr and nws have no series; the middle has none at that time.
    assert dict(tally.gaps) == {Gap.NO_SOURCE: 4, Gap.NO_NUMBER: 1}


def test_a_flight_is_scored_once_for_each_refresh_that_forecast_it() -> None:
    freezing = FreezingSeries(TIMES, {"gfs": (5000, 5600, 5800)})
    after = dt.datetime(2026, 12, 17, 12, 52, tzinfo=dt.UTC)
    short = FreezingSeries(TIMES[:1], {"gfs": (5000,)})
    entries = [
        balloon_entry(MORNING, freezing, ONE_LEVEL),
        balloon_entry(AFTERNOON, freezing, ONE_LEVEL),
        # A refresh after the flight did not forecast it, and one whose series
        # stops short of it could not.
        balloon_entry(after, freezing, ONE_LEVEL),
        balloon_entry(MORNING - dt.timedelta(hours=1), short, ONE_LEVEL),
    ]
    tally = freezing_pairs(entries)
    assert [pair.key.refresh_utc for pair in tally.scored] == [
        "2026-12-16T12:52:00+00:00",
        "2026-12-16T22:52:00+00:00",
    ]
    assert len(distinct_flights(entries)) == 1


def test_only_flights_with_one_crossing_are_scored() -> None:
    freezing = FreezingSeries(TIMES, {"gfs": (5000, 5600, 5800)})
    several = Flight("SLE", NOON_UTC, (5800, 6900, 8600))
    frozen = Flight("SLE", NOON_UTC + dt.timedelta(hours=12), ())
    entries = [balloon_entry(MORNING, freezing, several, frozen)]
    assert freezing_pairs(entries).scored == []
    counts = flight_counts(distinct_flights(entries))
    assert (counts.one_crossing, counts.several_crossings, counts.below_freezing) == (0, 1, 1)


def test_a_flight_sent_again_is_read_from_the_newest_entry() -> None:
    freezing = FreezingSeries(TIMES, {"gfs": (5000, 5600, 5800)})
    corrected = Flight("SLE", NOON_UTC, (5500,))
    entries = [
        balloon_entry(AFTERNOON, freezing, corrected),
        balloon_entry(MORNING, freezing, ONE_LEVEL),
    ]
    assert distinct_flights(entries) == [corrected]
    assert {pair.actual for pair in freezing_pairs(entries).scored} == {5500}
