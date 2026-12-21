"""msh-source-score: reading the log, asking NRCS, writing the scorecard, keeping the old one.

The entry is the golden refresh (4:20 PM Pacific on Dec 4, 2026) as the source
log's own writer makes it. NRCS's answer is made up, in AWDB's shape: every
station reads 30 F at night and 36 F from 8 AM to 4 PM, and each day at 6 PM
its precipitation total rises 0.5 in and the water in its snow 0.25 in.
"""

import datetime as dt
import gzip
import json
import shutil
from collections.abc import Callable
from pathlib import Path
from typing import cast
from urllib.parse import parse_qs, urlsplit

import pytest

import pipeline.source_score as step
from pipeline.mountain_read import MOUNTAINS_DIR, config_path, read_mountain
from pipeline.source_log_entry import Extras, entry_path, log_entry
from pipeline.source_score import Edges, fetch_hours, main, readings_window, request_windows, run
from pipeline.source_truth import Window

GOLDEN = Path(__file__).parent / "fixtures" / "golden"
ST_HELENS = read_mountain(config_path("mt-st-helens"))
REFRESH = "2026-12-05T00:20:36+00:00"
NOW = dt.datetime(2026, 12, 12, 13, 0, tzinfo=dt.UTC)
PST = dt.timezone(dt.timedelta(hours=-8))
AWDB_HOUR = "%Y-%m-%d %H:%M"
AWDB = "https://wcc.sc.egov.usda.gov/awdbRestApi/services/v1/data"
TRIPLETS = "553:WA:SNTL,1104:WA:SNTL,1012:WA:SNTL,776:WA:SNTL,804:WA:SNTL,748:WA:SNTL"
DAY_STARTS, DAY_ENDS, RISE_HOUR = 8, 16, 18
SEASON_START = dt.datetime(2026, 10, 1, tzinfo=PST)
FLIGHT: dict[str, object] = {
    "station": "SLE",
    "time_utc": "2026-12-05T12:00:00+00:00",
    "product_id": "made-up",
    "freezing_levels_ft": [4000],
    "radat": "90040",
}

type Json = dict[str, object]


def golden(name: str) -> object:
    with gzip.open(GOLDEN / f"{name}.gz", "rt", encoding="utf-8") as file:
        return cast("object", json.load(file))


def write_entry(folder: Path) -> Path:
    """The golden refresh's entry, with one balloon flight, where the log keeps it."""
    entry = log_entry(
        golden("forecast.json"), golden("rows.json"), ST_HELENS, Extras(None, (FLIGHT,))
    )
    path = entry_path(folder, REFRESH)
    path.parent.mkdir(parents=True)
    _ = path.write_text(json.dumps(entry), encoding="utf-8")
    return path


def reading(element: str, hour: dt.datetime) -> float:
    """What every made up station reads at an hour, Pacific Standard Time."""
    if element == "TOBS":
        return 36.0 if DAY_STARTS <= hour.hour < DAY_ENDS else 30.0
    rises = (hour - SEASON_START - dt.timedelta(hours=RISE_HOUR)).days + 1
    return round(rises * (0.5 if element == "PREC" else 0.25), 2)


