"""The fetch of SNOTEL station readings, on two answers NRCS AWDB gave on 2026-12-20.

fixtures/stations/ holds them as they came (gzipped so the commit hook's
Prettier leaves their bytes alone): seven stations, daily since 2026-10-01 and
hourly from 2026-12-06 00:00 PST, fetched at 08:47 PST in a storm. They carry
the mess the fetch must pass on untouched: long gaps in June Lake's hourly
depth, newest daily values not yet filled in, and Surprise Lakes' depth going
32, 84, 7.
"""

import datetime as dt
import gzip
import json
import logging
from dataclasses import dataclass
from pathlib import Path
from typing import cast
from urllib.parse import parse_qs, urlsplit

import pytest

from pipeline.json_shape import ShapeError
from pipeline.mountain_read import config_path, read_mountain
from pipeline.station_readings import Days, Fetch, Hours, fetch_station_readings, with_retries
from pipeline.station_settings import AWDB_DATA_URL, Duration, Element
from pipeline.web import SourceError

SAVED = Path(__file__).parent / "fixtures" / "stations"
ST_HELENS = read_mountain(config_path("mt-st-helens"))
ALL_SEVEN = (*ST_HELENS.stations, *ST_HELENS.context_stations)
PST = dt.timezone(dt.timedelta(hours=-8))
SEASON = Days(dt.date(2026, 10, 1), dt.date(2026, 12, 20))
# The saved hourly answer's own window: Dec 6, 00:00 PST to the fetch at 08:47 PST on Dec 20.
TWO_WEEKS = Hours(
    dt.datetime(2026, 12, 6, 0, tzinfo=PST), dt.datetime(2026, 12, 20, 8, 47, tzinfo=PST)
)
DAILY = ("SNWD", "WTEQ", "PREC", "TMAX", "TMIN")
HOURLY = ("SNWD", "WTEQ", "PREC", "TOBS")

type Json = dict[str, object]


def pst(day: int, hour: int) -> dt.datetime:
    """An hour of December 2026 in Pacific Standard Time, as the moment in UTC."""
    return dt.datetime(2026, 12, day, hour, tzinfo=PST).astimezone(dt.UTC)


def rows(body: object) -> list[Json]:
    return cast("list[Json]", body)


def saved_answer(duration: str) -> list[Json]:
    name = f"awdb-{duration.lower()}-7.json.gz"
    return rows(cast("object", json.loads(gzip.decompress((SAVED / name).read_bytes()))))


class SavedAwdb:
    """NRCS AWDB's data endpoint, answering from the saved answers.

    Like the service, it answers only the stations, elements and window a
    request names, and leaves out a value the station did not send. `urls`
    lists what was asked.
    """

    def __init__(self) -> None:
        self.urls: list[str] = []

    def __call__(self, url: str) -> bytes:
        self.urls.append(url)
        asked = {name: values[0] for name, values in parse_qs(urlsplit(url).query).items()}
        triplets, elements = asked["stationTriplets"].split(","), asked["elements"].split(",")
        begin, end = asked["beginDate"], asked["endDate"]
        return json.dumps(
            [
                station
                | {
                    "data": [
                        # AWDB's times sort as text, so the window is a comparison of text.
                        block
                        | {
                            "values": [
                                v for v in rows(block["values"]) if begin <= str(v["date"]) <= end
                            ]
                        }
                        for block in rows(station["data"])
                        if cast("Json", block["stationElement"])["elementCode"] in elements
                    ]
                }
                for station in saved_answer(asked["duration"])
                if station["stationTriplet"] in triplets
            ]
        ).encode()


def answering(body: object) -> Fetch:
    """A service that gives one fixed answer, whatever is asked."""

    def fixed(_: str) -> bytes:
        return json.dumps(body).encode()

    return fixed


def one_station(values: list[Json], code: str = "SNWD") -> list[Json]:
    block: Json = {"stationElement": {"elementCode": code}, "values": values}
    return [{"stationTriplet": "553:WA:SNTL", "data": [block]}]


JUNE_LAKE = ST_HELENS.stations[:1]
NO_ZONE = dt.datetime(2026, 12, 1)  # noqa: DTZ001 (a moment with no time zone is the point)
THREE_DAYS = Days(dt.date(2026, 12, 1), dt.date(2026, 12, 3))


