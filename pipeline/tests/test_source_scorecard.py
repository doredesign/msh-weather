"""The source scorecard's blocks, and when stage D may start (plan 13, stage B)."""

import datetime as dt
from typing import cast

from pipeline.source_entries import Entry, FreezingSeries
from pipeline.source_freezing import FlightCounts
from pipeline.source_pairs import PairKey, Scored, Tally, Unscored
from pipeline.source_score_settings import Gap, LeftOut, Question
from pipeline.source_scorecard import (
    Scores,
    build_source_scorecard,
    pair_stats,
    question_block,
    readings_block,
    ready_block,
)
from pipeline.source_truth import StationHours, Window

MORNING = "2026-12-16T12:52:00+00:00"
AFTERNOON = "2026-12-16T22:52:00+00:00"
DEC_16 = dt.date(2026, 12, 16)
NOW = dt.datetime(2026, 12, 20, 13, 5, 40, 123456, tzinfo=dt.UTC)
NO_READINGS = readings_block({}, None)

type Json = dict[str, object]


def key(source: str = "gfs", station: str = "jl", lead_day: int = 1, **more: object) -> PairKey:
    date = cast("dt.date", more.get("date", DEC_16))
    refresh = cast("str", more.get("refresh", MORNING))
    return PairKey(station, date, refresh, source, lead_day)


def scored(ours: float, actual: float, **where: object) -> Scored:
    source = cast("str", where.pop("source", "gfs"))
    station = cast("str", where.pop("station", "jl"))
    lead_day = cast("int", where.pop("lead_day", 1))
    return Scored(key(source, station, lead_day, **where), ours, actual)


def entry_on(day: dt.date, hour: int = 12) -> Entry:
    refresh = dt.datetime.combine(day, dt.time(hour, 52), dt.UTC)
    return Entry(refresh.isoformat(), refresh, day, {}, {}, FreezingSeries((), {}), ())


def scores(
    tallies: dict[Question, Tally] | None = None,
    entries: list[Entry] | None = None,
    wet_days: dict[tuple[str, dt.date], float] | None = None,
) -> Scores:
    every = {question: Tally() for question in Question} | (tallies or {})
    return Scores(entries or [], every, wet_days or {}, FlightCounts(3, 1, 2), [], NO_READINGS)


def inside(container: object, *keys: str) -> Json:
    found = container
    for name in keys:
        found = cast("Json", found)[name]
    return cast("Json", found)


def test_a_block_gives_the_bias_the_typical_miss_and_the_worst_miss() -> None:
    pairs = [
        scored(38, 36),
        scored(33, 36, refresh=AFTERNOON),
        scored(41, 35, station="sw", lead_day=3, date=dt.date(2026, 12, 18)),
    ]
    left_out = [Unscored(key(), LeftOut.LONG_GAP), Unscored(key("nws"), LeftOut.LONG_GAP)]
    assert pair_stats(pairs, left_out) == {
        "pairs": 3,
        # Both refreshes of Dec 16 at June Lake share one measurement.
        "station_days": 2,
        "left_out": {
            "short_window": 0,
            "too_few_hours": 0,
            "long_gap": 2,
            "missing_reading": 0,
            "step_down": 0,
            "water_jump": 0,
        },
        "bias": 1.67,  # (2 - 3 + 6) / 3
        "typical_miss": 3.67,  # (2 + 3 + 6) / 3
        "worst_miss": {
            "miss": 6,
            "date": "2026-12-18",
            "refresh_utc": MORNING,
            "station": "sw",
            "source": "gfs",
            "lead_day": 3,
        },
    }


def test_a_block_with_no_usable_pairs_has_no_statistics() -> None:
    stats = pair_stats([], [Unscored(key(), LeftOut.STEP_DOWN)])
    assert (stats["pairs"], stats["station_days"]) == (0, 0)
    assert (stats["bias"], stats["typical_miss"], stats["worst_miss"]) == (None, None, None)
    assert inside(stats, "left_out")["step_down"] == 1


def test_the_worst_miss_is_the_furthest_either_way() -> None:
    stats = pair_stats([scored(0.2, 0.3), scored(0.1, 1.5, source="hrrr")], [])
    assert inside(stats, "worst_miss")["miss"] == -1.4
    assert inside(stats, "worst_miss")["source"] == "hrrr"
    assert stats["bias"] == -0.75


