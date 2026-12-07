#!/usr/bin/env python3
"""Checks scripts/mountain-setup.py without the network (plan 08, stage C).

Fetches are answered from responses recorded on 2026-12-04 and saved under
scripts/fixtures/mountain-setup/, named by fixture_name(url). Two are trimmed
to keep them small: the NRCS AWDB station list keeps only the stations within
80 km of Mount St. Helens' or Mount Hood's summit (26 of 919), and NOHRSC's
snow depth file keeps only those stations' lines.

Usage: python3 -I scripts/test_mountain_setup.py
"""

import datetime as dt
import importlib.util
import io
import json
import math
import sys
import tempfile
import urllib.error
from email.message import Message
from pathlib import Path

SCRIPT = Path(__file__).with_name("mountain-setup.py")
spec = importlib.util.spec_from_file_location("mountain_setup", SCRIPT)
assert spec is not None and spec.loader is not None
setup = importlib.util.module_from_spec(spec)
sys.modules[spec.name] = setup  # dataclasses look their module up here
spec.loader.exec_module(setup)

# The script's modules sit beside it; loading it put this folder and the pipeline on the path.
import config_check  # noqa: E402
import great_circle  # noqa: E402
import nomads_boxes  # noqa: E402
import nws_points  # noqa: E402
import polite_fetch  # noqa: E402
import snotel_stations  # noqa: E402

FIXTURES = Path(__file__).parent / "fixtures" / "mountain-setup"
REPO = Path(__file__).resolve().parent.parent
ST_HELENS = json.loads((REPO / "mountains" / "mt-st-helens.json").read_text())
RECORDED_ON = dt.date(2026, 12, 4)

SUMMIT = (45.0, -121.7)
OREGON = "OR"
CALIFORNIA = "CA"
KM_PER_DEGREE = 2 * math.pi * great_circle.EARTH_RADIUS_KM / 360


def recorded(url: str) -> bytes:
    path = FIXTURES / polite_fetch.fixture_name(url)
    if not path.exists():
        raise AssertionError(f"no recorded response for {url} (expected {path.name})")
    return path.read_bytes()


def run_recorded(mountain_id: str, name: str, specs: list, past: set[str]) -> tuple[dict, str]:
    return setup.run_setup(recorded, mountain_id, name, specs, past, "test", RECORDED_ON, "test")


def st_helens_run() -> tuple[dict, str]:
    """St. Helens from its config's own points and heights; marble and lonebutte have past readings."""
    point = {p["key"]: p for p in ST_HELENS["points"]}
    level_elev = {lvl["point"]: lvl["elev_ft"] for lvl in ST_HELENS["levels"]}
    park_elev = {park["point"]: park["elev_ft"] for park in ST_HELENS["parks"]}
    summit = ST_HELENS["summit"]
    specs = [nws_points.PointSpec(setup.SUMMIT_KEY, summit["lat"], summit["lon"], summit["elev_ft"])]
    for key in ("marble", "lonebutte", "bivouac"):
        elev = park_elev.get(key, level_elev.get(key))
        specs.append(nws_points.PointSpec(key, point[key]["lat"], point[key]["lon"], elev))
    return run_recorded("mt-st-helens", ST_HELENS["name"], specs, {"marble", "lonebutte"})


# --- Distance and bearing -------------------------------------------------------------


def test_distance_along_the_equator_and_a_meridian() -> None:
    assert abs(great_circle.distance_km((0, 0), (0, 1)) - KM_PER_DEGREE) < 1e-6
    assert abs(great_circle.distance_km((45, -122), (46, -122)) - KM_PER_DEGREE) < 1e-6
    # A degree of longitude shrinks with the cosine of the latitude.
    east = great_circle.distance_km((60, 0), (60, 1))
    assert abs(east - KM_PER_DEGREE * math.cos(math.radians(60))) < 0.02, east


def test_bearings_point_the_right_way() -> None:
    start = (45.0, -122.0)
    for end, want in (((45.1, -122.0), 0), ((45.0, -121.9), 90), ((44.9, -122.0), 180), ((45.0, -122.1), 270)):
        got = great_circle.bearing_deg(start, end)
        assert great_circle.bearing_gap_deg(got, want) < 0.1, (end, got, want)


