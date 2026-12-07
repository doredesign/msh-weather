import copy
import json
from pathlib import Path
from typing import cast

import pytest

from pipeline.json_shape import ShapeError
from pipeline.mountain import (
    Estimate,
    LatLon,
    MeasuredAtBase,
    MonthDay,
    NearestStation,
    NoSnowNumber,
    NoteFor,
    Season,
    SourceKind,
    TextWindow,
)
from pipeline.mountain_page import RouteLayer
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
    return cast("Json", items(config, "parks")[park]["snow"])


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


def test_st_helens_sno_parks_are_fitted_estimates() -> None:
    mountain = read_mountain(ST_HELENS_PATH)
    assert [type(park.snow) for park in mountain.parks] == [Estimate, Estimate]


@pytest.mark.parametrize(
    ("snow", "expected"),
    [
        ({"kind": "measured", "station": "jl"}, MeasuredAtBase(station="jl")),
        ({"kind": "nearest_station", "station": "sw"}, NearestStation(station="sw")),
        ({"kind": "none"}, NoSnowNumber()),
    ],
)
def test_a_base_snow_can_be_measured_nearest_or_none(snow: Json, expected: object) -> None:
    config = st_helens()
    items(config, "parks")[1]["snow"] = snow
    assert to_mountain(config, "test").parks[1].snow == expected


def test_an_unknown_snow_kind_fails() -> None:
    config = st_helens()
    items(config, "parks")[0]["snow"] = {"kind": "guessed"}
    with pytest.raises(ShapeError, match=r"parks\[0\]\.snow\.kind: expected one of"):
        _ = to_mountain(config, "test")


def test_a_measured_base_on_an_unknown_station_fails() -> None:
    config = st_helens()
    items(config, "parks")[0]["snow"] = {"kind": "measured", "station": "xx"}
    with pytest.raises(ShapeError, match=r"marble's snow names unknown stations \{'xx'\}"):
        _ = to_mountain(config, "test")


def test_the_written_sources_read_in_order() -> None:
    mountain = read_mountain(ST_HELENS_PATH)
    assert [(source.key, source.note_for) for source in mountain.notes] == [
        ("cliff_mass", NoteFor.FORECASTERS),
        ("mshi_conditions", "marble"),
        ("parks_marble", "marble"),
        ("parks_lone_butte", "lonebutte"),
    ]
    assert mountain.notes[0].kind is SourceKind.BLOG_FEED
    assert mountain.notes[1].window == TextWindow(
        start="Last update", ends=("CLIMBING ROUTE INFORMATION", "Northwest Avalanche Center")
    )


def test_a_note_for_an_unknown_sno_park_fails() -> None:
    config = st_helens()
    items(config, "notes")[2]["note_for"] = "timberline"
    with pytest.raises(ShapeError, match="parks_marble is for 'timberline'"):
        _ = to_mountain(config, "test")


def test_written_source_keys_must_not_repeat() -> None:
    config = st_helens()
    items(config, "notes")[2]["key"] = "mshi_conditions"
    with pytest.raises(ShapeError, match="written source keys repeat"):
        _ = to_mountain(config, "test")


def test_a_window_with_no_end_fails() -> None:
    config = st_helens()
    cast("Json", items(config, "notes")[1]["window"])["ends"] = []
    with pytest.raises(ShapeError, match="a window needs at least one end"):
        _ = to_mountain(config, "test")


def test_the_ground_reads_as_the_satellite_step_had_it() -> None:
    ground = read_mountain(ST_HELENS_PATH).ground
    assert ground.center == LatLon(46.196817, -122.188954)
    assert (ground.grid_half_m, ground.radius_m) == (9600.0, 9000.0)
    assert ground.view.viewpoint == LatLon(46.0, -122.1218)
    assert (ground.view.eye_m, ground.view.half_width_deg) == (1000.0, 16.0)


def test_a_view_wider_than_its_grid_fails() -> None:
    config = st_helens()
    cast("Json", config["ground"])["radius_m"] = 9700
    with pytest.raises(ShapeError, match="within the grid's grid_half_m"):
        _ = to_mountain(config, "test")


def test_the_access_page_says_when_the_base_is_usually_closed() -> None:
    access = read_mountain(ST_HELENS_PATH).access
    assert access is not None
    assert (access.usually_closed_from, access.usually_closed_to) == (
        MonthDay(12, 15),
        MonthDay(5, 15),
    )


def test_a_usually_closed_day_that_does_not_exist_fails() -> None:
    config = st_helens()
    access = cast("Json", config["access"])
    cast("Json", access["usually_closed"])["to"] = {"month": 13, "day": 1}
    with pytest.raises(ShapeError, match=r"test\.access\.usually_closed: no such day"):
        _ = to_mountain(config, "test")


def page_of(config: Json) -> Json:
    return cast("Json", config["page"])


def test_the_page_words_read_as_written() -> None:
    page = read_mountain(ST_HELENS_PATH).page
    assert page.station_order == ("pc", "jl", "sm", "sc", "sl", "sw")
    assert page.coarse_model_ft == 3300
    assert page.aim_height_m == 1450
    assert page.opening_closer == 0.84
    assert page.nwac_weather_line is not None
    assert [park for park, _ in page.about_estimate] == ["marble", "lonebutte"]
    assert [text.layer for text in page.route_layers] == [
        RouteLayer.CLIMBING,
        RouteLayer.LOOWIT,
        RouteLayer.ROADS,
        RouteLayer.TRAILS,
    ]
    assert [link.park for link in page.links].count("lonebutte") == 4


def test_hood_has_no_estimate_words_and_two_route_layers() -> None:
    page = read_mountain(config_path("mt-hood")).page
    assert (page.coarse_model_ft, page.calibration_credit, page.about_estimate) == (None, None, ())
    assert [text.layer for text in page.route_layers] == [RouteLayer.CLIMBING, RouteLayer.LOOWIT]


def test_a_station_order_missing_a_station_fails() -> None:
    config = st_helens()
    page_of(config)["station_order"] = ["pc", "jl"]
    with pytest.raises(ShapeError, match=r"test\.page\.station_order: must list each station once"):
        _ = to_mountain(config, "test")


def test_a_link_for_an_unknown_sno_park_fails() -> None:
    config = st_helens()
    cast("list[Json]", page_of(config)["links"])[0]["park"] = "paradise"
    with pytest.raises(ShapeError, match="names unknown sno-park paradise"):
        _ = to_mountain(config, "test")


def test_estimate_words_for_an_unknown_sno_park_fail() -> None:
    config = st_helens()
    cast("Json", page_of(config)["about_estimate"])["paradise"] = "Measured at the base."
    with pytest.raises(ShapeError, match="paradise is not a sno-park"):
        _ = to_mountain(config, "test")


def test_an_unknown_route_layer_fails() -> None:
    config = st_helens()
    cast("list[Json]", page_of(config)["route_layers"])[0]["layer"] = "ski_lifts"
    with pytest.raises(ShapeError, match=r"route_layers\[0\]\.layer: expected one of"):
        _ = to_mountain(config, "test")


def test_a_route_layer_named_twice_fails() -> None:
    config = st_helens()
    layers = cast("list[Json]", page_of(config)["route_layers"])
    layers[1]["layer"] = "climbing"
    with pytest.raises(ShapeError, match="layers repeat"):
        _ = to_mountain(config, "test")