def test_a_question_is_split_by_source_station_lead_day_and_month() -> None:
    tally = Tally()
    tally.scored = [
        scored(38, 36, source="middle"),
        scored(37, 36, source="rrfs"),
        scored(39, 36, source="nws", lead_day=2),
        scored(35, 36, source="gfs", station="sw", lead_day=7, date=dt.date(2027, 1, 2)),
    ]
    tally.left_out = [Unscored(key("ifs", "pc", 3), LeftOut.TOO_FEW_HOURS)]
    tally.gaps[Gap.NO_SOURCE] = 5
    tally.not_due = 9
    block = question_block(Question.HIGH, tally)
    assert block["unit"] == "F"
    assert inside(block, "all")["pairs"] == 4
    by = inside(block, "by")
    assert list(by) == ["source", "station", "lead_day", "month"]
    # The five sources in their own order, the middle forecast, then any other.
    assert list(inside(by, "source")) == ["gfs", "ifs", "nws", "middle", "rrfs"]
    assert list(inside(by, "station")) == ["jl", "pc", "sw"]
    assert list(inside(by, "lead_day")) == ["1", "2", "3", "7"]
    assert list(inside(by, "month")) == ["2026-12", "2027-01"]
    assert inside(by, "lead_day", "1")["pairs"] == 2
    # A group with only left out pairs is still shown, under its reason.
    assert inside(by, "source", "ifs")["pairs"] == 0
    assert inside(by, "station", "pc", "left_out")["too_few_hours"] == 1
    assert block["gaps"] == {"no_place": 0, "no_source": 5, "no_number": 0, "source_dry": 0}
    assert block["not_due"] == 9


def test_the_balloons_question_is_not_split_by_station() -> None:
    tally = Tally()
    tally.scored = [scored(5600, 5300, station="SLE")]
    block = question_block(Question.FREEZING_LEVEL, tally)
    assert block["unit"] == "ft"
    assert list(inside(block, "by")) == ["source", "lead_day", "month"]


def test_nothing_is_ready_on_the_first_day() -> None:
    ready = ready_block(scores(entries=[entry_on(DEC_16), entry_on(DEC_16, hour=22)]))
    assert ready["days"] == {"needed": 30, "have": 1, "met": False}
    assert inside(ready, "temperature", "lead_day") == {
        "1": {"needed": 100, "have": 0, "met": False},
        "2": {"needed": 100, "have": 0, "met": False},
        "3": {"needed": 100, "have": 0, "met": False},
    }
    assert inside(ready, "temperature")["met"] is False
    assert inside(ready, "precipitation")["met"] is False
    assert ready["rain_or_snow"] == {
        "wet_station_days": {"needed": 15, "have": 0, "met": False},
        "mostly_rain_days": {"needed": 1, "have": 0, "met": False},
        "mostly_snow_days": {"needed": 1, "have": 0, "met": False},
        "met": False,
    }


def middle_pairs(count: int, lead_days: tuple[int, ...] = (1, 2, 3)) -> Tally:
    tally = Tally()
    tally.scored = [
        scored(36, 35, source="middle", lead_day=lead_day)
        for lead_day in lead_days
        for _ in range(count)
    ]
    # Another source's pairs do not count toward the minimums.
    tally.scored += [scored(36, 35, source="gfs", lead_day=1) for _ in range(500)]
    return tally


def thirty_days() -> list[Entry]:
    return [entry_on(DEC_16 + dt.timedelta(days=offset)) for offset in range(30)]


def test_temperature_is_ready_with_thirty_days_and_a_hundred_pairs_at_each_lead_day() -> None:
    enough = {Question.HIGH: middle_pairs(100), Question.LOW: middle_pairs(100)}
    ready = ready_block(scores(enough, thirty_days()))
    assert ready["days"] == {"needed": 30, "have": 30, "met": True}
    assert inside(ready, "temperature")["met"] is True
    assert inside(ready, "precipitation")["met"] is False
    # The lows are short at every lead day: the smaller count is the one that has to be enough.
    short = {Question.HIGH: middle_pairs(100), Question.LOW: middle_pairs(99)}
    ready = ready_block(scores(short, thirty_days()))
    assert inside(ready, "temperature", "lead_day", "2") == {
        "needed": 100,
        "have": 99,
        "met": False,
    }
    assert inside(ready, "temperature")["met"] is False
    # Enough pairs in too few days is not ready either.
    ready = ready_block(scores(enough, thirty_days()[:29]))
    assert inside(ready, "temperature")["met"] is False