def test_june_lake_from_the_st_helens_summit() -> None:
    summit = (ST_HELENS["summit"]["lat"], ST_HELENS["summit"]["lon"])
    june_lake = (46.14778, -122.15413)
    assert abs(great_circle.distance_km(summit, june_lake) - 5.7) < 0.05
    assert great_circle.compass_word(great_circle.bearing_deg(summit, june_lake)) == "SSE"


def test_bearing_gap_wraps_through_north() -> None:
    assert great_circle.bearing_gap_deg(350, 10) == 20
    assert great_circle.bearing_gap_deg(10, 350) == 20
    assert great_circle.bearing_gap_deg(0, 180) == 180
    assert great_circle.bearing_gap_deg(90, 90) == 0


def test_utm_zones() -> None:
    assert great_circle.utm_zone(-122.19) == 10
    assert great_circle.utm_zone(-125.99) == 10
    assert great_circle.utm_zone(-120.01) == 10
    assert great_circle.utm_zone(-120.0) == 11
    assert great_circle.utm_zone(-126.01) == 9


def test_seasons_of_record_count_whole_seasons() -> None:
    today = dt.date(2026, 12, 4)
    assert snotel_stations.seasons_of_record(dt.date(2001, 10, 1), today) == 25  # water years 2002 to 2026
    assert snotel_stations.seasons_of_record(dt.date(2007, 8, 15), today) == 19  # starts with water year 2008
    assert snotel_stations.seasons_of_record(dt.date(2026, 10, 1), today) == 0  # this season is not over


# --- The Q-0013 rule -----------------------------------------------------------------------


def place_at(bearing: float, km: float, origin: tuple[float, float] = SUMMIT) -> tuple[float, float]:
    """The point km away from origin on a bearing, flat over a few km."""
    north = km * math.cos(math.radians(bearing)) / KM_PER_DEGREE
    east = km * math.sin(math.radians(bearing)) / (KM_PER_DEGREE * math.cos(math.radians(origin[0])))
    return origin[0] + north, origin[1] + east


def base(elev_ft: int, state: str = OREGON, bearing: float = 180, km: float = 6) -> object:
    lat, lon = place_at(bearing, km)
    return nws_points.Point("base", lat, lon, elev_ft, "test", None, "PQR/1,1", "PQR", state, "town")


def station(name: str, elev_ft: int, bearing: float, km: float, end: dt.date = dt.date(2100, 1, 1)) -> object:
    lat, lon = place_at(bearing, km)
    return snotel_stations.Station(f"{name}:OR:SNTL", name, OREGON, lat, lon, elev_ft, None, dt.date(1980, 10, 1), end)


def sort(b, stations, past: bool = False):
    return snotel_stations.sort_base(b, SUMMIT, stations, RECORDED_ON, past)


def test_a_station_on_the_same_side_within_reach_is_the_nearest_station() -> None:
    result = sort(base(5000), [station("near", 5900, 190, 12)])
    assert result.sort == snotel_stations.Sort.NEAREST, result
    assert result.station is not None and result.station.gap_ft == 900


def test_the_station_may_be_above_or_below() -> None:
    assert sort(base(5000), [station("below", 4100, 180, 10)]).sort == snotel_stations.Sort.NEAREST
    assert sort(base(5000), [station("above", 5990, 180, 10)]).sort == snotel_stations.Sort.NEAREST
    assert sort(base(5000), [station("too low", 3990, 180, 10)]).sort == snotel_stations.Sort.NONE


def test_more_than_ten_miles_from_the_base_is_too_far() -> None:
    ten_miles = 10 * great_circle.KM_PER_MILE
    assert sort(base(5000), [station("in", 5000, 180, 6 + ten_miles - 0.2)]).sort == snotel_stations.Sort.NEAREST
    result = sort(base(5000), [station("out", 5000, 180, 6 + ten_miles + 0.2)])
    assert result.sort == snotel_stations.Sort.NONE and result.nearby[0].misses == (snotel_stations.Miss.FAR,), result


