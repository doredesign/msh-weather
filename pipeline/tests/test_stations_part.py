"""msh-stations: the stations part, made from two answers NRCS AWDB gave on 2026-12-20.

The answers are tests/fixtures/stations/ (test_station_readings.py says what is
in them). The clock is set to the moment they were fetched, 08:47 PST.
"""

import datetime as dt
import gzip
import json
import logging
from pathlib import Path
from typing import cast
from urllib.parse import parse_qs, urlsplit

import pytest

from pipeline.contract_check import check_part, read_schema
from pipeline.json_shape import read_json
from pipeline.mountain_read import config_path, read_mountain
from pipeline.parts_settings import PART_FILE, PartId
from pipeline.station_readings import Readings
from pipeline.station_settings import Duration
from pipeline.stations_check import rule_problems
from pipeline.stations_part import (
    StationsError,
    lined_up,
    main,
    shown_stations,
    through_newest,
)
from pipeline.web import SourceError

SAVED = Path(__file__).parent / "fixtures" / "stations"
NOW = dt.datetime(2026, 12, 20, 16, 47, 12, tzinfo=dt.UTC)
KEYS = ["jl", "pc", "sw", "sm", "sl", "sc", "sp"]

type Json = dict[str, object]


def rows(body: object) -> list[Json]:
    return cast("list[Json]", body)


def node(value: object, *path: str) -> Json:
    current = value
    for step in path:
        current = cast("Json", current)[step]
    return cast("Json", current)


def numbers(value: object) -> list[float | None]:
    return cast("list[float | None]", value)


