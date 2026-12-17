"""The scorecard's numbers, on small made-up pairs with known answers (plan 10)."""

import dataclasses
import datetime as dt
from collections import Counter
from typing import cast

import pytest

from pipeline.json_shape import ShapeError
from pipeline.mountain_read import config_path, read_mountain
from pipeline.score_inputs import DailySeries, LogEntry, Readings
from pipeline.score_pairs import Pair, Tally
from pipeline.score_settings import Gap, Grouping, LeftOut, Question
from pipeline.scorecard import Inputs, echo_block, missing_refreshes, question_block, retune_block

ST_HELENS = read_mountain(config_path("mt-st-helens"))

type Json = dict[str, object]


def day(number: int) -> dt.date:
    return dt.date(2026, 12, number)


def report_pair(
    ours: float,
    actual: float,
    half_width_in: float,
    source: str = "forest_service",
) -> Pair:
    groups = {
        Grouping.SNO_PARK: "marble",
        Grouping.METHOD: "June Lake + Pepper Creek",
        Grouping.SOURCE: source,
        Grouping.MONTH: "2026-12",
        Grouping.DEPTH_BAND: "6 to 24 in" if actual >= 6 else "0 to 6 in",
    }
    return Pair("marble", day(int(ours) + 1), ours, actual, groups, None, half_width_in)


FORMULA_PAIRS = [
    report_pair(10.0, 12.0, 3.0),  # miss -2, within "a foot"
    report_pair(15.0, 10.0, 2.0, source="mshi"),  # miss +5, outside "10 inches"
    report_pair(5.0, 5.0, 2.0),  # miss 0
    dataclasses.replace(report_pair(2.3, 12.0, 3.0), left_out=LeftOut.TIMING_UNSURE),
]


def test_the_formula_questions_numbers() -> None:
    tally = Tally(FORMULA_PAIRS, Counter({Gap.NO_FORMULA: 2}), 1)
    block = question_block(Question.FORMULA, tally)
    assert block["all"] == {
        "pairs": 3,
        "left_out": {"glitch": 0, "timing_unsure": 1},
        "bias_in": 1.0,
        "typical_miss_in": 2.33,
        "worst_miss": {"miss_in": 5.0, "date": "2026-12-16"},
        "hit_share": 0.67,
    }
    assert block["gaps"] == {"no_reading": 0, "no_formula": 2, "no_temperature": 0}
    assert block["not_this_season"] == 1


def test_each_grouping_has_its_own_numbers() -> None:
    block = question_block(Question.FORMULA, Tally(FORMULA_PAIRS))
    by = cast("Json", block["by"])
    assert list(by) == ["sno_park", "method", "source", "month", "depth_band"]
    sources = cast("Json", by["source"])
    assert list(sources) == ["forest_service", "mshi"]
    assert sources["mshi"] == {
        "pairs": 1,
        "left_out": {"glitch": 0, "timing_unsure": 0},
        "bias_in": 5.0,
        "typical_miss_in": 5.0,
        "worst_miss": {"miss_in": 5.0, "date": "2026-12-16"},
        "hit_share": 0.0,
    }
    bands = cast("Json", by["depth_band"])
    assert list(bands) == ["0 to 6 in", "6 to 24 in"]


def test_report_pairs_are_listed_with_their_reasons() -> None:
    block = question_block(Question.FORMULA, Tally(FORMULA_PAIRS))
    listed = cast("list[Json]", block["listed"])
    assert listed[0] == {
        "date": "2026-12-03",
        "sno_park": "marble",
        "method": "June Lake + Pepper Creek",
        "source": "forest_service",
        "month": "2026-12",
        "depth_band": "6 to 24 in",
        "ours_in": 2.3,
        "actual_in": 12.0,
        "miss_in": -9.7,
        "rounding_in": 3.0,
        "hit": False,
        "left_out": "timing_unsure",
    }


def test_a_carried_pair_is_listed_with_the_date_it_was_carried_from() -> None:
    pair = dataclasses.replace(
        report_pair(11.0, 12.0, 3.0),
        groups={**report_pair(11.0, 12.0, 3.0).groups, Grouping.LIMITS: "inside"},
        from_date=day(2),
    )
    block = question_block(Question.CARRY_FORWARD, Tally([pair]))
    (row,) = cast("list[Json]", block["listed"])
    assert (row["date"], row["from_date"], row["limits"], row["hit"]) == (
        "2026-12-12",
        "2026-12-02",
        "inside",
        True,
    )