def test_the_rain_snow_zone_tightens_the_gap_to_500_ft() -> None:
    """A Washington or Oregon base below 4,000 ft allows 500 ft; elsewhere 1,000 ft."""
    six_hundred_above = [station("s", 4100, 180, 10)]
    assert sort(base(3500, OREGON), six_hundred_above).sort == snotel_stations.Sort.NONE
    assert sort(base(3500, "WA"), six_hundred_above).sort == snotel_stations.Sort.NONE
    assert sort(base(3500, CALIFORNIA), six_hundred_above).sort == snotel_stations.Sort.NEAREST
    assert sort(base(4000, OREGON), [station("s", 4600, 180, 10)]).sort == snotel_stations.Sort.NEAREST
    assert sort(base(3500, OREGON), [station("s", 3990, 180, 10)]).sort == snotel_stations.Sort.NEAREST


def test_a_station_round_the_mountain_is_refused() -> None:
    """The base lies south of the summit; the side check compares bearings from the summit."""
    assert sort(base(5000), [station("s", 5000, 180 + 59, 8)]).sort == snotel_stations.Sort.NEAREST
    result = sort(base(5000), [station("s", 5000, 180 + 61, 8)])
    assert result.sort == snotel_stations.Sort.NONE and snotel_stations.Miss.SIDE in result.nearby[0].misses, result
    # Across north: a base at 350 degrees and a station at 20 are 30 degrees apart.
    north_base = base(5000, bearing=350)
    assert sort(north_base, [station("s", 5000, 20, 6)]).sort == snotel_stations.Sort.NEAREST


def test_the_smallest_height_gap_wins_over_the_nearest() -> None:
    result = sort(base(5000), [station("close", 5800, 180, 7), station("level", 5100, 200, 14)])
    assert result.station is not None and result.station.station.name == "level", result


def test_a_station_at_the_base_makes_it_measured() -> None:
    result = sort(base(5000), [station("at", 5250, 180, 6.5)], past=True)
    assert result.sort == snotel_stations.Sort.MEASURED, result


def test_past_readings_make_it_fitted_when_no_station_is_at_the_base() -> None:
    assert sort(base(5000), [station("near", 5600, 180, 9)], past=True).sort == snotel_stations.Sort.FITTED


def test_a_closed_station_is_left_out() -> None:
    closed = station("closed", 5000, 180, 8, end=dt.date(2020, 1, 1))
    assert sort(base(5000), [closed]).sort == snotel_stations.Sort.NONE


# --- NOMADS boxes ----------------------------------------------------------------------------


POINT_SETS = (
    [(46.1912, -122.1944), (46.1298, -122.1712), (46.0443, -121.859), (46.1467, -122.1817)],
    [(45.3733674, -121.6957784), (45.3309, -121.7113)],
    [(41.409, -122.195), (41.3, -122.31)],
    [(46.0, -122.0)],  # on a grid line
)


def test_the_gfs_box_is_on_grid_lines_with_a_cell_to_spare() -> None:
    cell = nomads_boxes.GFS_CELL_DEG
    for points in POINT_SETS:
        box = nomads_boxes.gfs_box(points)
        for edge in (box.north, box.south, box.west, box.east):
            assert abs(edge / cell - round(edge / cell)) < 1e-9, (points, box)
        for lat, lon in points:
            assert box.north - lat >= cell and lat - box.south >= cell, (lat, box)
            assert box.east - lon >= cell and lon - box.west >= cell, (lon, box)


def test_the_hrrr_box_has_two_cells_to_spare() -> None:
    margin_km = nomads_boxes.HRRR_MARGIN_CELLS * nomads_boxes.HRRR_CELL_KM
    for points in POINT_SETS:
        box = nomads_boxes.hrrr_box(points)
        for lat, lon in points:
            for edge in ((box.north, lon), (box.south, lon), (lat, box.west), (lat, box.east)):
                assert great_circle.distance_km((lat, lon), edge) >= margin_km - 1e-6, (lat, lon, edge, box)


# --- Refusals ---------------------------------------------------------------------------------