class SavedAwdb:
    """NRCS AWDB's data endpoint, answering from the saved answers: only the stations,
    elements and window asked for, leaving out a value the station did not send."""

    def __init__(self) -> None:
        self.urls: list[str] = []

    def __call__(self, url: str) -> bytes:
        self.urls.append(url)
        asked = {name: values[0] for name, values in parse_qs(urlsplit(url).query).items()}
        name = f"awdb-{asked['duration'].lower()}-7.json.gz"
        saved = rows(cast("object", json.loads(gzip.decompress((SAVED / name).read_bytes()))))
        triplets, elements = asked["stationTriplets"].split(","), asked["elements"].split(",")
        begin, end = asked["beginDate"], asked["endDate"]
        return json.dumps(
            [
                station
                | {
                    "data": [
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
                for station in saved
                if station["stationTriplet"] in triplets
            ]
        ).encode()


def clock() -> dt.datetime:
    return NOW


def run(tmp_path: Path, awdb: SavedAwdb | None = None, now: dt.datetime = NOW) -> Json:
    waits: list[float] = []
    assert main([str(tmp_path)], lambda: now, awdb or SavedAwdb(), waits.append) == 0
    return node(read_json(tmp_path / PART_FILE[PartId.STATIONS]))


def test_it_writes_the_part_for_every_station_in_the_config(tmp_path: Path) -> None:
    part = run(tmp_path)
    assert {name: value for name, value in part.items() if name != "stations"} == {
        "refreshed_utc": "2026-12-20T16:47:12+00:00",
        "daily_from": "2026-10-01",
        "hourly_from_utc": "2026-12-06T16:00:00+00:00",
    }
    assert list(node(part, "stations")) == KEYS
    spirit_lake = node(part, "stations", "sp")
    assert list(spirit_lake) == ["name", "elev", "triplet", "lat", "lon", "daily", "hourly"]
    assert [spirit_lake[name] for name in ("name", "elev", "triplet", "lat", "lon")] == [
        "Spirit Lake",
        3520,
        "777:WA:SNTL",
        46.26113,
        -122.1772,
    ]
    assert list(node(part, "stations", "jl", "daily")) == [
        "depth",
        "water",
        "precip_total",
        "high",
        "low",
    ]
    assert list(node(part, "stations", "jl", "hourly")) == [
        "depth",
        "water",
        "precip_total",
        "temp",
    ]


def test_the_part_fits_the_data_contract_and_its_lists_line_up(tmp_path: Path) -> None:
    part = run(tmp_path)
    assert check_part(part, read_schema(PartId.STATIONS)) == ()
    assert rule_problems(part) == []
    stations = [node(part, "stations", key) for key in KEYS]
    daily = {
        len(numbers(values)) for station in stations for values in node(station, "daily").values()
    }
    hourly = {
        len(numbers(values)) for station in stations for values in node(station, "hourly").values()
    }
    # Oct 1 through Dec 20, and Dec 6 16:00 UTC through Dec 20 16:00 UTC.
    assert (daily, hourly) == ({81}, {337})


def test_it_asks_nrcs_twice_with_a_gap_between(tmp_path: Path) -> None:
    awdb, waits = SavedAwdb(), list[float]()
    assert main([str(tmp_path)], clock, awdb, waits.append) == 0
    asked = [parse_qs(urlsplit(url).query) for url in awdb.urls]
    assert [(a["duration"], a["elements"], a["beginDate"], a["endDate"]) for a in asked] == [
        (["DAILY"], ["SNWD,WTEQ,PREC,TMAX,TMIN"], ["2026-10-01"], ["2026-12-20"]),
        (["HOURLY"], ["SNWD,WTEQ,PREC,TOBS"], ["2026-12-06 08:00"], ["2026-12-20 08:00"]),
    ]
    assert {a["stationTriplets"][0].count("SNTL") for a in asked} == {7}
    assert waits == [20.0]


def test_readings_are_published_as_nrcs_sent_them(tmp_path: Path) -> None:
    """The gaps stay null, the newest daily values stay missing, the spike stays a spike."""
    part = run(tmp_path)
    june_lake, surprise = node(part, "stations", "jl"), node(part, "stations", "sl")
    assert numbers(node(june_lake, "daily")["depth"])[-6:] == [14, 19, 16, None, None, None]
    assert numbers(node(june_lake, "daily")["precip_total"])[-3:] == [42.6, 43.2, None]
    depth = numbers(node(june_lake, "hourly")["depth"])
    assert sum(value is None for value in depth) == 141
    assert numbers(node(june_lake, "hourly")["temp"])[-2:] == [32, 32]
    sent = [value for value in numbers(node(surprise, "hourly")["depth"]) if value is not None]
    assert sent[-4:] == [32, 84, 7, 7]


def test_whole_numbers_are_written_as_nrcs_writes_them(tmp_path: Path) -> None:
    _ = run(tmp_path)
    text = (tmp_path / PART_FILE[PartId.STATIONS]).read_text(encoding="utf-8")
    assert '"depth":[0,0,0' in text
    assert ".0," not in text
    assert ".0]" not in text


def test_the_hourly_lists_end_at_the_newest_hour_any_station_sent(tmp_path: Path) -> None:
    """Run four hours after the answers were saved: the hours nobody has sent yet are left off."""
    later = NOW + dt.timedelta(hours=4)
    part = run(tmp_path, now=later)
    assert part["refreshed_utc"] == "2026-12-20T20:47:12+00:00"
    assert part["hourly_from_utc"] == "2026-12-06T20:00:00+00:00"
    temp = numbers(node(part, "stations", "jl", "hourly")["temp"])
    assert len(temp) == 333
    assert temp[-1] == 32
    assert rule_problems(part) == []


@pytest.mark.parametrize(
    ("now", "first", "last"),
    [
        # 5 AM Pacific on the last day of a season, and half past midnight on the first.
        (dt.datetime(2026, 9, 30, 12, tzinfo=dt.UTC), "2025-10-01", "2026-09-30"),
        (dt.datetime(2026, 10, 1, 7, 30, tzinfo=dt.UTC), "2026-10-01", "2026-10-01"),
    ],
)
def test_the_daily_readings_run_from_october_first_to_the_pacific_date(
    tmp_path: Path, now: dt.datetime, first: str, last: str
) -> None:
    """The season rule is update.py's, so the part and the estimate's series start together."""
    awdb = SavedAwdb()
    _ = main([str(tmp_path)], lambda: now, awdb, lambda _: None)
    asked = parse_qs(urlsplit(awdb.urls[0]).query)
    assert (asked["beginDate"], asked["endDate"]) == ([first], [last])


def failing(_: str) -> bytes:
    raise SourceError("Fetching https://wcc.sc.egov.usda.gov/awdbRestApi: HTTP Error 502")


def test_a_failed_fetch_writes_nothing_and_says_what_was_asked(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    older = tmp_path / PART_FILE[PartId.STATIONS]
    older.parent.mkdir(parents=True)
    _ = older.write_text("{}", encoding="utf-8")
    waits: list[float] = []
    with caplog.at_level(logging.INFO):
        assert main([str(tmp_path)], clock, failing, waits.append) == 1
    assert not older.exists()
    # Three tries, 20 s apart, before giving up.
    assert waits == [20.0, 20.0]
    assert "Held the stations part: reading mt-st-helens's stations jl (553:WA:SNTL)" in caplog.text
    assert "sp (777:WA:SNTL) from NRCS AWDB as of 2026-12-20T16:47:12+00:00" in caplog.text
    assert "HTTP Error 502" in caplog.text


@pytest.mark.parametrize(
    ("answer", "why"),
    [
        (b"[]", "no station sent a DAILY value in the window asked"),
        (b"<html>busy</html>", "not valid JSON"),
        (b'[{"stationTriplet": "1:WA:SNTL"}]', "the station '1:WA:SNTL' was not asked for"),
    ],
)
def test_an_answer_with_nothing_to_publish_writes_no_file(
    tmp_path: Path, caplog: pytest.LogCaptureFixture, answer: bytes, why: str
) -> None:
    assert main([str(tmp_path)], clock, lambda _: answer, lambda _: None) == 1
    assert not (tmp_path / PART_FILE[PartId.STATIONS]).exists()
    assert why in caplog.text


def test_hourly_readings_nobody_sent_hold_the_part(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    saved = SavedAwdb()

    def daily_only(url: str) -> bytes:
        return saved(url) if "DAILY" in url else b"[]"

    assert main([str(tmp_path)], clock, daily_only, lambda _: None) == 1
    assert not (tmp_path / PART_FILE[PartId.STATIONS]).exists()
    assert "no station sent a HOURLY value in the window asked" in caplog.text


def test_readings_are_cut_at_the_newest_value_of_any_station() -> None:
    times = tuple(dt.datetime(2026, 12, 20, hour, tzinfo=dt.UTC) for hour in range(4))
    readings = Readings(
        Duration.HOURLY,
        times,
        {"jl": {"SNWD": (1.0, None, None, None)}, "sw": {"SNWD": (None, None, 2.0, None)}},
    )
    cut = through_newest(readings)
    assert cut.times == times[:3]
    assert cut.values == {"jl": {"SNWD": (1.0, None, None)}, "sw": {"SNWD": (None, None, 2.0)}}
    nothing = Readings(Duration.HOURLY, times, {"jl": {"SNWD": (None,) * 4}})
    with pytest.raises(StationsError, match="no station sent a HOURLY value"):
        _ = through_newest(nothing)


def test_the_page_s_stations_are_the_estimate_s_then_the_context_ones() -> None:
    mountain = read_mountain(config_path("mt-st-helens"))
    assert [station.key for station in shown_stations(mountain)] == KEYS


def test_a_part_whose_lists_do_not_line_up_is_never_written(tmp_path: Path) -> None:
    """The step checks its own part by the rules msh-check applies before publishing."""
    part = run(tmp_path)
    assert lined_up(part) is part
    _ = numbers(node(part, "stations", "sm", "hourly")["water"]).pop()
    with pytest.raises(StationsError) as raised:
        _ = lined_up(part)
    assert str(raised.value) == (
        "the part's lists do not line up: stations.sm.hourly.water: expected 337 values, "
        "as the longest hourly list holds: one for each hour (found 336 values)"
    )
