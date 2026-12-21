import copy
import json
from pathlib import Path
from typing import cast

import pytest

from pipeline.json_shape import ShapeError
from pipeline.mountain import Season
from pipeline.mountain_read import config_path, read_mountain, to_mountain

type Json = dict[str, object]

ST_HELENS_PATH = config_path("mt-st-helens")


def st_helens() -> Json:
    return cast("Json", json.loads(ST_HELENS_PATH.read_text(encoding="utf-8")))


def items(config: Json, key: str) -> list[Json]:
    return cast("list[Json]", config[key])


def test_st_helens_reads_as_written() -> None:
    mountain = read_mountain(ST_HELENS_PATH)
    assert mountain.id == "mt-st-helens"
    assert [point.key for point in mountain.points] == ["summit", "bivouac", "marble", "lonebutte"]
    assert [station.key for station in mountain.stations] == ["jl", "pc", "sw", "sm", "sl", "sc"]
    assert [level.season for level in mountain.levels] == [None, None, Season.WINTER, Season.SUMMER]
    assert mountain.access is not None
    assert mountain.nomads.gfs_box.west == -122.5


def test_the_config_file_is_named_for_its_id(tmp_path: Path) -> None:
    assert config_path("mt-hood", tmp_path) == tmp_path / "mt-hood.json"


def test_a_mountain_without_an_access_page_has_none() -> None:
    config = st_helens()
    del config["access"]
    assert to_mountain(config, "test").access is None


def test_a_missing_field_names_the_file_and_the_field() -> None:
    config = st_helens()
    del items(config, "stations")[2]["triplet"]
    with pytest.raises(ShapeError, match=r"test\.stations\[2\]: missing triplet"):
        _ = to_mountain(config, "test")


@pytest.mark.parametrize("kind", ["points", "stations"])
def test_a_point_or_station_without_its_grid_cell_fails(kind: str) -> None:
    """The NWS grid cell is chosen once and kept (ADR-0021), never looked up at run time."""
    config = st_helens()
    items(config, kind)[1]["nws_grid"] = None
    with pytest.raises(ShapeError, match=rf"test\.{kind}\[1\]\.nws_grid: expected a string"):
        _ = to_mountain(config, "test")


def test_every_point_and_station_has_its_grid_cell() -> None:
    mountain = read_mountain(ST_HELENS_PATH)
    assert {p.key: p.nws_grid for p in mountain.points}["bivouac"] == "PQR/134,130"
    assert {s.key: s.nws_grid for s in mountain.stations}["sw"] == "PQR/136,131"


def test_an_unknown_season_fails() -> None:
    config = st_helens()
    items(config, "levels")[2]["season"] = "spring"
    with pytest.raises(ShapeError, match="expected one of"):
        _ = to_mountain(config, "test")


def test_a_level_at_an_unknown_point_fails() -> None:
    config = st_helens()
    items(config, "levels")[0]["point"] = "crater"
    with pytest.raises(ShapeError, match="summit names point 'crater'"):
        _ = to_mountain(config, "test")


def test_repeated_station_keys_fail() -> None:
    config = st_helens()
    items(config, "stations")[1]["key"] = "jl"
    with pytest.raises(ShapeError, match="station keys repeat"):
        _ = to_mountain(config, "test")


def test_a_station_named_like_a_point_fails() -> None:
    config = st_helens()
    items(config, "stations")[0]["key"] = "summit"
    with pytest.raises(ShapeError, match="also a point key"):
        _ = to_mountain(config, "test")


def test_a_box_drawn_backwards_fails() -> None:
    config = st_helens()
    box = cast("Json", cast("Json", config["nomads"])["gfs_box"])
    box["west"], box["east"] = box["east"], box["west"]
    with pytest.raises(ShapeError, match="west before east"):
        _ = to_mountain(config, "test")


def estimate_of(config: Json, park: int) -> Json:
    return cast("Json", items(config, "parks")[park]["estimate"])


def test_an_estimate_on_an_unknown_station_fails() -> None:
    config = st_helens()
    part = cast("list[list[Json]]", estimate_of(config, 0)["parts"])[0]
    cast("list[Json]", part[1]["terms"])[0]["station"] = "xx"
    with pytest.raises(ShapeError, match=r"unknown stations \{'xx'\}"):
        _ = to_mountain(config, "test")


def test_a_formula_with_no_stations_fails() -> None:
    config = st_helens()
    part = cast("list[list[Json]]", estimate_of(config, 0)["parts"])[0]
    part[1]["terms"] = []
    with pytest.raises(ShapeError, match="needs at least one station"):
        _ = to_mountain(config, "test")


def test_every_way_an_estimate_can_come_out_needs_its_outcome() -> None:
    config = st_helens()
    outcomes = cast("list[Json]", estimate_of(config, 1)["outcomes"])
    del outcomes[3]
    with pytest.raises(ShapeError, match="expected one outcome for each"):
        _ = to_mountain(config, "test")


def test_a_number_given_as_text_fails() -> None:
    config = copy.deepcopy(st_helens())
    items(config, "points")[0]["lat"] = "46.19"
    with pytest.raises(ShapeError, match="expected a number"):
        _ = to_mountain(config, "test")


def test_a_fraction_where_a_count_goes_fails() -> None:
    config = st_helens()
    items(config, "parks")[0]["elev_ft"] = 2700.5
    with pytest.raises(ShapeError, match="expected a whole number"):
        _ = to_mountain(config, "test")


def test_st_helens_shows_spirit_lake_for_context_only() -> None:
    """Plan 14: Spirit Lake is shown, and no estimate or forecast station list holds it."""
    mountain = read_mountain(ST_HELENS_PATH)
    assert [(s.key, s.name, s.triplet) for s in mountain.context_stations] == [
        ("sp", "Spirit Lake", "777:WA:SNTL")
    ]
    assert mountain.context_stations[0].elev_ft == 3520
    assert "sp" not in {station.key for station in mountain.stations}


def test_a_mountain_without_context_stations_has_none() -> None:
    config = st_helens()
    del config["context_stations"]
    assert to_mountain(config, "test").context_stations == ()


def test_a_context_station_missing_a_field_names_it() -> None:
    config = st_helens()
    del items(config, "context_stations")[0]["elev_ft"]
    with pytest.raises(ShapeError, match=r"test\.context_stations\[0\]: missing elev_ft"):
        _ = to_mountain(config, "test")


def test_a_context_station_with_a_station_s_key_or_triplet_fails() -> None:
    config = st_helens()
    items(config, "context_stations")[0]["key"] = "jl"
    with pytest.raises(ShapeError, match="station keys repeat"):
        _ = to_mountain(config, "test")
    config = st_helens()
    items(config, "context_stations")[0]["triplet"] = "553:WA:SNTL"
    with pytest.raises(ShapeError, match="station triplets repeat"):
        _ = to_mountain(config, "test")


def test_an_estimate_on_a_context_station_fails() -> None:
    """A context station feeds no estimate: a formula may not name it."""
    config = copy.deepcopy(st_helens())
    estimate = cast("Json", items(config, "parks")[0]["estimate"])
    parts = cast("list[list[Json]]", estimate["parts"])
    cast("list[Json]", parts[0][0]["terms"])[0]["station"] = "sp"
    with pytest.raises(ShapeError, match=r"unknown stations \{'sp'\}"):
        _ = to_mountain(config, "test")
