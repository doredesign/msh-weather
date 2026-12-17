"""The scorecard's projection pairs: stations, sno-parks and the weather models (plan 10)."""

import dataclasses
import datetime as dt

import pytest

from pipeline.mountain import Estimate, Formula, Mountain, Outcome, Park, Term
from pipeline.mountain_read import config_path, read_mountain
from pipeline.report_settings import Way
from pipeline.score_inputs import DailySeries, LogEntry, ParkLog, ParkRow, Readings, glitch_dates
from pipeline.score_projection import (
    model_pairs,
    one_day_change,
    park_projection_pairs,
    station_projection_pairs,
)
from pipeline.score_reports import ForecastIssue, ModelDay, ScoredReport
from pipeline.score_settings import Gap, Grouping, LeftOut

JUNE_LAKE = Estimate(
    fit="test",
    parts=((Formula((Term("jl", 1.0),), 0.0, 1, 1.0),),),
    outcomes=(Outcome((0,), "June Lake", 5),),
)
MOUNTAIN: Mountain = dataclasses.replace(
    read_mountain(config_path("mt-st-helens")),
    parks=(Park("marble", "Marble Mountain Sno-Park", "marble", 2700, JUNE_LAKE),),
)
TODAY = dt.date(2026, 12, 17)


def day(number: int) -> dt.date:
    return dt.date(2026, 12, number)


def readings(jl: dict[int, float]) -> Readings:
    """June Lake's readings; the sno-park's formula is June Lake's depth exactly."""
    values = {day(number): value for number, value in jl.items()}
    series = DailySeries(values, glitch_dates(values), day(1), TODAY)
    by_date = {date: {"jl": value} for date, value in values.items()}
    return Readings("2026-12-17T22:52:00+00:00", TODAY, {"jl": series}, {"marble": series}, by_date)


def entry(
    refresh_utc: str,
    station_rows: dict[int, float] | None = None,
    park_rows: dict[int, tuple[float, float]] | None = None,
    way: Way = Way.FORMULA,
) -> LogEntry:
    """A logged refresh; park_rows maps a day to its (depth, NWS mean temperature)."""
    moment = dt.datetime.fromisoformat(refresh_utc)
    today = (moment - dt.timedelta(hours=8)).date()
    park = ParkLog(
        "June Lake",
        way,
        tuple(ParkRow(day(n), depth, tmean) for n, (depth, tmean) in (park_rows or {}).items()),
    )
    stations = {"jl": tuple((day(n), depth) for n, depth in (station_rows or {}).items())}
    return LogEntry(refresh_utc, moment.date(), today, {"marble": park}, stations)


EVENING = "2026-12-10T22:52:00+00:00"  # 2:52 PM on Dec 10, Pacific
MORNING = "2026-12-10T12:52:00+00:00"  # 4:52 AM on Dec 10, Pacific
FLAT = dict.fromkeys(range(1, 17), 20.0)


def test_a_station_row_is_scored_against_the_reading_that_ends_its_day() -> None:
    logged = entry(EVENING, {10: 19.0, 11: 18.0, 12: 21.0, 17: 25.0})
    pairs = station_projection_pairs(readings(FLAT), [logged]).pairs
    rows = [(p.date, p.groups[Grouping.LEAD_DAY], p.ours, p.actual) for p in pairs]
    # A reading dated Dec 17 is the depth at midnight tonight (Q-0021): not in yet.
    # The refresh's own date is lead day 1.
    assert rows == [
        (day(10), "1", 19.0, 20.0),
        (day(11), "2", 18.0, 20.0),
        (day(12), "3", 21.0, 20.0),
    ]
    assert pairs[0].refresh_utc == EVENING


def test_two_refreshes_projecting_the_same_date_make_two_pairs() -> None:
    entries = [entry(MORNING, {10: 18.0}), entry(EVENING, {10: 19.5})]
    pairs = station_projection_pairs(readings(FLAT), entries).pairs
    assert [(p.refresh_utc, p.date, p.ours) for p in pairs] == [
        (MORNING, day(10), 18.0),
        (EVENING, day(10), 19.5),
    ]


def test_station_gaps_glitches_and_last_season_are_counted() -> None:
    values = {n: 20.0 for n in range(1, 17) if n != 12}
    values[14] = 50.0
    logged = entry(EVENING, {12: 20.0, 14: 20.0})
    last_season = dataclasses.replace(
        entry("2026-03-01T22:52:00+00:00"), stations={"jl": ((dt.date(2026, 3, 1), 40.0),)}
    )
    tally = station_projection_pairs(readings(values), [last_season, logged])
    assert [(p.date, p.left_out) for p in tally.pairs] == [(day(14), LeftOut.GLITCH)]
    assert (tally.gaps[Gap.NO_READING], tally.not_this_season) == (1, 1)


