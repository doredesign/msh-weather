"""Reading the source log's entries for the source scores (plan 13, stage B)."""

import copy
import datetime as dt
import gzip
import json
from pathlib import Path
from typing import cast

import pytest

from pipeline.json_shape import ShapeError
from pipeline.mountain_read import config_path, read_mountain
from pipeline.source_entries import DayNumbers, Entry, read_entry
from pipeline.source_log_entry import Extras, log_entry

GOLDEN = Path(__file__).parent / "fixtures" / "golden"
ST_HELENS = read_mountain(config_path("mt-st-helens"))
# 4:52 AM Pacific on Dec 16, 2026.
REFRESH = "2026-12-16T12:52:10+00:00"

type Json = dict[str, object]


def day_json(date: dt.date, sources: Json, middle: Json) -> Json:
    midnight = dt.datetime.combine(date, dt.time(8), dt.UTC)
    return {
        "date": str(date),
        "period": "day",
        "start": midnight.isoformat(),
        "end": (midnight + dt.timedelta(days=1)).isoformat(),
        "middle": middle,
        "sources": sources,
    }


def entry_json() -> Json:
    """A small entry: June Lake and Marble Mountain for two days, the summit's freezing level."""
    gfs: Json = {"tmax_f": 36, "tmin_f": 30, "precip_in": 0.9, "snow_in": 4.1, "snow_share": 0.4}
    nws: Json = {"tmax_f": 35, "tmin_f": None, "precip_in": 1.1, "snow_share": 0.8}
    middle: Json = {"tmax_f": 35.5, "tmin_f": 30, "precip_in": 1.0, "snow_in": 4.0, "frz_ft": None}
    days = [
        day_json(dt.date(2026, 12, 16), {"gfs": gfs, "nws": nws}, middle),
        day_json(dt.date(2026, 12, 17), {"gfs": gfs}, middle),
    ]
    times = ["2026-12-16T12:00:00+00:00", "2026-12-16T15:00:00+00:00"]
    return {
        "refresh_utc": REFRESH,
        "mountain": "mt-st-helens",
        "runs": {"gfs": "2026-12-16T06:00:00+00:00"},
        "places": {
            "jl": {"kind": "station", "elev_ft": 3440, "days": days, "rows": {}},
            "marble": {"kind": "sno_park", "elev_ft": 2700, "days": days, "rows": {}},
        },
        "levels": {
            "summit": {
                "elev_ft": 8363,
                "periods": [],
                "series": {
                    "times": times,
                    "middle": {"t": [20, 21], "wind": [30, 31], "frz": [4100, None]},
                    "sources": {"gfs": {"t": [20, 21], "wind": [30, 31], "frz": [4000, 4200]}},
                },
            }
        },
        "flights": [
            {
                "station": "SLE",
                "time_utc": "2026-12-16T12:00:00+00:00",
                "product_id": "00e22785",
                "freezing_levels_ft": [9100],
                "radat": "23091",
            }
        ],
    }


def inside(container: object, *keys: str | int) -> Json:
    """The object at a path, itself and not a copy, so a test can change it in place."""
    found = container
    for key in keys:
        found = cast("dict[str | int, object]", found)[key]
    return cast("Json", found)


def read(entry: Json) -> Entry:
    return read_entry(entry, ST_HELENS, "the entry")


def test_an_entry_is_read_with_its_refresh_in_utc_and_its_pacific_date() -> None:
    entry = read(entry_json())
    assert entry.refresh_utc == REFRESH
    assert entry.refresh == dt.datetime(2026, 12, 16, 12, 52, 10, tzinfo=dt.UTC)
    assert entry.today == dt.date(2026, 12, 16)
    # An evening refresh in UTC's next day is still that Pacific day's.
    evening = entry_json()
    evening["refresh_utc"] = "2026-12-17T06:30:00+00:00"
    assert read(evening).today == dt.date(2026, 12, 16)


def test_stations_and_sno_parks_are_kept_apart_with_their_days() -> None:
    entry = read(entry_json())
    assert list(entry.stations) == ["jl"]
    assert list(entry.parks) == ["marble"]
    first, second = entry.stations["jl"]
    assert (first.date, first.lead_day) == (dt.date(2026, 12, 16), 1)
    assert (second.date, second.lead_day) == (dt.date(2026, 12, 17), 2)
    assert first.start == dt.datetime(2026, 12, 16, 8, tzinfo=dt.UTC)
    assert first.end == dt.datetime(2026, 12, 17, 8, tzinfo=dt.UTC)


def test_a_days_numbers_are_by_source_with_the_middle_forecast_among_them() -> None:
    first, second = read(entry_json()).stations["jl"]
    assert first.numbers == {
        "gfs": DayNumbers(36, 30, 0.9, 0.4),
        # A null number and an absent one are both None.
        "nws": DayNumbers(35, None, 1.1, 0.8),
        "middle": DayNumbers(35.5, 30, 1.0, None),
    }
    # A source that did not cover a day is absent from it.
    assert list(second.numbers) == ["gfs", "middle"]