def test_a_mountain_outside_utm_zone_10_is_refused_before_any_fetch() -> None:
    def no_fetch(url: str) -> bytes:
        raise AssertionError(f"fetched {url}")

    specs = [nws_points.PointSpec(setup.SUMMIT_KEY, 44.0, -119.5, None)]
    try:
        setup.run_setup(no_fetch, "x", None, specs, set(), None, RECORDED_ON, "test")
    except SystemExit as error:
        assert "UTM zone 10" in str(error) and "zone 11" in str(error), error
    else:
        raise AssertionError("a summit in zone 11 was accepted")


def test_a_point_outside_nws_coverage_is_refused() -> None:
    def not_found(url: str) -> bytes:
        raise urllib.error.HTTPError(url, 404, "Not Found", Message(), io.BytesIO(b"{}"))

    specs = [nws_points.PointSpec(setup.SUMMIT_KEY, 49.5, -123.5, 1000)]
    try:
        setup.run_setup(not_found, "x", None, specs, set(), None, RECORDED_ON, "test")
    except SystemExit as error:
        assert "outside NWS coverage" in str(error), error
    else:
        raise AssertionError("a point api.weather.gov does not cover was accepted")


# --- St. Helens from recorded responses -----------------------------------------------------


def test_st_helens_reproduces_its_summit_office_and_grid_cells() -> None:
    """Every point's chosen cell is the config's, Lone Butte and the Bivouac included (ADR-0021)."""
    config, _ = st_helens_run()
    assert config["summit"] == ST_HELENS["summit"]
    assert config["nws_office"] == ST_HELENS["nws_office"]
    drafted = {p["key"]: p["nws_grid"] for p in config["points"]}
    assert drafted == {p["key"]: p["nws_grid"] for p in ST_HELENS["points"]}


def test_st_helens_stations_get_the_configs_grid_cells() -> None:
    config, _ = st_helens_run()
    drafted = {s["triplet"]: s["nws_grid"] for s in config["stations"]}
    for station in ST_HELENS["stations"]:
        assert drafted[station["triplet"]] == station["nws_grid"], station


def test_st_helens_candidates_hold_its_six_stations() -> None:
    """The draft lists every active station within 40 km; the config's six are among them.

    Keys differ on purpose (the draft names them from the station's name), and
    Sheep Canyon's NOHRSC id: NOHRSC now carries SHPW1, which the config leaves null.
    """
    config, _ = st_helens_run()
    drafted = {s["triplet"]: s for s in config["stations"]}
    compared = ("name", "triplet", "lat", "lon", "elev_ft")
    for kept in ST_HELENS["stations"]:
        got = drafted.get(kept["triplet"])
        assert got is not None, f"{kept['name']} is missing from the candidates"
        assert {k: got[k] for k in compared} == {k: kept[k] for k in compared}, (got, kept)
        if kept["triplet"] == "748:WA:SNTL":
            assert kept["nohrsc_id"] is None and got["nohrsc_id"] == "SHPW1"
        else:
            assert got["nohrsc_id"] == kept["nohrsc_id"], (got, kept)
    distances = [great_circle.distance_km((46.1912, -122.1944), (s["lat"], s["lon"])) for s in config["stations"]]
    assert distances == sorted(distances) and max(distances) <= snotel_stations.CANDIDATE_RADIUS_KM


def test_st_helens_boxes_contain_every_point_with_margin() -> None:
    """The boxes may differ from the config's hand-made ones, as long as they cover the points.

    The GFS box comes out the same as the config's; the HRRR box is tighter.
    """
    config, _ = st_helens_run()
    assert config["nomads"]["gfs_box"] == ST_HELENS["nomads"]["gfs_box"]
    hrrr = config["nomads"]["hrrr_box"]
    for point in ST_HELENS["points"]:
        lat, lon = point["lat"], point["lon"]
        lat_margin, lon_margin = nomads_boxes.hrrr_margin_deg(lat)
        assert hrrr["north"] - lat >= lat_margin and lat - hrrr["south"] >= lat_margin, (point, hrrr)
        assert hrrr["east"] - lon >= lon_margin and lon - hrrr["west"] >= lon_margin, (point, hrrr)


def test_st_helens_bases_sort_as_the_rule_says() -> None:
    _, report = st_helens_run()
    assert "### marble\n" in report and "### lonebutte\n" in report
    sections = dict(part.split("\n", 1) for part in report.split("\n### ")[1:])
    assert "**fitted**" in sections["marble"]
    assert "**fitted**" in sections["lonebutte"]
    assert "**nearest-station**: June Lake (553:WA:SNTL)" in sections["bivouac"], sections["bivouac"]


