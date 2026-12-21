"""The gridpoint fixture is June Lake's cell as api.weather.gov served it on 2026-12-20,
cut to the fields the step reads and the first few values of each layer."""

import copy
import datetime as dt
import json
from pathlib import Path
from typing import cast

import pytest

from pipeline.candidate_nws import parse_gridpoint, read_nws_set, spread
from pipeline.candidate_places import Place
from pipeline.candidate_web import Downloads, Web
from pipeline.json_shape import ShapeError
from pipeline.web import SourceError

type Json = dict[str, object]

FIXTURE = Path(__file__).parent / "fixtures" / "candidates" / "nws-gridpoint.json"
JUNE_LAKE_CELL = "PQR/136,128"
OTHER_CELL = "PQR/143,122"
JUNE_LAKE = Place("jl", 46.14778, -122.15413, JUNE_LAKE_CELL)
MARBLE = Place("marble", 46.1298, -122.1712, JUNE_LAKE_CELL)
LONE_BUTTE = Place("lonebutte", 46.0443, -121.859, OTHER_CELL)
WARMER, COLDER = -1.11, -1.67


def gridpoint() -> Json:
    return cast("Json", json.loads(FIXTURE.read_text(encoding="utf-8")))


def properties(cell: Json) -> Json:
    return cast("Json", cell["properties"])


def layer(cell: Json, name: str) -> Json:
    return cast("Json", properties(cell)[name])


def values(cell: Json, name: str) -> list[Json]:
    return cast("list[Json]", layer(cell, name)["values"])


def changed(change: str, name: str, value: object) -> Json:
    """The fixture with one field of `properties`, or of the layer named, replaced."""
    cell = gridpoint()
    target = properties(cell) if change == "properties" else layer(cell, change)
    target[name] = value
    return cell


def downloads(cells: dict[str, Json], asked: list[str] | None = None) -> Downloads:
    def whole(url: str) -> bytes:
        if asked is not None:
            asked.append(url)
        grid = url.removeprefix("https://api.weather.gov/gridpoints/")
        return json.dumps(cells[grid]).encode()

    def part(url: str, offset: int, length: int | None) -> bytes:
        raise SourceError(f"Fetching {url}: no ranges here ({offset}, {length})")

    def sleep(seconds: float) -> None:
        raise AssertionError(f"waited {seconds} s")

    return Downloads(Web(whole=whole, part=part, sleep=sleep))


def test_each_value_is_spread_over_the_hours_it_holds_for() -> None:
    nws = read_nws_set([JUNE_LAKE], downloads({JUNE_LAKE_CELL: gridpoint()}))
    assert nws == {
        "run_utc": "2026-12-20T16:40:56+00:00",
        "start_utc": "2026-12-20T10:00:00+00:00",
        "places": {
            "jl": {
                "surface_elev_m": 1060.1,
                "hours": list(range(19)),
                "t2_c": [COLDER] * 5 + [WARMER] * 6 + [COLDER] + [WARMER] * 7,
                "td2_c": [-3.33] * 4 + [-2.78] * 4 + [-3.33, -2.78, -2.22, -2.22] + [None] * 7,
            }
        },
    }


def test_places_in_one_cell_share_one_fetch() -> None:
    asked: list[str] = []
    cells = {JUNE_LAKE_CELL: gridpoint(), OTHER_CELL: gridpoint()}
    nws = read_nws_set([JUNE_LAKE, MARBLE, LONE_BUTTE], downloads(cells, asked))
    places = cast("Json", nws["places"])
    assert asked == [
        "https://api.weather.gov/gridpoints/PQR/136,128",
        "https://api.weather.gov/gridpoints/PQR/143,122",
    ]
    assert list(places) == ["jl", "marble", "lonebutte"]
    assert places["marble"] == places["jl"]


def test_hours_count_from_the_earliest_hour_of_any_cell() -> None:
    later = gridpoint()
    del values(later, "temperature")[0]
    del values(later, "dewpoint")[:2]
    cells = {JUNE_LAKE_CELL: gridpoint(), OTHER_CELL: later}
    nws = read_nws_set([LONE_BUTTE, JUNE_LAKE], downloads(cells))
    lone_butte = cast("Json", cast("Json", nws["places"])["lonebutte"])
    assert nws["start_utc"] == "2026-12-20T10:00:00+00:00"
    assert lone_butte["hours"] == list(range(5, 19))
    assert lone_butte["t2_c"] == [WARMER] * 6 + [COLDER] + [WARMER] * 7
    assert lone_butte["td2_c"] == [None] * 3 + [-3.33, -2.78, -2.22, -2.22] + [None] * 7