def test_one_request_names_the_stations_elements_and_window() -> None:
    awdb = SavedAwdb()
    _ = fetch_station_readings(awdb, ALL_SEVEN, DAILY, SEASON)
    (url,) = awdb.urls
    assert url.startswith(f"{AWDB_DATA_URL}?")
    assert parse_qs(urlsplit(url).query) == {
        "stationTriplets": [
            "553:WA:SNTL,1104:WA:SNTL,1012:WA:SNTL,776:WA:SNTL,804:WA:SNTL,748:WA:SNTL,777:WA:SNTL"
        ],
        "elements": ["SNWD,WTEQ,PREC,TMAX,TMIN"],
        "duration": ["DAILY"],
        "beginDate": ["2026-10-01"],
        "endDate": ["2026-12-20"],
    }


def test_an_hourly_request_is_made_in_pacific_standard_time() -> None:
    """AWDB's hourly times are PST with no offset, so a window in UTC is asked for in PST."""
    awdb = SavedAwdb()
    window = Hours(
        dt.datetime(2026, 12, 19, 8, 5, tzinfo=dt.UTC),
        dt.datetime(2026, 12, 20, 16, 47, tzinfo=dt.UTC),
    )
    readings = fetch_station_readings(awdb, JUNE_LAKE, [Element.TEMP], window)
    asked = parse_qs(urlsplit(awdb.urls[0]).query)
    assert (asked["duration"], asked["beginDate"], asked["endDate"]) == (
        ["HOURLY"],
        ["2026-12-19 00:00"],
        ["2026-12-20 08:00"],
    )
    assert readings.duration is Duration.HOURLY
    assert readings.times[0] == dt.datetime(2026, 12, 19, 8, tzinfo=dt.UTC)
    assert readings.times[-1] == dt.datetime(2026, 12, 20, 16, tzinfo=dt.UTC)
    assert len(readings.times) == 33


def test_daily_readings_hold_every_station_element_and_day() -> None:
    readings = fetch_station_readings(SavedAwdb(), ALL_SEVEN, DAILY, SEASON)
    assert readings.duration is Duration.DAILY
    assert readings.times[0] == dt.date(2026, 10, 1)
    assert readings.times[-1] == dt.date(2026, 12, 20)
    assert len(readings.times) == 81
    assert sorted(readings.values) == ["jl", "pc", "sc", "sl", "sm", "sp", "sw"]
    lists = [values for station in readings.values.values() for values in station.values()]
    assert len(lists) == 7 * 5
    assert {len(values) for values in lists} == {81}
    assert [sorted(station) for station in readings.values.values()] == [sorted(DAILY)] * 7


def test_a_newest_daily_value_not_yet_filled_in_is_none() -> None:
    """Fetched Dec 20: June Lake's depth stops at Dec 17 while its precipitation runs to Dec 19."""
    readings = fetch_station_readings(SavedAwdb(), ALL_SEVEN, DAILY, SEASON)
    june_lake = readings.values["jl"]
    assert june_lake["SNWD"][-7:] == (12, 14, 19, 16, None, None, None)
    assert june_lake["PREC"][-4:] == (40.7, 42.6, 43.2, None)
    assert june_lake["TMAX"][-5:] == (34.2, 37.4, 38.3, 34.2, None)


def test_gaps_in_hourly_depth_are_none_and_never_dropped() -> None:
    """June Lake sent 204 hourly depths of 345 in the storm; the other elements kept coming."""
    readings = fetch_station_readings(SavedAwdb(), ALL_SEVEN, HOURLY, TWO_WEEKS)
    june_lake = readings.values["jl"]
    assert len(readings.times) == 345
    assert {code: len(values) for code, values in june_lake.items()} == dict.fromkeys(HOURLY, 345)
    assert sum(value is not None for value in june_lake["SNWD"]) == 204
    assert sum(value is not None for value in june_lake["TOBS"]) == 344
    assert june_lake["SNWD"][-3:] == (24, None, None)


def test_a_spike_and_a_wrong_depth_come_back_as_sent() -> None:
    """Surprise Lakes went 32, 84, 7 on Dec 17 to 18. Nothing here judges a reading."""
    readings = fetch_station_readings(SavedAwdb(), ALL_SEVEN, HOURLY, TWO_WEEKS)
    depth = dict(zip(readings.times, readings.values["sl"][Element.DEPTH], strict=True))
    sent = [depth[pst(17, 0)], depth[pst(17, 21)], depth[pst(18, 0)], depth[pst(18, 3)]]
    assert sent == [32, 84, 7, 7]
    assert depth[pst(17, 20)] is None
    # It has sent no depth since, and that silence is kept too.
    assert max(time for time, value in depth.items() if value is not None) == pst(18, 3)


