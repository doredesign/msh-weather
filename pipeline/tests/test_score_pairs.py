"""The scorecard's report pairs and the rules for messy data (plan 10)."""

import dataclasses
import datetime as dt
import json
from pathlib import Path
from typing import cast

import pytest

from pipeline.json_shape import ShapeError
from pipeline.mountain import Estimate, Formula, Mountain, Outcome, Park, Term
from pipeline.mountain_read import config_path, read_mountain
from pipeline.park_depth import Report
from pipeline.park_estimate import estimate_depth
from pipeline.reports import merge, write_log
from pipeline.score_inputs import Readings, glitch_dates, read_readings
from pipeline.score_pairs import (
    carry_forward_pairs,
    depth_band,
    echo_checks,
    formula_pairs,
    method_on,
)
from pipeline.score_reports import (
    ScoredReport,
    read_observations,
    read_scored_reports,
    rounding_of,
)
from pipeline.score_settings import Gap, Grouping, LeftOut, Limits, Rounding

ST_HELENS = read_mountain(config_path("mt-st-helens"))
# One sno-park whose formula is June Lake's depth exactly, so every formula
# value below is the reading itself.
JUNE_LAKE = Estimate(
    fit="test",
    parts=((Formula((Term("jl", 1.0),), 0.0, 1, 1.0),),),
    outcomes=(Outcome((0,), "June Lake", 5),),
)
MOUNTAIN: Mountain = dataclasses.replace(
    ST_HELENS, parks=(Park("marble", "Marble Mountain Sno-Park", "marble", 2700, JUNE_LAKE),)
)
REFRESH = "2026-12-17T22:52:00+00:00"  # 2:52 PM on Dec 17, Pacific
FS = "forest_service"
MSHI = "mshi"
FS_URL = "https://www.fs.usda.gov/r06/giffordpinchot/recreation/sno-park-marble-mountain"
SEASON_DAYS = range(1, 18)  # Dec 1 to today, Dec 17

type Json = dict[str, object]


def day(number: int) -> dt.date:
    return dt.date(2026, 12, number)


def data_json(readings: dict[str, dict[int, float]], mountain: Mountain = MOUNTAIN) -> Json:
    """A data.json as update.py writes it: station series and the formula over them."""
    days = sorted({number for values in readings.values() for number in values})
    stations = {
        s.key: {"series": [[str(day(n)), v] for n, v in sorted(readings.get(s.key, {}).items())]}
        for s in mountain.stations
    }
    parks: Json = {}
    for park in mountain.parks:
        series: list[list[object]] = []
        for number in days:
            depths = {key: values[number] for key, values in readings.items() if number in values}
            found = estimate_depth(park.estimate, depths)
            if found is not None:
                series.append([str(day(number)), round(found.depth_in, 1)])
        parks[park.key] = {"series": series}
    return {"generated_utc": REFRESH, "stations": stations, "parks": parks}


def june_lake(**by_day: float) -> Readings:
    """Readings with June Lake's depth on the days given as d1=..., d2=..."""
    values = {int(name[1:]): value for name, value in by_day.items()}
    return read_readings(data_json({"jl": values}), MOUNTAIN)


def steady(depth: float, days: range = SEASON_DAYS) -> Readings:
    return june_lake(**{f"d{number}": depth for number in days})


def scored(source: str, number: int, depth_in: float, half_width_in: float = 2.0) -> ScoredReport:
    return ScoredReport(source, "marble", day(number), depth_in, half_width_in)


@pytest.mark.parametrize(
    ("phrase", "rounding"),
    [
        ("about a foot", Rounding.WORDS_OR_FEET),
        ("two feet of snow", Rounding.WORDS_OR_FEET),
        ("1.5 ft at the sno-park", Rounding.WORDS_OR_FEET),
        ("about 8 inches", Rounding.INCHES),
        ('8" of snow at Marble Mountain', Rounding.INCHES),
        ("an 8-inch base", Rounding.INCHES),
    ],
)
def test_a_report_is_rounded_by_how_it_was_written(phrase: str, rounding: Rounding) -> None:
    assert rounding_of(phrase, "test") is rounding