def test_the_run_time_is_the_newest_update_among_the_cells() -> None:
    newer = changed("properties", "updateTime", "2026-12-20T09:55:00-08:00")
    cells = {JUNE_LAKE_CELL: gridpoint(), OTHER_CELL: newer}
    nws = read_nws_set([JUNE_LAKE, LONE_BUTTE], downloads(cells))
    assert nws["run_utc"] == "2026-12-20T17:55:00+00:00"


def test_a_value_the_forecast_leaves_empty_is_null_for_its_hours() -> None:
    cell = gridpoint()
    values(cell, "temperature")[1]["value"] = None
    parsed = parse_gridpoint(json.dumps(cell).encode(), "cell")
    assert len(parsed.hours()) == 19
    nws = read_nws_set([JUNE_LAKE], downloads({JUNE_LAKE_CELL: cell}))
    june_lake = cast("Json", cast("Json", nws["places"])["jl"])
    assert june_lake["t2_c"] == [COLDER] * 5 + [None] * 6 + [COLDER] + [WARMER] * 7


def test_a_length_in_days_and_hours_is_spread_whole() -> None:
    hours = spread("2026-12-20T10:00:00+00:00/P1DT2H", "cell")
    assert len(hours) == 26
    assert hours[0] == dt.datetime(2026, 12, 20, 10, tzinfo=dt.UTC)
    assert hours[-1] == dt.datetime(2026, 12, 21, 11, tzinfo=dt.UTC)


def test_a_local_start_is_counted_in_utc_from_its_hour() -> None:
    assert spread("2026-12-20T02:30:00-08:00/PT1H", "cell") == [
        dt.datetime(2026, 12, 20, 10, tzinfo=dt.UTC)
    ]


@pytest.mark.parametrize(
    ("valid_time", "reason"),
    [
        ("2026-12-20T10:00:00+00:00/PT30M", "expected a start and a length in hours"),
        ("2026-12-20T10:00:00+00:00", "expected a start and a length in hours"),
        ("2026-12-20T10:00:00+00:00/P", "a value that holds for no hours"),
        ("2026-12-20T10:00:00/PT1H", "a time with no zone"),
        ("noon/PT1H", "not a time"),
    ],
)
def test_a_valid_time_that_cannot_be_read_is_refused(valid_time: str, reason: str) -> None:
    with pytest.raises(ShapeError, match=f"cell temperature: {reason}"):
        _ = spread(valid_time, "cell temperature")


def test_a_bad_valid_time_names_its_layer_and_value() -> None:
    cell = gridpoint()
    values(cell, "dewpoint")[2]["validTime"] = "2026-12-20T18:00:00+00:00/PT90M"
    with pytest.raises(ShapeError, match=r"cell dewpoint\[2\]: expected a start and a length"):
        _ = parse_gridpoint(json.dumps(cell).encode(), "cell")


@pytest.mark.parametrize(
    ("cell", "reason"),
    [
        (changed("elevation", "unitCode", "wmoUnit:ft"), "cell elevation: expected wmoUnit:m"),
        (changed("temperature", "uom", "wmoUnit:degF"), "cell temperature: expected wmoUnit:degC"),
        (changed("dewpoint", "uom", "wmoUnit:K"), "cell dewpoint: expected wmoUnit:degC, got"),
        (changed("properties", "updateTime", "this morning"), "cell updateTime: not a time"),
        (changed("properties", "dewpoint", None), "cell dewpoint: expected an object"),
    ],
)
def test_a_gridpoint_in_other_units_or_another_shape_is_refused(cell: Json, reason: str) -> None:
    with pytest.raises(ShapeError, match=reason):
        _ = parse_gridpoint(json.dumps(cell).encode(), "cell")


def test_a_gridpoint_with_no_properties_is_refused() -> None:
    with pytest.raises(ShapeError, match="missing properties"):
        _ = parse_gridpoint(b'{"status": 503}', "https://api.weather.gov/gridpoints/PQR/1,1")


def test_cells_with_no_values_at_all_fail_the_set() -> None:
    empty = copy.deepcopy(gridpoint())
    values(empty, "temperature").clear()
    values(empty, "dewpoint").clear()
    with pytest.raises(SourceError, match=r"PQR/136,128: no temperature or dew point values"):
        _ = read_nws_set([JUNE_LAKE], downloads({JUNE_LAKE_CELL: empty}))