@pytest.mark.parametrize("key", ["jl", "sw"])
@pytest.mark.parametrize("code", ["SNWD", "WTEQ", "PREC"])
def test_a_daily_value_is_the_reading_at_the_end_of_its_day(key: str, code: str) -> None:
    """Recorded 2026-12-20 (and Q-0021): the daily value dated d is the hourly reading at
    00:00 PST on d + 1, wherever the station sent both."""
    daily = fetch_station_readings(SavedAwdb(), ALL_SEVEN, DAILY, SEASON)
    hourly = fetch_station_readings(SavedAwdb(), ALL_SEVEN, HOURLY, TWO_WEEKS)
    by_day = dict(zip(daily.times, daily.values[key][code], strict=True))
    by_hour = dict(zip(hourly.times, hourly.values[key][code], strict=True))
    days = [dt.date(2026, 12, day) for day in range(15, 20)]
    midnights = [
        dt.datetime.combine(day + dt.timedelta(days=1), dt.time(0), PST).astimezone(dt.UTC)
        for day in days
    ]
    assert [by_day[day] for day in days] == [by_hour[midnight] for midnight in midnights]
    assert by_day[dt.date(2026, 12, 15)] is not None


def test_any_stations_and_any_window_can_be_asked() -> None:
    """Plan 13 asks for the estimate's six stations only, over about 90 days."""
    awdb = SavedAwdb()
    end = dt.datetime(2026, 12, 20, 16, tzinfo=dt.UTC)
    window = Hours(end - dt.timedelta(days=90), end)
    readings = fetch_station_readings(awdb, ST_HELENS.stations, ["TOBS", "PREC", "WTEQ"], window)
    assert len(awdb.urls) == 1
    assert sorted(readings.values) == ["jl", "pc", "sc", "sl", "sm", "sw"]
    assert len(readings.times) == 90 * 24 + 1
    assert {len(v) for station in readings.values.values() for v in station.values()} == {2161}
    assert readings.values["sw"]["TOBS"][0] is None
    assert readings.values["sw"][Element.TEMP][-1] is not None


def test_a_station_missing_from_the_answer_is_all_none_with_a_warning(
    caplog: pytest.LogCaptureFixture,
) -> None:
    answer = [
        station for station in saved_answer("DAILY") if station["stationTriplet"] != "777:WA:SNTL"
    ]
    with caplog.at_level(logging.WARNING):
        readings = fetch_station_readings(answering(answer), ALL_SEVEN, DAILY, SEASON)
    assert readings.values["sp"] == dict.fromkeys(DAILY, (None,) * 81)
    assert readings.values["jl"]["PREC"][0] == 0
    assert "No readings for sp (777:WA:SNTL)" in caplog.text


def test_an_element_or_a_value_the_answer_leaves_out_is_none() -> None:
    answer = one_station([{"date": "2026-12-01", "value": 3}, {"date": "2026-12-03"}])
    answer[0]["data"] = [*rows(answer[0]["data"]), {"stationElement": {"elementCode": "PREC"}}]
    readings = fetch_station_readings(
        answering(answer), JUNE_LAKE, ["SNWD", "WTEQ", "PREC"], THREE_DAYS
    )
    assert readings.values == {
        "jl": {"SNWD": (3, None, None), "WTEQ": (None, None, None), "PREC": (None, None, None)}
    }
    assert fetch_station_readings(
        answering([{"stationTriplet": "553:WA:SNTL"}]), JUNE_LAKE, ["SNWD"], THREE_DAYS
    ).values == {"jl": {"SNWD": (None, None, None)}}


UNREADABLE: list[tuple[object, str]] = [
    ({"error": "busy"}, "expected a list"),
    (
        [{"stationTriplet": "999:WA:SNTL", "data": []}],
        "the station '999:WA:SNTL' was not asked for",
    ),
    (one_station([]) * 2, "the station '553:WA:SNTL' is twice in the answer"),
    (one_station([], "TAVG"), "the element 'TAVG' was not asked for"),
    (
        [{"stationTriplet": "553:WA:SNTL", "data": rows(one_station([])[0]["data"]) * 2}],
        "the element 'SNWD' is twice in the answer",
    ),
    (
        one_station([{"date": "2026-12-04", "value": 1}]),
        "'2026-12-04' is not in the window asked",
    ),
    (one_station([{"date": "2026-12-01 00:30", "value": 1}]), "is not in the window asked"),
    (
        one_station([{"date": "2026-12-02", "value": 1}, {"date": "2026-12-02", "value": 2}]),
        "'2026-12-02' is twice in the answer",
    ),
    (one_station([{"date": "2026-12-02", "value": "deep"}]), "expected a number, got 'deep'"),
    (
        one_station([{"date": "2026-12-02", "value": float("nan")}]),
        "expected a number, got nan",
    ),
    (one_station([{"value": 1}]), "missing date"),
]