def test_a_draft_cannot_pass_the_reader() -> None:
    config, _ = st_helens_run()
    assert config["levels"][0]["place"] == {"draft": "Name the place at the top, in a climber's words"}
    with tempfile.TemporaryDirectory() as folder:
        path = Path(folder) / "draft.json"
        path.write_text(json.dumps(config))
        error = config_check.check_shape(path)
    assert error is not None and "expected a string, got dict" in error, error
    assert any(d.startswith("levels[1].elev_ft:") for d in config_check.drafts_in(config))


# --- Mount Hood from recorded responses ---------------------------------------------------------


def test_mount_hood_from_its_summit_and_timberline() -> None:
    """Heights from USGS 3DEP; Timberline is nearest-station to Mt Hood Test Site, 559 ft below."""
    specs = [
        nws_points.PointSpec(setup.SUMMIT_KEY, 45.3733674, -121.6957784, None),
        nws_points.PointSpec("timberline", 45.3309, -121.7113, None),
    ]
    config, report = run_recorded("mt-hood", "Mount Hood", specs, set())
    assert config["summit"]["elev_ft"] == 11235
    assert [p["nws_grid"] for p in config["points"]] == ["PQR/143,91", "PQR/143,89"]
    assert config["nws_office"] == "PQR"
    assert config["stations"][0]["triplet"] == "651:OR:SNTL"
    assert "**nearest-station**: Mt Hood Test Site (651:OR:SNTL), 0.7 mi away, 559 ft below the base" in report
    assert "Fifteenmile (1314:OR:SNTL) | 8.9 mi | 31 ft above | 94 degrees | no: other side of the mountain" in report


# --- The bases' grid cells --------------------------------------------------------------------


def test_lone_butte_gets_the_neighbor_closest_to_its_height() -> None:
    _, report = st_helens_run()
    assert (
        "- lonebutte: its own cell PQR/144,123 stands at 3,635 ft, 475 ft above it, more than 300 ft off. "
        "Chosen instead: the neighbor closest to its height, PQR/143,122, at 3,077 ft, 83 ft below it."
    ) in report
    assert "- marble: its own cell PQR/135,129 stands at 2,710 ft, 10 ft above it; kept.\n" in report


def test_a_station_far_from_its_cell_gets_a_neighbor() -> None:
    _, report = st_helens_run()
    assert "- Swift Creek: its own cell PQR/135,130 stands at 4,003 ft, 437 ft below it" in report
    assert "PQR/136,131, at 4,446 ft, 6 ft above it." in report


def test_timberline_gets_a_cell_nearer_its_height() -> None:
    specs = [
        nws_points.PointSpec(setup.SUMMIT_KEY, 45.3733674, -121.6957784, None),
        nws_points.PointSpec("timberline", 45.3309, -121.7113, None),
    ]
    config, report = run_recorded("mt-hood", "Mount Hood", specs, set())
    assert "- timberline: its own cell PQR/142,89 stands at 6,339 ft, 400 ft above it" in report
    assert {p["key"]: p["nws_grid"] for p in config["points"]}["timberline"] == "PQR/143,89"


def test_every_drafted_station_has_a_grid_cell() -> None:
    config, _ = st_helens_run()
    assert all(isinstance(s["nws_grid"], str) for s in config["stations"])


def test_neighbors_surround_the_cell() -> None:
    assert nws_points.neighbor_grids("PQR/10,20") == [
        "PQR/9,19", "PQR/9,20", "PQR/9,21", "PQR/10,19", "PQR/10,21", "PQR/11,19", "PQR/11,20", "PQR/11,21",
    ]


# --- --check ----------------------------------------------------------------------------------


def test_st_helens_config_passes_the_check() -> None:
    assert config_check.check_shape(REPO / "mountains" / "mt-st-helens.json") is None
    rows = config_check.read_source_rows(config_check.DATA_SOURCES)
    # A terrain folder that exists, as r2/terrain/<id>/ does once made, so the
    # 3DEP row is asked for too.
    with tempfile.TemporaryDirectory() as terrain_dir:
        assert config_check.check_sources(ST_HELENS, rows, Path(terrain_dir)) == []
    assert config_check.check_files(ST_HELENS, REPO) == []