def test_a_phrase_with_no_amount_fails_loudly() -> None:
    with pytest.raises(ShapeError, match="no amount in the phrase 'deep snow'"):
        _ = rounding_of("deep snow", "test")


def test_a_rounded_report_counts_as_a_hit() -> None:
    log = {
        "reports": [
            {
                "source": FS,
                "park": "marble",
                "date": "2026-12-05",
                "depth_in": 12,
                "phrase": "about a foot",
                "url": FS_URL,
            },
            {
                "source": FS,
                "park": "marble",
                "date": "2026-12-08",
                "depth_in": 13,
                "phrase": "about 13 inches",
                "url": FS_URL,
            },
        ]
    }
    reports = read_scored_reports(log, MOUNTAIN)
    pairs = formula_pairs(steady(10.0), MOUNTAIN, reports).pairs
    # "a foot" may be 9 to 15 in, so 10 is a hit; "13 inches" may be 11 to 15, so 10 is not.
    assert [(p.miss, p.half_width_in, p.hit) for p in pairs] == [
        (-2.0, 3.0, True),
        (-3.0, 2.0, False),
    ]


def test_a_report_whose_day_matters_more_than_its_rounding_is_timing_unsure() -> None:
    # The Institute's report of Dec 10: about a foot, while the formula said
    # 2.3 in that day and 12.8 the next.
    readings = june_lake(d9=2.0, d10=2.3, d11=12.8, d12=12.5)
    report = scored(MSHI, 10, 12.0, half_width_in=3.0)
    (pair,) = formula_pairs(readings, MOUNTAIN, [report]).pairs
    assert (pair.ours, pair.actual, pair.left_out) == (2.3, 12.0, LeftOut.TIMING_UNSURE)


def test_peters_measurement_is_never_timing_unsure_and_meets_the_formula_at_its_hour() -> None:
    # Dec 16 at noon, 6 in, snow falling (observations.json): the formula went
    # from 4 in at midnight starting the day to 10 in at midnight ending it.
    # A report on that swing would be timing unsure; a measurement's time is
    # known, so it is scored against the formula halfway between (Q-0022).
    readings = june_lake(d15=4.0, d16=10.0, d17=10.0)
    measured = ScoredReport("observation", "marble", day(16), 6.0, 1.0, hour=12.0)
    (pair,) = formula_pairs(readings, MOUNTAIN, [measured]).pairs
    assert (pair.ours, pair.actual, pair.left_out) == (7.0, 6.0, None)


def test_a_measurement_over_a_glitch_is_still_left_out() -> None:
    readings = june_lake(d13=10.0, d14=10.0, d15=40.0, d16=10.0)
    measured = ScoredReport("observation", "marble", day(16), 10.0, 1.0, hour=8.0)
    (pair,) = formula_pairs(readings, MOUNTAIN, [measured]).pairs
    assert pair.left_out == LeftOut.GLITCH


def test_a_measurement_today_waits_for_tonights_reading() -> None:
    readings = june_lake(d15=4.0, d16=10.0)
    measured = ScoredReport("observation", "marble", day(17), 10.0, 1.0, hour=9.0)
    tally = formula_pairs(readings, MOUNTAIN, [measured])
    # Not a gap either: a later refresh scores it once the reading is in.
    assert (tally.pairs, sum(tally.gaps.values())) == ([], 0)


def test_a_measurement_carried_forward_meets_the_formula_at_both_hours() -> None:
    readings = june_lake(d13=0.0, d14=8.0, d15=8.0, d16=20.0)
    earlier = ScoredReport("observation", "marble", day(14), 5.0, 1.0, hour=6.0)  # formula 2.0
    later = ScoredReport("observation", "marble", day(16), 15.0, 1.0, hour=18.0)  # formula 17.0
    (pair,) = carry_forward_pairs(readings, MOUNTAIN, [earlier, later]).pairs
    assert (pair.ours, pair.actual, pair.left_out) == (20.0, 15.0, None)