@pytest.mark.parametrize(("answer", "problem"), UNREADABLE)
def test_an_answer_that_cannot_be_read_fails_naming_the_request(
    answer: object, problem: str
) -> None:
    with pytest.raises(ShapeError) as raised:
        _ = fetch_station_readings(answering(answer), JUNE_LAKE, ["SNWD"], THREE_DAYS)
    assert problem in str(raised.value)
    assert f"NRCS AWDB's DAILY answer ({AWDB_DATA_URL}?stationTriplets=553:WA:SNTL" in str(
        raised.value
    )


def test_an_answer_that_is_not_json_fails() -> None:
    def gateway_page(_: str) -> bytes:
        return b"<html>502 Bad Gateway</html>"

    with pytest.raises(ShapeError, match="not valid JSON"):
        _ = fetch_station_readings(gateway_page, JUNE_LAKE, ["SNWD"], THREE_DAYS)


@pytest.mark.parametrize(
    ("window", "problem"),
    [
        (Days(dt.date(2026, 12, 3), dt.date(2026, 12, 1)), "ends before it begins"),
        (
            Hours(dt.datetime(2026, 12, 3, tzinfo=dt.UTC), dt.datetime(2026, 12, 1, tzinfo=dt.UTC)),
            "ends before it begins",
        ),
        (Hours(NO_ZONE, dt.datetime(2026, 12, 3, tzinfo=dt.UTC)), "has no time zone"),
    ],
)
def test_a_window_that_cannot_be_asked_fails_before_any_request(
    window: Days | Hours, problem: str
) -> None:
    awdb = SavedAwdb()
    with pytest.raises(ValueError, match=problem):
        _ = fetch_station_readings(awdb, JUNE_LAKE, ["SNWD"], window)
    assert awdb.urls == []


def test_no_stations_no_elements_or_one_twice_fails_before_any_request() -> None:
    awdb = SavedAwdb()
    with pytest.raises(ValueError, match="no stations, or one twice"):
        _ = fetch_station_readings(awdb, [], ["SNWD"], THREE_DAYS)
    with pytest.raises(ValueError, match="no stations, or one twice"):
        _ = fetch_station_readings(awdb, [*JUNE_LAKE, *JUNE_LAKE], ["SNWD"], THREE_DAYS)
    with pytest.raises(ValueError, match="no elements, or one twice"):
        _ = fetch_station_readings(awdb, JUNE_LAKE, [], THREE_DAYS)
    with pytest.raises(ValueError, match="no elements, or one twice"):
        _ = fetch_station_readings(awdb, JUNE_LAKE, ["SNWD", Element.DEPTH], THREE_DAYS)
    assert awdb.urls == []


@dataclass
class Flaky:
    """A fetcher that fails a set number of times, as AWDB's 403s and 502s do, then answers."""

    failures: int
    asked: int = 0

    def __call__(self, url: str) -> bytes:
        self.asked += 1
        if self.asked <= self.failures:
            raise SourceError(f"Fetching {url}: HTTP Error 502: Bad Gateway")
        return b"[]"


def test_a_failed_fetch_is_asked_again_after_a_wait(caplog: pytest.LogCaptureFixture) -> None:
    flaky, waits = Flaky(failures=2), list[float]()
    with caplog.at_level(logging.WARNING):
        body = with_retries(flaky, waits.append)("https://example.test/data")
    assert body == b"[]"
    assert (flaky.asked, waits) == (3, [20.0, 20.0])
    assert "Try 1 of 3 failed, waiting 20 s" in caplog.text


def test_a_fetch_that_keeps_failing_fails_after_its_tries() -> None:
    flaky, waits = Flaky(failures=5), list[float]()
    with pytest.raises(SourceError, match="502"):
        _ = with_retries(flaky, waits.append, tries=2, wait_s=1.0)("https://example.test/data")
    assert (flaky.asked, waits) == (2, [1.0])