def test_precipitation_is_ready_on_its_own_pairs() -> None:
    ready = ready_block(scores({Question.PRECIP: middle_pairs(100)}, thirty_days()))
    assert inside(ready, "precipitation")["met"] is True
    assert inside(ready, "temperature")["met"] is False
    missing_a_lead = {Question.PRECIP: middle_pairs(100, lead_days=(1, 2))}
    ready = ready_block(scores(missing_a_lead, thirty_days()))
    assert inside(ready, "precipitation", "lead_day", "3")["have"] == 0
    assert inside(ready, "precipitation")["met"] is False


def wet(*shares: float) -> dict[tuple[str, dt.date], float]:
    return {("jl", DEC_16 + dt.timedelta(days=index)): share for index, share in enumerate(shares)}


def test_rain_or_snow_is_ready_with_fifteen_wet_days_of_both_kinds() -> None:
    ready = ready_block(scores(wet_days=wet(*[0.25] * 7, *[0.75] * 7, 0.5)))
    assert ready["rain_or_snow"] == {
        "wet_station_days": {"needed": 15, "have": 15, "met": True},
        "mostly_rain_days": {"needed": 1, "have": 7, "met": True},
        "mostly_snow_days": {"needed": 1, "have": 7, "met": True},
        "met": True,
    }
    # Fifteen wet days that were all rain say nothing about where snow begins.
    ready = ready_block(scores(wet_days=wet(*[0.1] * 15)))
    assert inside(ready, "rain_or_snow", "mostly_snow_days") == {
        "needed": 1,
        "have": 0,
        "met": False,
    }
    assert inside(ready, "rain_or_snow")["met"] is False
    # Fourteen of both kinds are one short.
    ready = ready_block(scores(wet_days=wet(*[0.0] * 7, *[1.0] * 7)))
    assert inside(ready, "rain_or_snow")["met"] is False


def test_the_readings_block_counts_what_each_station_sent() -> None:
    start = dt.datetime(2026, 12, 16, 11, tzinfo=dt.UTC)
    hours = [start + dt.timedelta(hours=step) for step in range(5)]
    station = StationHours(
        dict(zip(hours, [30.0, 30.0, 55.0, 30.0, 30.0], strict=True)),
        dict.fromkeys(hours[:3], 12.0),
        {},
    )
    assert readings_block({"jl": station}, Window(start, hours[-1])) == {
        "from_utc": "2026-12-16T11:00:00+00:00",
        "to_utc": "2026-12-16T15:00:00+00:00",
        "stations": {
            "jl": {
                "hours": 5,
                "temperature": 5,
                "precip_total": 3,
                "water": 0,
                "temperature_spikes": 1,
            }
        },
    }
    assert NO_READINGS == {"from_utc": None, "to_utc": None, "stations": {}}


def test_the_scorecard_leads_with_what_it_read() -> None:
    entries = [entry_on(DEC_16, hour=22), entry_on(DEC_16), entry_on(dt.date(2026, 12, 17))]
    card = build_source_scorecard(scores(entries=entries), "mt-st-helens", NOW)
    assert list(card) == [
        "generated_utc",
        "mountain",
        "entries",
        "first_refresh_utc",
        "last_refresh_utc",
        "days",
        "readings",
        "questions",
        "ready",
    ]
    assert card["generated_utc"] == "2026-12-20T13:05:40+00:00"
    assert (card["mountain"], card["entries"], card["days"]) == ("mt-st-helens", 3, 2)
    assert card["first_refresh_utc"] == "2026-12-16T12:52:00+00:00"
    assert card["last_refresh_utc"] == "2026-12-17T12:52:00+00:00"
    assert list(inside(card, "questions")) == [
        "high",
        "low",
        "precip",
        "rain_or_snow",
        "freezing_level",
    ]
    assert inside(card, "questions", "rain_or_snow")["not_wet"] == 0
    assert inside(card, "questions", "rain_or_snow")["observations"] == []
    assert inside(card, "questions", "freezing_level")["flights"] == {
        "one_crossing": 3,
        "several_crossings": 1,
        "below_freezing": 2,
    }
    assert "not_wet" not in inside(card, "questions", "high")


def test_a_scorecard_of_no_entries_has_no_first_or_last_refresh() -> None:
    card = build_source_scorecard(scores(), "mt-st-helens", NOW)
    assert (card["entries"], card["days"]) == (0, 0)
    assert (card["first_refresh_utc"], card["last_refresh_utc"]) == (None, None)
