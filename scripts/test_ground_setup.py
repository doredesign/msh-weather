#!/usr/bin/env python3
"""Checks the setup script's ground step (plan 08, stage C) on made-up ground, without the network.

The made-up mountain is a cone with a crater, a breach that opens its north side
down to the base (like the 1980 lateral blast) and a lava flow that sticks out
to the southeast, standing on a plain. A fake fetch answers the USGS elevation
services from it, so the whole step runs: the survey, the radius, the center
fit, the files and the skyline.

Run by scripts/test_mountain_setup.py, or alone: python3 -I scripts/test_ground_setup.py
"""

import datetime as dt
import gzip
import io
import json
import math
import sys
import tempfile
import urllib.parse
from pathlib import Path

import numpy as np
from PIL import Image, TiffImagePlugin

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import center_fit  # noqa: E402
import elevation_grid  # noqa: E402
import ground_rules as rules  # noqa: E402
import route_geometry  # noqa: E402
from ground_config import ground_from_config, ground_json, places_from_config  # noqa: E402
from ground_run import run_ground  # noqa: E402
from pipeline.satellite_settings import ELEVATION_FILE, ELEVATION_INFO_FILE, ElevationField  # noqa: E402
from setup_file import Layer, MountainSetup, SetupError, SkylineMark, read_setup  # noqa: E402
from skyline_drawing import GRID_DEG, POINT_URL, POINT_VALUE_KEY, skyline_box  # noqa: E402
from trail_routes import ROUTES_FILE  # noqa: E402
from utm_zone10 import METERS_PER_DEGREE, from_utm, to_utm  # noqa: E402

REPO = HERE.parent
ST_HELENS = json.loads((REPO / "mountains" / "mt-st-helens.json").read_text())

# --- The made-up cone ------------------------------------------------------------------------

CELL_M = 30.0
SIZE = 640  # 19.2 km across, as St. Helens' heightmap
WEST, NORTH = 0.0, SIZE * CELL_M
TRUE_CENTER = (9900.0, 9300.0)  # off the grid's middle on purpose
PEAK_M = 2600.0
BASE_M = 900.0
SLOPE = 0.3  # meters of height per meter out
CRATER_RADIUS_M = 900.0
CRATER_FLOOR_M = 1850.0
NOTCH_HALF_WIDTH_DEG = 30.0  # the breach spans north +/- this
NOTCH_FLOOR_M = 1300.0
FLOW_BEARING_DEG = 135.0
FLOW_HALF_WIDTH_DEG = 8.0
FLOW_HEIGHT_M = 250.0
START = (TRUE_CENTER[0] - 300.0, TRUE_CENTER[1] - 700.0)  # on the south rim
HEIGHTS = (1500.0, 1650.0, 1800.0, 1950.0, 2100.0)
REACH_M = 7000.0
TOLERANCE_M = 15.0  # half a cell


def cone_heights(east: np.ndarray, north: np.ndarray, center: tuple[float, float]) -> np.ndarray:
    dx, dy = east - center[0], north - center[1]
    r = np.hypot(dx, dy)
    bearing = np.degrees(np.arctan2(dx, dy)) % 360
    height = np.maximum(PEAK_M - SLOPE * r, BASE_M)
    height = np.where(r < CRATER_RADIUS_M, CRATER_FLOOR_M + 0.2 * r, height)
    off_north = np.minimum(bearing, 360 - bearing)
    height = np.where(off_north < NOTCH_HALF_WIDTH_DEG, np.minimum(height, NOTCH_FLOOR_M + 0.02 * r), height)
    in_flow = (np.abs(bearing - FLOW_BEARING_DEG) < FLOW_HALF_WIDTH_DEG) & (r > 2000)
    return np.where(in_flow, height + FLOW_HEIGHT_M, height).astype(np.float32)


def notched_cone() -> np.ndarray:
    east, north = np.meshgrid(WEST + (np.arange(SIZE) + 0.5) * CELL_M, NORTH - (np.arange(SIZE) + 0.5) * CELL_M)
    return cone_heights(east, north, TRUE_CENTER)