def test_a_report_on_a_quiet_day_is_not_timing_unsure() -> None:
    readings = june_lake(d9=10.0, d10=11.0, d11=12.0)
    (pair,) = formula_pairs(readings, MOUNTAIN, [scored(MSHI, 10, 12.0, 3.0)]).pairs
    assert pair.left_out is None


def test_one_report_seen_by_ten_refreshes_makes_one_pair(tmp_path: Path) -> None:
    report = Report(FS, "marble", day(14), 8.0, 'about 8" of snow', FS_URL)
    entries = merge([], [report], "2026-12-14T13:00:00Z")
    for refresh in range(2, 11):
        entries = merge(entries, [report], f"2026-12-{14 + refresh // 2}T13:00:00Z")
    log_path = tmp_path / "reported_depths.json"
    write_log(log_path, entries)
    log = cast("object", json.loads(log_path.read_text(encoding="utf-8")))
    pairs = formula_pairs(steady(9.0), MOUNTAIN, read_scored_reports(log, MOUNTAIN)).pairs
    assert [(p.date, p.groups[Grouping.SOURCE]) for p in pairs] == [(day(14), FS)]


def test_a_source_that_echoes_june_lake_is_flagged_and_its_pairs_kept() -> None:
    readings = june_lake(**{f"d{n}": 10.0 + n for n in range(1, 17)})
    echoing = [scored(FS, n, 10.0 + n) for n in range(2, 8)]
    measured = [scored(MSHI, n, 3.0) for n in range(2, 8)]
    echoes = echo_checks(readings, [*echoing, *measured], "jl")
    assert [(e.source, e.reports, e.within, e.flagged) for e in echoes] == [
        (FS, 6, 6, True),
        (MSHI, 6, 0, False),
    ]
    assert len(formula_pairs(readings, MOUNTAIN, echoing).pairs) == 6


def test_a_source_with_too_few_reports_is_not_flagged() -> None:
    echoes = echo_checks(steady(10.0), [scored(FS, n, 10.0) for n in range(2, 6)], "jl")
    assert [(e.reports, e.share, e.flagged) for e in echoes] == [(4, 1.0, False), (0, None, False)]


def test_a_spike_up_and_back_is_dropped_as_a_glitch() -> None:
    readings = june_lake(d4=10.0, d5=40.0, d6=11.0, d7=13.0, d8=0.0, d9=13.0)
    assert readings.stations["jl"].glitches == {day(5), day(8)}
    assert readings.parks["marble"].glitches == {day(5), day(8)}
    (pair,) = formula_pairs(readings, MOUNTAIN, [scored(FS, 5, 10.0)]).pairs
    assert pair.left_out is LeftOut.GLITCH


def test_a_storm_that_stays_is_not_a_glitch() -> None:
    # Day 2's 20 in of new snow is still there the next day: real. Day 4 sits
    # 12.1 in below day 3 and 15.1 in below day 5: a dip and back, a glitch.
    values = {day(1): 10.0, day(2): 30.0, day(3): 27.0, day(4): 14.9, day(5): 30.0}
    assert glitch_dates(values) == {day(4)}
    # A jump of exactly the limit is kept.
    assert glitch_dates({day(1): 10.0, day(2): 22.0, day(3): 10.0}) == frozenset()


def test_missing_formula_days_are_gaps_and_last_season_is_counted_apart() -> None:
    readings = june_lake(d1=5.0, d2=5.0, d4=6.0)
    reports = [
        scored(FS, 3, 5.0),  # in the season, no reading that day: a gap
        ScoredReport(FS, "marble", dt.date(2026, 3, 1), 40.0, 2.0),  # last season
        scored(FS, 17, 6.0),  # today: its reading is not in yet
    ]
    tally = formula_pairs(readings, MOUNTAIN, reports)
    assert (tally.pairs, tally.gaps[Gap.NO_FORMULA], tally.not_this_season) == ([], 1, 1)