def test_a_source_without_a_row_is_reported() -> None:
    rows = config_check.read_source_rows(config_check.DATA_SOURCES)
    config = json.loads(json.dumps(ST_HELENS))
    # An address no row covers (Hood's Forest Service pages have rows since 2026-12-07).
    config["access"]["url"] = "https://status.example.org/road-gate"
    config["parks"][0]["snow"]["fit"] = "Least squares against depths from a ski patrol log."
    missing = config_check.check_sources(config, rows, REPO / "no-such-folder")
    assert len(missing) == 2, missing
    assert "access page" in missing[0] and "past readings" in missing[1], missing


def test_a_named_file_that_does_not_exist_is_reported() -> None:
    config = {"terrain": "r2/terrain/no-such-mountain/terrain.json", "url": "https://example.com/a/b.json"}
    assert config_check.check_files(config, REPO) == ["r2/terrain/no-such-mountain/terrain.json: no such file"]


# --- Each base's snow, the written sources and the ground in a draft ---------------------------------


def test_every_base_gets_a_snow_block_from_its_sort() -> None:
    """Fitted waits on its fit; nearest-station names the station by the key the draft gives it."""
    config, _ = st_helens_run()
    snow = {park["key"]: park["snow"] for park in config["parks"]}
    assert snow["marble"] == {"draft": "Fit the estimate with scripts/fit-estimate.py from the past depth readings"}
    assert snow["bivouac"] == {"kind": "nearest_station", "station": "june-lake"}, snow["bivouac"]
    assert "june-lake" in {s["key"] for s in config["stations"]}


def test_mount_hood_timberline_is_nearest_station_and_the_draft_waits_on_notes_and_ground() -> None:
    specs = [
        nws_points.PointSpec(setup.SUMMIT_KEY, 45.3733674, -121.6957784, None),
        nws_points.PointSpec("timberline", 45.3309, -121.7113, None),
    ]
    config, _ = run_recorded("mt-hood", "Mount Hood", specs, set())
    assert config["parks"][0]["snow"] == {"kind": "nearest_station", "station": "mt-hood-test-site"}
    drafts = config_check.drafts_in(config)
    assert any(d.startswith("notes:") for d in drafts) and any(d.startswith("ground:") for d in drafts), drafts


def test_a_measured_base_needs_its_station_at_the_base() -> None:
    config = json.loads(json.dumps(ST_HELENS))
    june_lake = next(s for s in config["stations"] if s["name"] == "June Lake")
    config["parks"][0]["snow"] = {"kind": "measured", "station": june_lake["key"]}
    (problem,) = config_check.check_snow(config)
    assert problem.startswith("marble: measured, but June Lake is 1.5 mi away and 740 ft above the base"), problem


def test_a_nearest_station_base_must_pass_adr_0018() -> None:
    config = json.loads(json.dumps(ST_HELENS))
    sheep_canyon = next(s for s in config["stations"] if s["name"] == "Sheep Canyon")
    config["parks"][0]["snow"] = {"kind": "nearest_station", "station": sheep_canyon["key"]}
    (problem,) = config_check.check_snow(config)
    assert "fails ADR-0018's rule" in problem and snotel_stations.Miss.SIDE in problem, problem
    config["parks"][0]["snow"] = {"kind": "nearest_station", "station": "no-such-station"}
    assert "is not in the config" in config_check.check_snow(config)[0]


def test_st_helens_snow_passes_the_check() -> None:
    assert config_check.check_snow(ST_HELENS) == []


if __name__ == "__main__":
    import types

    import test_ground_setup  # beside this file; run here so one command runs every setup test

    def tests_in(names: dict) -> list:
        return [v for k, v in sorted(names.items()) if k.startswith("test_") and isinstance(v, types.FunctionType)]

    tests = tests_in(globals()) + tests_in(vars(test_ground_setup))
    for test in tests:
        test()
        print(f"ok {test.__name__}")
    print(f"{len(tests)} passed", file=sys.stderr)