def test_finds_the_true_center_despite_the_notch_and_the_flow() -> None:
    grid = elevation_grid.Grid(notched_cone(), WEST, NORTH, CELL_M)
    center, fits = center_fit.find_center(grid, START, HEIGHTS, REACH_M)
    miss = math.hypot(center[0] - TRUE_CENTER[0], center[1] - TRUE_CENTER[1])
    assert miss < TOLERANCE_M, f"fitted center {center} is {miss:.1f} m from the true {TRUE_CENTER}"
    assert all(fit.dropped > 0 for fit in fits), "every height should have dropped the notch's points"


def test_a_plain_fit_would_be_pulled_off_by_the_notch() -> None:
    """Without dropping points, the notch drags the fit away: the test above is not trivial."""
    grid = elevation_grid.Grid(notched_cone(), WEST, NORTH, CELL_M)
    points = center_fit.contour_points(grid, TRUE_CENTER, HEIGHTS[2], REACH_M)
    east, north, _ = center_fit.fit_circle(points)
    miss = math.hypot(east - TRUE_CENTER[0], north - TRUE_CENTER[1])
    assert miss > 5 * TOLERANCE_M, f"a plain fit missed by only {miss:.1f} m"


def test_a_fit_far_from_the_configs_center_fails_loudly() -> None:
    setting = (562_578.0, 5_116_235.2)
    assert center_fit.check_center((setting[0] + 1.0, setting[1] - 1.0), setting, "mountains/x.json") < 2
    try:
        center_fit.check_center((setting[0] + 30.0, setting[1]), setting, "mountains/x.json")
    except ValueError as error:
        assert "30.0 m from the config's ground.center" in str(error), error
    else:
        raise AssertionError("a fit 30 m off was accepted")


def test_utm_round_trip() -> None:
    lat, lon = 46.1912, -122.1944
    back = from_utm(*to_utm(lat, lon))
    assert abs(back[0] - lat) < 1e-7 and abs(back[1] - lon) < 1e-7, back


# --- The rules give St. Helens' values back ---------------------------------------------------


def test_the_rules_give_st_helens_contour_heights_grid_and_heightmap() -> None:
    assert rules.contour_heights(ST_HELENS["summit"]["elev_ft"]) == (1500.0, 1650.0, 1800.0, 1950.0, 2100.0, 2250.0)
    assert rules.grid_half_m(ST_HELENS["ground"]["radius_m"]) == ST_HELENS["ground"]["grid_half_m"]
    assert rules.heightmap_factor(ST_HELENS["ground"]["grid_half_m"]) * rules.GRID_CELL_M == 30
    # The ground at St. Helens' viewpoint, from USGS's point service (906 m), gives its eye.
    assert rules.eye_m(906.4) == ST_HELENS["ground"]["view"]["eye_m"]


def test_the_radius_is_where_the_ground_stops_falling() -> None:
    falling = [rules.Ring(r * 1000.0, 2000.0 - 100 * r) for r in range(1, 9)]
    rings = falling + [rules.Ring(9000.0, 1150.0), rules.Ring(10000.0, 1160.0)]
    assert rules.choose_radius(rings, 4000.0).radius_m == 9000.0
    # A base further out than the foot widens the circle to hold it, with a kilometer to spare.
    assert rules.choose_radius(rings, 9500.0).radius_m == 11000.0
    # Ground that keeps falling is held to the most the grid allows.
    still = [rules.Ring(r * 1000.0, 3000.0 - 100 * r) for r in range(1, 20)]
    choice = rules.choose_radius(still, 4000.0)
    assert choice.radius_m == rules.MAX_RADIUS_M and choice.capped and choice.foot_m is None


def test_a_bigger_mountain_gets_a_coarser_heightmap_that_divides_its_grid() -> None:
    for radius in (9000.0, 10000.0, 12000.0, rules.MAX_RADIUS_M):
        half = rules.grid_half_m(radius)
        cells = round(2 * half / rules.GRID_CELL_M)
        factor = rules.heightmap_factor(half)
        assert cells % (2 * factor) == 0 and cells // factor <= rules.HEIGHTMAP_MAX_CELLS, (radius, cells, factor)