def test_a_report_is_carried_forward_to_the_next_one() -> None:
    readings = june_lake(**{f"d{n}": float(n) for n in range(1, 17)})
    reports = [
        scored(FS, 2, 6.0),
        scored(MSHI, 2, 8.0),  # the same date: carried as their mean, 7 in
        scored(FS, 6, 12.0, 3.0),
        scored(FS, 16, 10.0),
    ]
    pairs = carry_forward_pairs(readings, MOUNTAIN, reports).pairs
    rows = [(p.from_date, p.date, p.ours, p.actual, p.groups[Grouping.LIMITS]) for p in pairs]
    assert rows == [
        (day(2), day(6), 11.0, 12.0, Limits.INSIDE),  # 7 + (6 - 2)
        (day(6), day(16), 22.0, 10.0, Limits.OUTSIDE),  # 10 days old and 10 in of change
    ]
    assert pairs[0].hit is True


def test_a_carried_report_is_never_below_zero_and_gaps_are_counted() -> None:
    readings = june_lake(d1=20.0, d2=2.0, d3=1.0, d5=0.0, d6=0.0)
    reports = [scored(FS, 1, 4.0), scored(FS, 3, 0.0), scored(FS, 4, 0.0), scored(FS, 6, 0.0)]
    tally = carry_forward_pairs(readings, MOUNTAIN, reports)
    assert [(p.ours, p.left_out) for p in tally.pairs] == [(0.0, LeftOut.TIMING_UNSURE)]
    # Dec 4 has no reading, so neither carrying to it nor from it can be worked out.
    assert tally.gaps[Gap.NO_FORMULA] == 2


def test_the_method_comes_from_that_days_readings() -> None:
    park = ST_HELENS.parks[0]
    both = read_readings(
        data_json({"jl": {1: 30.0, 2: 30.0}, "pc": {1: 2.0}}, ST_HELENS), ST_HELENS
    )
    assert method_on(park, both, day(1)) == "June Lake + Pepper Creek"
    assert method_on(park, both, day(2)) == "June Lake only"
    with pytest.raises(ShapeError, match=r"parks\.marble: a formula value on 2026-12-03"):
        _ = method_on(park, both, day(3))


def test_depth_bands() -> None:
    assert [depth_band(d) for d in (0.0, 5.9, 6.0, 30.0, 80.0)] == [
        "0 to 6 in",
        "0 to 6 in",
        "6 to 24 in",
        "24 to 60 in",
        "60 in and up",
    ]


def test_observations_score_as_their_own_source_with_a_tight_range() -> None:
    observations = {
        "observations": [
            {"date": "2026-12-16", "time": "12:00", "place": "marble", "snow_depth_in": 6}
        ]
    }
    assert read_observations(observations, MOUNTAIN) == [
        ScoredReport("observation", "marble", day(16), 6.0, 1.0, hour=12.0)
    ]


@pytest.mark.parametrize(
    ("entry", "message"),
    [
        ({"date": "2026-12-16", "place": "the summit", "snow_depth_in": 6}, "not one of"),
        ({"date": "2026-12-16", "place": "marble", "snow_depth_in": -1}, "below zero"),
        ({"date": "Dec 16", "place": "marble", "snow_depth_in": 6}, "is not a date"),
        (
            {"date": "2026-12-16", "time": "noon", "place": "marble", "snow_depth_in": 6},
            "is not a time",
        ),
        (
            {"date": "2026-12-16", "time": "24:00", "place": "marble", "snow_depth_in": 6},
            "is not a time",
        ),
    ],
)
def test_a_bad_observation_fails_loudly(entry: Json, message: str) -> None:
    with pytest.raises(ShapeError, match=message):
        _ = read_observations({"observations": [entry]}, MOUNTAIN)
