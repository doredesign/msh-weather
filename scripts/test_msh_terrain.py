#!/usr/bin/env python3
"""Checks scripts/msh-terrain.py's circle fit on a made-up cone with a notch cut in one side.

The cone has a crater, a breach that opens its north side down to the base (like the
1980 lateral blast) and a lava flow that sticks out to the southeast. The fit starts
from a point on the south rim, as the real run starts from the summit, and has to
land on the cone's true center.

Usage: python3 -I scripts/test_msh_terrain.py
"""

import importlib.util
import math
import sys
from pathlib import Path

import numpy as np

SCRIPT = Path(__file__).with_name("msh-terrain.py")
spec = importlib.util.spec_from_file_location("msh_terrain", SCRIPT)
assert spec is not None and spec.loader is not None
terrain = importlib.util.module_from_spec(spec)
spec.loader.exec_module(terrain)

CELL_M = 30.0
SIZE = 640  # 19.2 km across, as the real heightmap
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
TOLERANCE_M = 15.0  # half a cell


def notched_cone() -> np.ndarray:
    cols = WEST + (np.arange(SIZE) + 0.5) * CELL_M
    rows = NORTH - (np.arange(SIZE) + 0.5) * CELL_M
    east, north = np.meshgrid(cols, rows)
    dx, dy = east - TRUE_CENTER[0], north - TRUE_CENTER[1]
    r = np.hypot(dx, dy)
    bearing = np.degrees(np.arctan2(dx, dy)) % 360
    height = np.maximum(PEAK_M - SLOPE * r, BASE_M)
    height = np.where(r < CRATER_RADIUS_M, CRATER_FLOOR_M + 0.2 * r, height)
    off_north = np.minimum(bearing, 360 - bearing)
    in_notch = off_north < NOTCH_HALF_WIDTH_DEG
    height = np.where(in_notch, np.minimum(height, NOTCH_FLOOR_M + 0.02 * r), height)
    off_flow = np.abs(bearing - FLOW_BEARING_DEG)
    in_flow = (off_flow < FLOW_HALF_WIDTH_DEG) & (r > 2000)
    return np.where(in_flow, height + FLOW_HEIGHT_M, height).astype(np.float32)


def test_finds_the_true_center_despite_the_notch_and_the_flow() -> None:
    grid = terrain.Grid(notched_cone(), WEST, NORTH, CELL_M)
    center, fits = terrain.find_center(grid, START, HEIGHTS)
    miss = math.hypot(center[0] - TRUE_CENTER[0], center[1] - TRUE_CENTER[1])
    assert miss < TOLERANCE_M, f"fitted center {center} is {miss:.1f} m from the true {TRUE_CENTER}"
    assert all(fit.dropped > 0 for fit in fits), "every height should have dropped the notch's points"


def test_a_plain_fit_would_be_pulled_off_by_the_notch() -> None:
    """Without dropping points, the notch drags the fit away: the test above is not trivial."""
    grid = terrain.Grid(notched_cone(), WEST, NORTH, CELL_M)
    points = terrain.contour_points(grid, TRUE_CENTER, HEIGHTS[2])
    east, north, _ = terrain.fit_circle(points)
    miss = math.hypot(east - TRUE_CENTER[0], north - TRUE_CENTER[1])
    assert miss > 5 * TOLERANCE_M, f"a plain fit missed by only {miss:.1f} m"


def satellite_settings():
    path = SCRIPT.parent.parent / "pipeline" / "src" / "pipeline" / "satellite_settings.py"
    spec = importlib.util.spec_from_file_location("satellite_settings_for_test", path)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


def test_the_grid_is_centered_on_mountain_center() -> None:
    """Plan 03: the heightmap lies exactly under the satellite step's recentered grid."""
    settings = satellite_settings()
    center = settings.MOUNTAIN_CENTER
    east, north = terrain.to_utm(center.lat, center.lon)
    west, south, east_edge, north_edge = terrain.grid_bounds()
    assert abs((west + east_edge) / 2 - east) < 0.01, (west, east_edge, east)
    assert abs((south + north_edge) / 2 - north) < 0.01, (south, north_edge, north)
    assert abs(east_edge - west - 2 * settings.GRID_HALF_M) < 0.01
    assert terrain.CIRCLE_RADIUS_M == settings.MSH_SCENE.radius_m


def test_a_fit_far_from_mountain_center_fails_loudly() -> None:
    setting = (562_578.0, 5_116_235.2)
    assert terrain.check_center((setting[0] + 1.0, setting[1] - 1.0), setting) < 2
    try:
        terrain.check_center((setting[0] + 30.0, setting[1]), setting)
    except ValueError as error:
        assert "30.0 m from MOUNTAIN_CENTER" in str(error), error
    else:
        raise AssertionError("a fit 30 m off was accepted")


def test_utm_round_trip() -> None:
    lat, lon = terrain.SUMMIT
    back = terrain.from_utm(*terrain.to_utm(lat, lon))
    assert abs(back[0] - lat) < 1e-7 and abs(back[1] - lon) < 1e-7, back


if __name__ == "__main__":
    tests = [value for name, value in sorted(globals().items()) if name.startswith("test_")]
    for test in tests:
        test()
        print(f"ok {test.__name__}")
    print(f"{len(tests)} passed", file=sys.stderr)