def test_the_skyline_box_holds_the_circle_on_the_pixel_lattice() -> None:
    summit = (ST_HELENS["summit"]["lat"], ST_HELENS["summit"]["lon"])
    box = skyline_box(summit, ST_HELENS["ground"]["radius_m"])
    assert box == (-122.32, 46.11, -122.07, 46.28), box
    for edge in box:
        assert abs(edge / GRID_DEG - round(edge / GRID_DEG)) < 1e-6, edge


# --- The config and setup file ------------------------------------------------------------------


def test_st_helens_ground_block_reads_and_writes_back_the_same() -> None:
    block = ground_from_config(ST_HELENS)
    assert block is not None
    assert ground_json(block) == ST_HELENS["ground"]
    assert ground_from_config({**ST_HELENS, "ground": {"draft": "run the ground step"}}) is None


def test_st_helens_bases_are_its_levels_points_and_marble_is_the_main_one() -> None:
    places = places_from_config(ST_HELENS)
    assert list(places.bases) == ["marble", "bivouac"], places.bases
    assert places.main_base == (46.1298, -122.1712)


def test_st_helens_setup_file_reads() -> None:
    setup = read_setup(REPO / "mountains" / "mt-st-helens" / "setup.json", REPO)
    assert [m.level for m in setup.skyline_marks] == ["summit", "mid", "bivouac", "marble"]
    assert [p.layer for p in setup.trails].count(Layer.CLIMBING) == 3
    assert setup.own_lines is not None and setup.own_lines.path_in_repo == "mountains/mt-st-helens/own-routes.geojson"


def test_a_setup_file_naming_an_unknown_landmark_or_layer_is_refused() -> None:
    base = json.loads((REPO / "mountains" / "mt-st-helens" / "setup.json").read_text())
    base["routes"]["own_lines"] = None
    unknown_mark = {**base, "terrain_marks": ["no-such-place"]}
    bad_layer = json.loads(json.dumps(base))
    bad_layer["routes"]["trails"][0]["layer"] = "scenic"
    for broken, says in ((unknown_mark, "no landmark keyed"), (bad_layer, "expected one of")):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "setup.json"
            path.write_text(json.dumps(broken))
            try:
                read_setup(path, REPO)
            except SetupError as error:
                assert says in str(error), error
            else:
                raise AssertionError(f"accepted a setup file that should say {says!r}")


# --- Route lines ----------------------------------------------------------------------------------


def test_a_line_is_cut_exactly_at_the_circle() -> None:
    line = np.array([[-20.0, 0.0], [0.0, 0.0], [20.0, 0.0]])
    (piece,) = route_geometry.clip_to_circle(line, 10.0)
    assert np.allclose(piece, [[-10.0, 0.0], [0.0, 0.0], [10.0, 0.0]]), piece


def test_a_climbing_route_ends_at_its_top() -> None:
    up_then_into_the_crater = [[0, i, h] for i, h in enumerate((100, 200, 300, 400, 350))]
    assert route_geometry.to_the_top(up_then_into_the_crater)[-1][2] == 400
    assert route_geometry.to_the_top(list(reversed(up_then_into_the_crater)))[0][2] == 400


def test_a_stretch_runs_from_its_start_to_the_nearer_end_of_the_other_trail() -> None:
    trail = np.array([[float(x), 0.0] for x in range(0, 1001, 10)])
    other = [np.array([[600.0, 50.0], [600.0, 900.0]])]
    stretch = route_geometry.stretch_between([trail], other, (100.0, 20.0))
    assert stretch[0][0] == 100.0 and stretch[-1][0] == 600.0, stretch


# --- The whole step on the made-up mountain -------------------------------------------------------

SUMMIT_LL = (46.0, -122.5)
CONE_CENTER_UTM = (to_utm(*SUMMIT_LL)[0] + 300.0, to_utm(*SUMMIT_LL)[1] + 400.0)
BASE_LL = from_utm(CONE_CENTER_UTM[0] + 1000.0, CONE_CENTER_UTM[1] - 4000.0)
TIFF_DOUBLE = 12
FEET_PER_METER = 3.28084
EXPORT_PREFIX = elevation_grid.EXPORT_URL.split("?")[0]
POINT_PREFIX = POINT_URL.split("?")[0]
BBOX, BBOX_SR, SIZE_PARAM, POINT_X, POINT_Y = "bbox", "bboxSR", "size", "x", "y"  # the services' parameter names