def awdb_answer(url: str) -> bytes:
    query = parse_qs(urlsplit(url).query)
    first = dt.datetime.strptime(query["beginDate"][0], AWDB_HOUR).replace(tzinfo=PST)
    last = dt.datetime.strptime(query["endDate"][0], AWDB_HOUR).replace(tzinfo=PST)
    hours = [
        first + dt.timedelta(hours=step)
        for step in range((last - first) // dt.timedelta(hours=1) + 1)
    ]
    answer = [
        {
            "stationTriplet": triplet,
            "data": [
                {
                    "stationElement": {"elementCode": element, "durationName": "HOURLY"},
                    "values": [
                        {"date": hour.strftime(AWDB_HOUR), "value": reading(element, hour)}
                        for hour in hours
                    ],
                }
                for element in query["elements"][0].split(",")
            ],
        }
        for triplet in query["stationTriplets"][0].split(",")
    ]
    return json.dumps(answer).encode()


def edges(fetch: Callable[[str], bytes] = awdb_answer, sleeps: list[float] | None = None) -> Edges:
    waited: list[float] = [] if sleeps is None else sleeps
    return Edges(fetch, waited.append, lambda: NOW)


def arguments(tmp_path: Path, *log_dirs: Path) -> list[str]:
    named = [argument for folder in log_dirs for argument in ("--log-dir", str(folder))]
    return [*named, "--out", str(tmp_path / "source_scorecard.json")]


def read_card(tmp_path: Path) -> Json:
    text = (tmp_path / "source_scorecard.json").read_text(encoding="utf-8")
    return cast("Json", json.loads(text))


def inside(container: object, *keys: str) -> Json:
    found = container
    for name in keys:
        found = cast("Json", found)[name]
    return cast("Json", found)


def test_the_golden_refresh_scores_against_the_stations(tmp_path: Path) -> None:
    _ = write_entry(tmp_path / "log")
    fetched: list[str] = []

    def fetch(url: str) -> bytes:
        fetched.append(url)
        return awdb_answer(url)

    assert run(arguments(tmp_path, tmp_path / "log"), edges(fetch)) == 0
    card = read_card(tmp_path)
    assert card["generated_utc"] == "2026-12-12T13:00:00+00:00"
    assert (card["entries"], card["days"]) == (1, 1)
    assert (card["first_refresh_utc"], card["last_refresh_utc"]) == (REFRESH, REFRESH)
    # One request: the six stations' three readings, from an hour before Dec 4
    # began (11 PM on Dec 3, Pacific Standard Time) to the end of Dec 10.
    asked = f"stationTriplets={TRIPLETS}&elements=TOBS,PREC,WTEQ&duration=HOURLY"
    assert fetched == [f"{AWDB}?{asked}&beginDate=2026-12-03%2023:00&endDate=2026-12-11%2000:00"]
    readings = inside(card, "readings")
    assert (readings["from_utc"], readings["to_utc"]) == (
        "2026-12-04T07:00:00+00:00",
        "2026-12-11T08:00:00+00:00",
    )
    assert inside(readings, "stations", "jl") == {
        "hours": 170,
        "temperature": 170,
        "precip_total": 170,
        "water": 170,
        "temperature_spikes": 0,
    }
    high = inside(card, "questions", "high")
    by = inside(high, "by")
    assert list(inside(by, "source")) == ["gfs", "ifs", "aifs", "hrrr", "nws", "middle"]
    assert list(inside(by, "station")) == ["jl", "pc", "sc", "sl", "sm", "sw"]
    assert list(inside(by, "lead_day")) == ["1", "2", "3", "4", "5", "6", "7"]
    assert list(inside(by, "month")) == ["2026-12"]
    # Six stations and seven days: the middle forecast has every one.
    assert inside(by, "source", "middle")["pairs"] == 42
    assert inside(by, "source", "middle")["station_days"] == 42
    # HRRR reaches 48 hours: the day of the refresh and the next, at six stations.
    assert inside(by, "source", "hrrr")["pairs"] == 12
    # The made up stations read 30 F from 4 PM on, so a day's low is 30 F everywhere.
    low = inside(card, "questions", "low")
    assert inside(low, "all")["pairs"] == inside(high, "all")["pairs"]
    assert high["not_due"] == 0
    # Every pair that could have been (six sources, six stations, seven days) is a pair or a gap.
    gaps = inside(high, "gaps")
    assert (
        cast("int", inside(high, "all")["pairs"]) + sum(cast("dict[str, int]", gaps).values())
        == 252
    )
    assert gaps["no_place"] == 0


def test_precipitation_and_rain_or_snow_use_the_same_made_up_days(tmp_path: Path) -> None:
    _ = write_entry(tmp_path / "log")
    assert run(arguments(tmp_path, tmp_path / "log"), edges()) == 0
    card = read_card(tmp_path)
    precip = inside(card, "questions", "precip")
    assert precip["unit"] == "in"
    assert inside(precip, "by", "source", "middle")["pairs"] == 42
    assert inside(precip, "all", "left_out") == {
        "short_window": 0,
        "too_few_hours": 0,
        "long_gap": 0,
        "missing_reading": 0,
        "step_down": 0,
        "water_jump": 0,
    }
    # Every station day measured 0.5 in, half of it kept as water in the snow:
    # 42 wet station days, none mostly rain or mostly snow.
    rain_or_snow = inside(card, "questions", "rain_or_snow")
    assert rain_or_snow["not_wet"] == 0
    assert "middle" not in inside(rain_or_snow, "by", "source")
    assert inside(card, "ready", "rain_or_snow") == {
        "wet_station_days": {"needed": 15, "have": 42, "met": True},
        "mostly_rain_days": {"needed": 1, "have": 0, "met": False},
        "mostly_snow_days": {"needed": 1, "have": 0, "met": False},
        "met": False,
    }
    assert inside(card, "ready", "days") == {"needed": 30, "have": 1, "met": False}
    assert inside(card, "ready", "temperature", "lead_day", "1") == {
        "needed": 100,
        "have": 6,
        "met": False,
    }


def test_the_balloons_flight_scores_the_summits_freezing_level(tmp_path: Path) -> None:
    _ = write_entry(tmp_path / "log")
    assert run(arguments(tmp_path, tmp_path / "log"), edges()) == 0
    freezing = inside(read_card(tmp_path), "questions", "freezing_level")
    assert freezing["flights"] == {"one_crossing": 1, "several_crossings": 0, "below_freezing": 0}
    # The flight at 12 UTC on Dec 5 is 4 AM Pacific that day: lead day 2 of the refresh.
    assert list(inside(freezing, "by", "lead_day")) == ["2"]
    assert inside(freezing, "by", "source", "middle")["pairs"] == 1
    worst = inside(freezing, "all", "worst_miss")
    assert (worst["station"], worst["date"], worst["refresh_utc"]) == ("SLE", "2026-12-05", REFRESH)


def test_a_refresh_found_in_two_folders_counts_once(tmp_path: Path) -> None:
    _ = write_entry(tmp_path / "state")
    _ = write_entry(tmp_path / "this_run")
    assert run(arguments(tmp_path, tmp_path / "state", tmp_path / "this_run"), edges()) == 0
    card = read_card(tmp_path)
    assert card["entries"] == 1
    assert inside(card, "questions", "high", "by", "source", "middle")["pairs"] == 42


def test_what_peter_saw_is_listed_beside_the_sources(tmp_path: Path) -> None:
    _ = write_entry(tmp_path / "log")
    mountains = tmp_path / "mountains"
    (mountains / "mt-st-helens").mkdir(parents=True)
    _ = shutil.copy(MOUNTAINS_DIR / "mt-st-helens.json", mountains)
    seen = {"date": "2026-12-05", "time": "11:30", "place": "marble", "falling": "rain"}
    _ = (mountains / "mt-st-helens" / "observations.json").write_text(
        json.dumps({"observations": [seen]}), encoding="utf-8"
    )
    args = [*arguments(tmp_path, tmp_path / "log"), "--mountains", str(mountains)]
    assert run(args, edges()) == 0
    (row,) = cast(
        "list[Json]", inside(read_card(tmp_path), "questions", "rain_or_snow")["observations"]
    )
    assert (row["date"], row["time"], row["place"], row["falling"]) == (
        "2026-12-05",
        "11:30",
        "marble",
        "rain",
    )
    (said,) = cast("list[Json]", row["said"])
    assert (said["refresh_utc"], said["lead_day"]) == (REFRESH, 2)
    assert sorted(inside(said, "sources")) == ["aifs", "gfs", "hrrr", "ifs", "nws"]
    assert set(inside(said, "sources").values()) <= {"snow", "mix", "rain", "none"}


def test_a_mountain_without_observations_lists_none(tmp_path: Path) -> None:
    _ = write_entry(tmp_path / "log")
    mountains = tmp_path / "mountains"
    mountains.mkdir()
    _ = shutil.copy(MOUNTAINS_DIR / "mt-st-helens.json", mountains)
    args = [*arguments(tmp_path, tmp_path / "log"), "--mountains", str(mountains)]
    assert run(args, edges()) == 0
    assert inside(read_card(tmp_path), "questions", "rain_or_snow")["observations"] == []


def test_an_empty_log_writes_a_scorecard_of_nothing_and_asks_nrcs_for_nothing(
    tmp_path: Path,
) -> None:
    (tmp_path / "log").mkdir()
    fetched: list[str] = []

    def fetch(url: str) -> bytes:
        fetched.append(url)
        return b"[]"

    assert run(arguments(tmp_path, tmp_path / "log"), edges(fetch)) == 0
    card = read_card(tmp_path)
    assert (card["entries"], card["first_refresh_utc"]) == (0, None)
    assert inside(card, "readings") == {"from_utc": None, "to_utc": None, "stations": {}}
    assert fetched == []


def test_a_long_log_is_asked_for_a_month_at_a_time_with_a_wait_between() -> None:
    start = dt.datetime(2026, 12, 4, 23, tzinfo=dt.UTC)
    window = Window(start, start + dt.timedelta(days=70))
    asked = request_windows(window)
    assert [(hours.first, hours.last) for hours in asked] == [
        (start, start + dt.timedelta(days=31) - dt.timedelta(hours=1)),
        (start + dt.timedelta(days=31), start + dt.timedelta(days=62) - dt.timedelta(hours=1)),
        (start + dt.timedelta(days=62), start + dt.timedelta(days=70)),
    ]
    fetched: list[str] = []
    sleeps: list[float] = []

    def fetch(url: str) -> bytes:
        fetched.append(url)
        return awdb_answer(url)

    readings = fetch_hours(edges(fetch, sleeps), ST_HELENS, window)
    assert len(fetched) == 3
    assert sleeps == [20.0, 20.0]
    # Every hour of the 70 days, each once, for every station.
    assert {len(station.temperature_f) for station in readings.values()} == {70 * 24 + 1}
    assert sorted(readings) == ["jl", "pc", "sc", "sl", "sm", "sw"]


def test_an_hour_a_station_did_not_send_is_absent_not_filled() -> None:
    def sparse(url: str) -> bytes:
        answer = cast("list[dict[str, list[dict[str, list[Json]]]]]", json.loads(awdb_answer(url)))
        del answer[0]["data"][0]["values"][1]
        return json.dumps(answer).encode()

    start = dt.datetime(2026, 12, 4, 23, tzinfo=dt.UTC)
    readings = fetch_hours(edges(sparse), ST_HELENS, Window(start, start + dt.timedelta(hours=5)))
    assert sorted(readings["jl"].temperature_f) == [
        start + dt.timedelta(hours=hour) for hour in (0, 2, 3, 4, 5)
    ]
    assert len(readings["jl"].precip_total_in) == 6
    assert len(readings["sw"].temperature_f) == 6


def test_the_readings_run_from_the_first_days_start_to_now(tmp_path: Path) -> None:
    _ = write_entry(tmp_path / "log")
    entries = step.read_entries([tmp_path / "log"], ST_HELENS)
    # From an hour before Dec 4 began, so the day the first refresh ran on can
    # be measured whole and its first hour has a neighbor to judge a spike by.
    during = dt.datetime(2026, 12, 6, 17, 40, tzinfo=dt.UTC)
    assert readings_window(entries, during) == Window(
        dt.datetime(2026, 12, 4, 7, tzinfo=dt.UTC), dt.datetime(2026, 12, 6, 17, tzinfo=dt.UTC)
    )
    # A clock behind the log's first day has nothing to ask for.
    before = dt.datetime(2026, 12, 4, 6, 30, tzinfo=dt.UTC)
    assert readings_window(entries, before) is None
    assert readings_window([], during) is None


def test_main_runs_on_the_real_clock_with_the_sites_fetch(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    _ = write_entry(tmp_path / "log")
    monkeypatch.setattr(step, "fetch_bytes", awdb_answer)
    assert main(arguments(tmp_path, tmp_path / "log")) == 0
    assert read_card(tmp_path)["entries"] == 1