def station_pair(lead: int, miss: float, refresh: str = "2026-12-10T22:52:00+00:00") -> Pair:
    groups = {
        Grouping.STATION: "jl",
        Grouping.LEAD_DAY: str(lead),
        Grouping.MONTH: "2026-12",
        Grouping.DEPTH_BAND: "24 to 60 in",
    }
    return Pair("jl", day(lead + 10), 30.0 + miss, 30.0, groups, refresh)


def test_projection_numbers_carry_the_refresh_and_no_hit_share() -> None:
    pairs = [station_pair(1, 1.0), station_pair(1, -3.0, "2026-12-09T12:52:00+00:00")]
    pairs += [station_pair(10, 2.0), station_pair(2, 0.5)]
    block = question_block(Question.PROJECTION_STATIONS, Tally(pairs))
    assert block["all"] == {
        "pairs": 4,
        "left_out": {"glitch": 0, "timing_unsure": 0},
        "bias_in": 0.12,
        "typical_miss_in": 1.62,
        "worst_miss": {
            "miss_in": -3.0,
            "date": "2026-12-11",
            "refresh_utc": "2026-12-09T12:52:00+00:00",
        },
    }
    leads = cast("Json", cast("Json", block["by"])["lead_day"])
    assert list(leads) == ["1", "2", "10"]
    assert "listed" not in block


def test_a_group_of_only_left_out_pairs_has_no_numbers() -> None:
    glitched = dataclasses.replace(station_pair(1, 9.0), left_out=LeftOut.GLITCH)
    block = question_block(Question.PROJECTION_STATIONS, Tally([glitched]))
    assert block["all"] == {
        "pairs": 0,
        "left_out": {"glitch": 1, "timing_unsure": 0},
        "bias_in": None,
        "typical_miss_in": None,
        "worst_miss": None,
    }


def logged(today: dt.date) -> LogEntry:
    return LogEntry(f"{today}T22:52:00+00:00", today, today, {}, {})


def test_refreshes_missing_between_the_first_and_last_day_are_counted() -> None:
    per_day = {1: 1, 2: 2, 3: 1, 4: 0, 5: 3, 6: 1}
    entries = [logged(day(n)) for n, count in per_day.items() for _ in range(count)]
    # Dec 3 is one short and Dec 4 two; the first and last days may be partial.
    assert missing_refreshes(entries) == 3
    assert missing_refreshes([]) == 0


def test_the_retune_minimums_beside_the_counts_so_far() -> None:
    stations = [
        station_pair(lead, 0.0)
        for lead, count in ((1, 100), (2, 100), (3, 99))
        for _ in range(count)
    ]
    formula = [report_pair(5.0, 5.0, 2.0)] * 8 + [report_pair(10.0, 10.0, 2.0)] * 7
    tallies = {
        Question.PROJECTION_STATIONS: Tally(stations),
        Question.FORMULA: Tally(formula),
        Question.CARRY_FORWARD: Tally(formula[:7]),
    }
    entries = [logged(day(n)) for n in range(1, 31)]
    retune = retune_block(tallies, entries)
    assert retune["projection"] == {
        "winter_days": {"needed": 30, "have": 30, "met": True},
        "lead_day": {
            "1": {"needed": 100, "have": 100, "met": True},
            "2": {"needed": 100, "have": 100, "met": True},
            "3": {"needed": 100, "have": 99, "met": False},
        },
        "met": False,
    }
    assert retune["formula"] == {
        "usable_pairs": {"needed": 15, "have": 15, "met": True},
        "depth_bands": {"needed": 2, "have": 2, "met": True},
        "met": True,
    }
    assert retune["carry_forward"] == {
        "usable_pairs": {"needed": 8, "have": 7, "met": False},
        "met": False,
    }


def empty_inputs(station: str) -> Inputs:
    series = DailySeries({}, frozenset(), None, day(17))
    readings = Readings("2026-12-17T22:52:00+00:00", day(17), {station: series}, {}, {})
    return Inputs(readings, (), (), ())


def test_a_mountain_with_no_echo_station_has_no_echo_check() -> None:
    hood = dataclasses.replace(ST_HELENS, id="mt-hood")
    assert echo_block(empty_inputs("jl"), hood) == []


def test_an_echo_station_the_mountain_lacks_fails_loudly() -> None:
    with pytest.raises(ShapeError, match="ECHO_STATIONS names 'jl', not a station of mt-st-helens"):
        _ = echo_block(empty_inputs("pc"), ST_HELENS)