def geotiff(heights: np.ndarray, west: float, north: float, cell: float) -> bytes:
    tags = TiffImagePlugin.ImageFileDirectory_v2()
    tags[elevation_grid.TIFF_TIEPOINT_TAG] = (0.0, 0.0, 0.0, west, north, 0.0)
    tags.tagtype[elevation_grid.TIFF_TIEPOINT_TAG] = TIFF_DOUBLE
    tags[elevation_grid.TIFF_PIXEL_SCALE_TAG] = (cell, cell, 0.0)
    tags.tagtype[elevation_grid.TIFF_PIXEL_SCALE_TAG] = TIFF_DOUBLE
    out = io.BytesIO()
    Image.fromarray(heights.astype(np.float32), mode="F").save(out, format="TIFF", tiffinfo=tags)
    return out.getvalue()


def made_up_fetch(url: str) -> bytes:
    """Answers the elevation services from the made-up cone, and the trail service with nothing."""
    query = dict(urllib.parse.parse_qsl(urllib.parse.urlsplit(url).query))
    if url.startswith(EXPORT_PREFIX):
        x0, y0, x1, y1 = (float(v) for v in query[BBOX].split(","))
        cols, rows = (int(v) for v in query[SIZE_PARAM].split(","))
        cell_x, cell_y = (x1 - x0) / cols, (y1 - y0) / rows
        xs = x0 + (np.arange(cols) + 0.5) * cell_x
        ys = y1 - (np.arange(rows) + 0.5) * cell_y
        east, north = np.meshgrid(xs, ys)
        if query[BBOX_SR] == str(elevation_grid.WGS84_WKID):  # degrees: flat about the summit, close enough
            origin = to_utm(*SUMMIT_LL)
            north = origin[1] + (north - SUMMIT_LL[0]) * METERS_PER_DEGREE
            east = origin[0] + (east - SUMMIT_LL[1]) * METERS_PER_DEGREE * math.cos(math.radians(SUMMIT_LL[0]))
        return geotiff(cone_heights(east, north, CONE_CENTER_UTM), x0, y1, cell_x)
    if url.startswith(POINT_PREFIX):
        east, north = to_utm(float(query[POINT_Y]), float(query[POINT_X]))
        meters = float(cone_heights(np.array([east]), np.array([north]), CONE_CENTER_UTM)[0])
        return json.dumps({POINT_VALUE_KEY: meters * FEET_PER_METER}).encode()
    return json.dumps({"features": []}).encode()


TILE_TEST_CELL_M = 10.0
TILE_TEST_SIZE = 50
TILE_TEST_WEST = 600835.382588722  # not a whole number of cells, as a real grid's corner is not
TILE_TEST_NORTH = 5133247.050958737
TILE_TEST_MAX = 17  # 50 cells cut into 3 tiles each way


def ground_array() -> np.ndarray:
    """Heights with no pattern a misplaced tile could hide in."""
    return np.random.default_rng(8).uniform(500.0, 3000.0, (TILE_TEST_SIZE, TILE_TEST_SIZE)).astype(np.float32)


def lattice_fetch(heights: np.ndarray, asked: list):
    """Answers the UTM export from a fixed array, refusing a box whose edges are off its cells."""

    def fetch(url: str) -> bytes:
        query = dict(urllib.parse.parse_qsl(urllib.parse.urlsplit(url).query))
        x0, y0, x1, y1 = (float(v) for v in query[BBOX].split(","))
        cols, rows = (int(v) for v in query[SIZE_PARAM].split(","))
        asked.append((x0, y0, x1, y1, cols, rows))
        edges = ((x0 - TILE_TEST_WEST) / TILE_TEST_CELL_M, (TILE_TEST_NORTH - y1) / TILE_TEST_CELL_M)
        assert all(abs(e - round(e)) < 1e-6 for e in edges), f"tile corner off the grid's cells: {edges}"
        assert abs((x1 - x0) / cols - TILE_TEST_CELL_M) < 1e-9 and abs((y1 - y0) / rows - TILE_TEST_CELL_M) < 1e-9
        c0, r0 = (round(e) for e in edges)
        return geotiff(heights[r0 : r0 + rows, c0 : c0 + cols], x0, y1, TILE_TEST_CELL_M)

    return fetch