def test_the_summits_freezing_level_is_by_source_at_each_time() -> None:
    freezing = read(entry_json()).freezing
    assert freezing.times == (
        dt.datetime(2026, 12, 16, 12, tzinfo=dt.UTC),
        dt.datetime(2026, 12, 16, 15, tzinfo=dt.UTC),
    )
    assert freezing.by_source == {"gfs": (4000, 4200), "middle": (4100, None)}


def test_flights_are_read_with_their_crossings_lowest_first() -> None:
    entry = entry_json()
    flight = inside(entry, "flights", 0)
    flight["freezing_levels_ft"] = [8600, 5800, 6900]
    (found,) = read(entry).flights
    assert found.station == "SLE"
    assert found.time == dt.datetime(2026, 12, 16, 12, tzinfo=dt.UTC)
    assert found.levels_ft == (5800, 6900, 8600)


def test_a_station_the_forecast_did_not_cover_is_absent() -> None:
    entry = entry_json()
    del inside(entry, "places")["jl"]
    assert read(entry).stations == {}


def test_the_golden_refresh_reads_as_the_writer_wrote_it() -> None:
    def golden(name: str) -> object:
        with gzip.open(GOLDEN / f"{name}.gz", "rt", encoding="utf-8") as file:
            return cast("object", json.load(file))

    written = log_entry(golden("forecast.json"), golden("rows.json"), ST_HELENS, Extras(None, ()))
    on_disk = cast("object", json.loads(json.dumps(written)))
    entry = read_entry(on_disk, ST_HELENS, "the golden entry")
    assert entry.refresh_utc == "2026-12-05T00:20:36+00:00"
    assert entry.today == dt.date(2026, 12, 4)
    assert sorted(entry.stations) == ["jl", "pc", "sc", "sl", "sm", "sw"]
    assert sorted(entry.parks) == ["lonebutte", "marble"]
    days = entry.stations["jl"]
    assert [day.lead_day for day in days] == [1, 2, 3, 4, 5, 6, 7]
    # HRRR reaches 48 hours: the day of an afternoon refresh and the next.
    assert [sorted(day.numbers) for day in days][:3] == [
        ["aifs", "gfs", "hrrr", "ifs", "middle", "nws"],
        ["aifs", "gfs", "hrrr", "ifs", "middle", "nws"],
        ["aifs", "gfs", "ifs", "middle", "nws"],
    ]
    assert days[0].numbers["middle"].snow_share is None
    assert days[0].numbers["gfs"].snow_share is not None
    assert len(entry.freezing.times) == len(entry.freezing.by_source["middle"])
    assert entry.flights == ()


@pytest.mark.parametrize(
    ("path", "value", "reason"),
    [
        (("mountain",), "mt-hood", "an entry for 'mt-hood', not for 'mt-st-helens'"),
        (("refresh_utc",), "this morning", "'this morning' is not a time"),
        (("refresh_utc",), "2026-12-16T12:52:10", "has no time zone"),
        (("places", "jl", "kind"), "sno_park", "the mountain has it as a station"),
        (("places", "jl", "days", 0, "date"), "2026-12-15", "lead day 0 of a refresh"),
        (("places", "jl", "days", 0, "date"), "2026-12-23", "lead day 8 of a refresh"),
        (("places", "jl", "days", 1, "start"), "2026-12-16T08:00:00+00:00", "is not the day"),
        (("places", "jl", "days", 1, "end"), "2026-12-17T08:00:00+00:00", "is not the day"),
        (("places", "jl", "days", 0, "sources", "gfs", "tmax_f"), "warm", "expected a number"),
        (("places", "jl", "days", 0, "sources", "middle"), {}, "may not be named 'middle'"),
        (("levels", "summit", "series", "sources", "gfs", "frz"), [4000], "1 values for 2 times"),
        (("levels", "summit", "series", "middle", "frz"), ["high", 1], "expected a number"),
        (("flights", 0, "time_utc"), "noon", "'noon' is not a time"),
        (("flights", 0, "freezing_levels_ft"), 9100, "expected a list"),
    ],
)
def test_an_entry_of_the_wrong_shape_is_refused(
    path: tuple[str | int, ...], value: object, reason: str
) -> None:
    entry = copy.deepcopy(entry_json())
    inside(entry, *path[:-1])[cast("str", path[-1])] = value
    with pytest.raises(ShapeError, match=reason) as raised:
        _ = read(entry)
    assert str(raised.value).startswith("the entry")


@pytest.mark.parametrize("missing", ["refresh_utc", "mountain", "places", "levels", "flights"])
def test_an_entry_missing_a_part_is_refused(missing: str) -> None:
    entry = entry_json()
    del entry[missing]
    with pytest.raises(ShapeError, match=f"missing {missing}"):
        _ = read(entry)
