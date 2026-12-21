"""The stations part's rules its schema cannot say: the lists are read by position,
so they must all hold the same days and the same hours."""

import gzip
from pathlib import Path
from typing import cast

import pytest

from pipeline.check import check_station_lists
from pipeline.contract_check import MISSING, WHOLE_PART, Mismatch
from pipeline.json_shape import ShapeError, as_object, parse_json
from pipeline.stations_check import RuleProblem, rule_problems

type Json = dict[str, object]

KEYS = ("jl", "pc", "sw", "sm", "sl", "sc", "sp")
# A real stations part, kept with the page's test data (src/lib/testing/refreshParts.ts).
STATIONS_PART = (
    Path(__file__).parents[2] / "src" / "lib" / "testing" / "stations-2026-12-20.json.gz"
)


def small_part() -> Json:
    """Three days (Dec 1 to the refresh's Pacific date, Dec 3) and three hours, from 10:00 UTC."""
    return {
        "refreshed_utc": "2026-12-03T13:00:00+00:00",
        "daily_from": "2026-12-01",
        "hourly_from_utc": "2026-12-03T10:00:00+00:00",
        "stations": {
            key: {
                "name": key,
                "elev": 3000,
                "triplet": f"{index}:WA:SNTL",
                "lat": 46.1,
                "lon": -122.1,
                "daily": {
                    name: [1, None, 3] for name in ("depth", "water", "precip_total", "high", "low")
                },
                "hourly": {
                    name: [None, 2, 2.5] for name in ("depth", "water", "precip_total", "temp")
                },
            }
            for index, key in enumerate(KEYS)
        },
    }


def lists(part: Json, key: str, kind: str) -> dict[str, list[object]]:
    stations = cast("dict[str, dict[str, dict[str, list[object]]]]", part["stations"])
    return stations[key][kind]


def test_a_part_whose_lists_line_up_breaks_no_rule() -> None:
    assert rule_problems(small_part()) == []


def test_a_daily_list_that_is_short_is_named_with_the_days_expected() -> None:
    part = small_part()
    _ = lists(part, "sw", "daily")["high"].pop()
    assert rule_problems(part) == [
        RuleProblem(
            "stations.sw.daily.high",
            "expected 3 values, one for each day from 2026-12-01 through 2026-12-03",
            "2 values",
        )
    ]


def test_the_daily_lists_end_on_the_refresh_s_pacific_date() -> None:
    """Refreshed at 05:00 UTC on Dec 3, it is still Dec 2 in Pacific time: two days, not three."""
    part = small_part() | {
        "refreshed_utc": "2026-12-03T05:00:00+00:00",
        "hourly_from_utc": "2026-12-03T02:00:00+00:00",
    }
    problems = rule_problems(part)
    assert len(problems) == 7 * 5
    assert problems[0].problem == (
        "expected 2 values, one for each day from 2026-12-01 through 2026-12-02"
    )


def test_an_hourly_list_that_is_short_is_named() -> None:
    part = small_part()
    _ = lists(part, "jl", "hourly")["depth"].pop()
    assert rule_problems(part) == [
        RuleProblem(
            "stations.jl.hourly.depth",
            "expected 3 values, as the longest hourly list holds: one for each hour",
            "2 values",
        )
    ]


def test_hourly_lists_with_nothing_in_them_are_refused() -> None:
    part = small_part()
    for key in KEYS:
        for values in lists(part, key, "hourly").values():
            values.clear()
    assert rule_problems(part) == [RuleProblem("stations", "expected an hourly reading", "none")]


def test_hourly_lists_that_run_past_the_refresh_are_refused() -> None:
    part = small_part() | {"hourly_from_utc": "2026-12-03T12:00:00+00:00"}
    assert rule_problems(part) == [
        RuleProblem(
            "hourly_from_utc",
            "the hourly lists run to 2026-12-03T14:00:00+00:00, after the refresh",
            "2026-12-03T12:00:00+00:00",
        )
    ]


def test_the_hourly_lists_must_end_at_an_hour_some_station_sent() -> None:
    part = small_part()
    for key in KEYS:
        for values in lists(part, key, "hourly").values():
            values[-1] = None
    assert rule_problems(part) == [
        RuleProblem(
            "stations",
            "the hourly lists must end at the newest hour any station sent",
            "no value in the last hour",
        )
    ]


def test_a_time_that_is_not_one_fails() -> None:
    with pytest.raises(ValueError, match="Invalid isoformat string"):
        _ = rule_problems(small_part() | {"refreshed_utc": "this morning"})
    with pytest.raises(ValueError, match="hourly_from_utc has no time zone"):
        _ = rule_problems(small_part() | {"hourly_from_utc": "2026-12-03T10:00:00"})


def test_a_part_that_is_not_the_part_s_shape_fails() -> None:
    with pytest.raises(ShapeError, match="expected an object"):
        _ = rule_problems([])
    with pytest.raises(ShapeError, match=r"stations\.jl: missing hourly"):
        _ = rule_problems(small_part() | {"stations": {"jl": {"daily": dict[str, object]()}}})


# msh-check's named check (check.py): the same rules, as mismatches that hold the part.
def stations_part() -> Json:
    text = gzip.decompress(STATIONS_PART.read_bytes())
    return as_object(parse_json(text, str(STATIONS_PART)), str(STATIONS_PART))


def test_the_station_lists_check_names_each_list_out_of_line() -> None:
    assert check_station_lists(stations_part()) == ()
    short = stations_part()
    _ = lists(short, "sw", "daily")["low"].pop()
    assert check_station_lists(short) == (
        Mismatch(
            "stations.sw.daily.low",
            "80 values",
            "expected 81 values, one for each day from 2026-10-01 through 2026-12-20",
        ),
    )


def test_a_stations_part_whose_times_cannot_be_read_is_held() -> None:
    (mismatch,) = check_station_lists(stations_part() | {"refreshed_utc": "this morning"})
    assert (mismatch.path, mismatch.found) == (WHOLE_PART, MISSING)
    assert "its lists could not be checked: Invalid isoformat string" in mismatch.problem