def tile_test_grid(max_tile_cells: int, asked: list) -> elevation_grid.Grid:
    half = TILE_TEST_SIZE * TILE_TEST_CELL_M / 2
    center = (TILE_TEST_WEST + half, TILE_TEST_NORTH - half)
    fetch = lattice_fetch(ground_array(), asked)
    return elevation_grid.fetch_utm_grid(fetch, center, half, TILE_TEST_CELL_M, max_tile_cells)


def test_a_grid_too_big_for_one_answer_is_fetched_in_tiles_that_stitch_to_the_one_piece_grid() -> None:
    one_asked, tiled_asked = [], []
    one = tile_test_grid(TILE_TEST_SIZE, one_asked)
    tiled = tile_test_grid(TILE_TEST_MAX, tiled_asked)
    assert len(one_asked) == 1 and len(tiled_asked) == 9
    assert np.array_equal(tiled.heights, one.heights) and np.array_equal(one.heights, ground_array())
    assert (tiled.west, tiled.north, tiled.cell_m) == (one.west, one.north, one.cell_m)


def test_every_tile_is_asked_on_the_grids_own_cells_and_within_the_size_limit() -> None:
    asked = []
    tile_test_grid(TILE_TEST_MAX, asked)  # lattice_fetch refuses an edge off the cells
    assert all(cols <= TILE_TEST_MAX and rows <= TILE_TEST_MAX for *_, cols, rows in asked)
    covered = np.zeros((TILE_TEST_SIZE, TILE_TEST_SIZE), dtype=int)
    for x0, _, _, y1, cols, rows in asked:
        c0 = round((x0 - TILE_TEST_WEST) / TILE_TEST_CELL_M)
        r0 = round((TILE_TEST_NORTH - y1) / TILE_TEST_CELL_M)
        covered[r0 : r0 + rows, c0 : c0 + cols] += 1
    assert (covered == 1).all(), "the tiles must cover every cell exactly once"


def test_tile_spans_cover_a_grid_without_gaps_and_keep_under_the_limit() -> None:
    limit = elevation_grid.MAX_TILE_CELLS
    for size in (1920, limit, limit + 1, 2520, 3120):
        spans = elevation_grid.tile_spans(size, limit)
        assert len(spans) == math.ceil(size / limit)
        assert spans[0][0] == 0 and sum(n for _, n in spans) == size
        assert all(a + n == b for (a, n), (b, _) in zip(spans, spans[1:]))
        assert max(n for _, n in spans) - min(n for _, n in spans) <= 1 and max(n for _, n in spans) <= limit


def made_up_config() -> dict:
    return {
        "summit": {"lat": SUMMIT_LL[0], "lon": SUMMIT_LL[1], "elev_ft": round(PEAK_M * FEET_PER_METER)},
        "points": [
            {"key": "summit", "lat": SUMMIT_LL[0], "lon": SUMMIT_LL[1]},
            {"key": "lot", "lat": BASE_LL[0], "lon": BASE_LL[1]},
        ],
        "levels": [
            {"id": "summit", "point": "summit"},
            {"id": "mid", "point": "summit"},
            {"id": "lot", "point": "lot"},
        ],
        "parks": [],
    }