def test_a_sno_park_row_is_scored_against_a_report_the_same_day() -> None:
    logged = entry(EVENING, park_rows={10: (9.0, 30.0), 11: (12.0, 30.0)}, way=Way.REPORT)
    reports = [
        ScoredReport("forest_service", "marble", day(11), 8.0, 2.0),
        ScoredReport("observation", "marble", day(11), 6.0, 1.0),
        ScoredReport("forest_service", "marble", day(14), 8.0, 2.0),  # no row for Dec 14
    ]
    tally = park_projection_pairs([logged], reports)
    rows = [
        (
            p.groups[Grouping.SOURCE],
            p.groups[Grouping.WAY],
            p.groups[Grouping.LEAD_DAY],
            p.miss,
            p.hit,
        )
        for p in tally.pairs
    ]
    assert rows == [
        ("forest_service", Way.REPORT, "2", 4.0, False),
        ("observation", Way.REPORT, "2", 6.0, False),
    ]
    assert sum(tally.gaps.values()) == 0


@pytest.mark.parametrize(
    ("weather", "change"),
    [
        pytest.param((10.0, 2.0, 0.2, 30.0), 1.2, id="cold snow settles to 60%"),
        pytest.param((10.0, 0.0, 1.0, 40.0), -3.0, id="warm rain: 2 in of melt and 1 in per inch"),
        pytest.param((1.0, 0.0, 1.0, 40.0), -1.0, id="never below bare ground"),
        pytest.param((10.0, 1.0, 1.1, 32.0), 0.3, id="snowy days keep 30% of the rain"),
    ],
)
def test_one_day_change_is_update_pys_rule(
    weather: tuple[float, float, float, float], change: float
) -> None:
    start, snow_in, precip_in, tmean_f = weather
    assert one_day_change(start, snow_in, precip_in, tmean_f) == change


def test_a_models_snow_is_scored_against_the_formulas_change_that_day() -> None:
    # Dec 11's change runs from the reading ending Dec 10 to the one ending Dec 11.
    jl = {**FLAT, 11: 21.5}
    logged = entry(EVENING, park_rows={10: (20.0, 30.0), 11: (20.0, 30.0)})
    issue = ForecastIssue(
        day(10),
        (
            ModelDay("marble", day(11), "gfs", 2.0, 0.2),
            ModelDay("marble", day(11), "ifs", 0.0, 0.0),
            ModelDay("marble", day(17), "gfs", 2.0, 0.2),  # its change ends tonight: not in yet
        ),
    )
    tally = model_pairs(readings(jl), MOUNTAIN, [logged], [issue])
    rows = [
        (p.groups[Grouping.MODEL], p.groups[Grouping.LEAD_DAY], p.ours, p.actual)
        for p in tally.pairs
    ]
    assert rows == [("gfs", "2", 1.2, 1.5), ("ifs", "2", 0.0, 1.5)]
    assert tally.pairs[0].groups[Grouping.METHOD] == "June Lake"


def test_the_latest_refresh_of_the_issue_date_gives_the_temperature() -> None:
    cold = entry(MORNING, park_rows={11: (20.0, 30.0)})
    warm = entry(EVENING, park_rows={11: (20.0, 40.0)})
    issue = ForecastIssue(day(10), (ModelDay("marble", day(11), "gfs", 0.0, 0.0),))
    (pair,) = model_pairs(readings(FLAT), MOUNTAIN, [warm, cold], [issue]).pairs
    assert (pair.refresh_utc, pair.ours) == (EVENING, -2.0)


def test_no_temperature_and_no_formula_are_gaps() -> None:
    logged = entry(EVENING, park_rows={11: (20.0, 30.0)})
    jl = {n: 20.0 for n in range(1, 17) if n != 13}
    issues = [
        ForecastIssue(day(9), (ModelDay("marble", day(10), "gfs", 0.0, 0.0),)),  # no refresh logged
        ForecastIssue(
            day(10),
            (
                ModelDay("marble", day(12), "gfs", 0.0, 0.0),  # no row for Dec 12
                ModelDay("marble", day(13), "gfs", 0.0, 0.0),  # ends on Dec 13, missing
                ModelDay("marble", day(14), "gfs", 0.0, 0.0),  # starts on Dec 13, missing
            ),
        ),
    ]
    tally = model_pairs(readings(jl), MOUNTAIN, [logged], issues)
    assert tally.pairs == []
    assert (tally.gaps[Gap.NO_TEMPERATURE], tally.gaps[Gap.NO_FORMULA]) == (2, 2)


def test_a_model_day_over_a_glitch_is_left_out() -> None:
    jl = {**FLAT, 12: 45.0}
    logged = entry(EVENING, park_rows={12: (20.0, 30.0), 13: (20.0, 30.0)})
    issue = ForecastIssue(
        day(10),
        (
            ModelDay("marble", day(12), "gfs", 0.0, 0.0),  # ends on the glitch
            ModelDay("marble", day(13), "gfs", 0.0, 0.0),  # starts on it
        ),
    )
    pairs = model_pairs(readings(jl), MOUNTAIN, [logged], [issue]).pairs
    assert [p.left_out for p in pairs] == [LeftOut.GLITCH, LeftOut.GLITCH]