def test_the_ground_step_drafts_a_new_mountains_block_and_files() -> None:
    with tempfile.TemporaryDirectory() as folder:
        root = Path(folder)
        folders = (root / "terrain", root / "ground", root / "mountain")
        result = run_ground(
            made_up_fetch,
            made_up_fetch,
            places_from_config(made_up_config()),
            None,
            None,
            folders,
            "mountains/made-up.json",
            dt.date(2026, 12, 4),
        )
        block = result.block
        miss = math.dist(to_utm(*block.center), CONE_CENTER_UTM)
        assert miss < TOLERANCE_M, f"the center is {miss:.1f} m from the cone's"
        # The cone meets the plain 5,667 m out, so the ring at 6 km is the first level one past the foot.
        assert block.radius_m == 6000.0 and block.grid_half_m == 6600.0, block
        assert block.half_width_deg == rules.VIEW_HALF_WIDTH_DEG
        info = json.loads((folders[0] / elevation_grid.TERRAIN_FILE).read_text())
        size = round(2 * block.grid_half_m / rules.GRID_CELL_M) // rules.heightmap_factor(block.grid_half_m)
        assert (info["heightmap"]["columns"], info["heightmap"]["rows"]) == (size, size)
        assert (folders[0] / elevation_grid.HEIGHTMAP_FILE).stat().st_size == size * size * 2
        kept = json.loads((folders[1] / ELEVATION_INFO_FILE).read_text())
        assert kept[ElevationField.SIZE] == round(2 * block.grid_half_m / rules.GRID_CELL_M)
        heights = np.frombuffer(gzip.decompress((folders[1] / ELEVATION_FILE).read_bytes()), dtype="<u2")
        rim_m = PEAK_M - SLOPE * CRATER_RADIUS_M  # the crater's rim is the top
        assert abs(heights.max() / 10 - rim_m) < 5 and heights.min() / 10 == BASE_M, (heights.max(), heights.min())
        skyline = json.loads((folders[2] / "skyline.json").read_text())
        assert list(skyline["landmarks"]) == ["summit", "lot"], skyline["landmarks"]
        assert skyline["landmarks"]["summit"]["y"] < skyline["landmarks"]["lot"]["y"]
        assert any("no mark for mid" in line for line in result.report), result.report
        assert any(line.startswith("## Trail candidates") for line in result.report)


def test_a_mountain_that_picks_no_routes_still_gets_a_routes_file_with_none() -> None:
    """The 3D view and the upload's terrain checks read routes.json for every mountain (Rainier picks none, Q-0022)."""
    config = made_up_config()
    lat, lon = from_utm(*CONE_CENTER_UTM)
    config["ground"] = {
        "center": {"lat": round(lat, 6), "lon": round(lon, 6)},
        "grid_half_m": 6600,
        "radius_m": 6000,
        "view": {"viewpoint": {"lat": 45.8, "lon": -122.45}, "eye_m": 1000, "half_width_deg": 16},
    }
    marks = (SkylineMark("summit", None), SkylineMark("lot", None))  # a setup file marks its levels, as Rainier's does
    no_picks = MountainSetup((), (), marks, (), (), None, ())
    for setup in (None, no_picks):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            folders = (root / "terrain", root / "ground", root / "mountain")
            run_ground(
                made_up_fetch,
                made_up_fetch,
                places_from_config(config),
                ground_from_config(config),
                setup,
                folders,
                "x",
                dt.date(2026, 12, 4),
            )
            routes = json.loads((folders[0] / ROUTES_FILE).read_text())
            assert routes["routes"] == [], (setup, routes)
            assert routes["circle_radius_m"] == 6000.0, routes


def test_the_ground_step_checks_a_finished_block_and_keeps_its_values() -> None:
    config = made_up_config()
    lat, lon = from_utm(*CONE_CENTER_UTM)
    config["ground"] = {
        "center": {"lat": round(lat, 6), "lon": round(lon, 6)},
        "grid_half_m": 6600,
        "radius_m": 6000,
        "view": {"viewpoint": {"lat": 45.8, "lon": -122.45}, "eye_m": 1000, "half_width_deg": 16},
    }
    with tempfile.TemporaryDirectory() as folder:
        root = Path(folder)
        folders = (root / "terrain", root / "ground", root / "mountain")
        existing = ground_from_config(config)
        result = run_ground(
            made_up_fetch, made_up_fetch, places_from_config(config), existing, None, folders, "x", dt.date(2026, 12, 4)
        )
        assert result.block == existing
        info = json.loads((folders[0] / elevation_grid.TERRAIN_FILE).read_text())
        assert info["viewpoint"]["eye_m"] == 1000.0 and info["circle_radius_m"] == 6000.0
        assert info["fitted_center"]["from_center_m"] < center_fit.CENTER_AGREES_M


if __name__ == "__main__":
    tests = [value for name, value in sorted(globals().items()) if name.startswith("test_")]
    for test in tests:
        test()
        print(f"ok {test.__name__}")
    print(f"{len(tests)} passed", file=sys.stderr)
