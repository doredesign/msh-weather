import math
from dataclasses import replace

import numpy as np
import pytest
from numpy.typing import NDArray

from pipeline.mountain import LatLon
from pipeline.satellite_render import (
    Floats,
    GridFrame,
    Terrain,
    ViewMap,
    paint,
    render_view,
    seen_values,
)
from pipeline.satellite_settings import METERS_PER_DEGREE, Scene

# A small cone of a mountain 11 km north of the viewpoint, on a 40 m grid.
SUMMIT = LatLon(46.0, -122.0)
SCENE = Scene(
    summit=SUMMIT,
    center=SUMMIT,
    viewpoint=LatLon(46.0 - 11_000 / METERS_PER_DEGREE, -122.0),
    eye_m=1000.0,
    radius_m=1000.0,
    half_width_deg=8.0,
    width_px=64,
    sky_rows=6,
    step_m=20.0,
)
FRAME = GridFrame(west=-1200.0, north=1200.0, cell_m=40.0, size=60)
COS_LAT = math.cos(math.radians(SCENE.viewpoint.lat))


def to_grid(lon: Floats, lat: Floats) -> tuple[Floats, Floats]:
    """Meters east and north of the summit: the test grid's own projection."""
    east = (lon - SUMMIT.lon) * METERS_PER_DEGREE * COS_LAT
    north = (lat - SUMMIT.lat) * METERS_PER_DEGREE
    return east, north


def grid_xy() -> tuple[NDArray[np.float64], NDArray[np.float64]]:
    centers = FRAME.west + (np.arange(FRAME.size) + 0.5) * FRAME.cell_m
    x, y = np.meshgrid(centers, -centers)
    return x.astype(np.float64), y.astype(np.float64)


def cone(east_tilt: float = 0.0) -> NDArray[np.float32]:
    """2,000 m at the summit, falling 1 m per meter out; rising east_tilt m per meter east."""
    x, y = grid_xy()
    return (2000.0 - np.hypot(x, y) + east_tilt * x).astype(np.float32)


def view_of(elevation: NDArray[np.float32]) -> ViewMap:
    return render_view(SCENE, Terrain(elevation=elevation, frame=FRAME, to_grid=to_grid))


def test_the_summit_sits_just_under_the_sky_rows() -> None:
    view = view_of(cone())
    first_ground_row = int(np.argmax(view.hit.any(axis=1)))
    assert abs(first_ground_row - SCENE.sky_rows) <= 1
    assert view.hit.shape[1] == SCENE.width_px


def test_the_summit_shows_in_the_middle_column() -> None:
    view = view_of(cone())
    middle = SCENE.width_px // 2
    top = int(np.argmax(view.hit[:, middle]))
    summit_cell = FRAME.size // 2
    assert abs(int(view.grid_row[:, middle].take(top)) - summit_cell) <= 1
    assert abs(int(view.grid_col[:, middle].take(top)) - summit_cell) <= 1


def bottom_of_ground(view: ViewMap, column: int) -> int:
    return int(np.nonzero(view.hit[:, column])[0].max())


def test_ground_below_the_nearest_ground_in_a_column_is_left_empty() -> None:
    # Tilted so the east side's nearest ground stands well above the west side's.
    # Stage A smeared that nearest ground down to the bottom of the image,
    # which drew vertical bars along the bottom edge.
    view = view_of(cone(east_tilt=0.5))
    columns_with_ground = np.nonzero(view.hit.any(axis=0))[0]
    west, east = int(columns_with_ground.min()), int(columns_with_ground.max())
    lowest_row = len(view.hit) - 1
    assert view.hit[lowest_row, :].any()
    assert bottom_of_ground(view, east) < lowest_row - 3
    assert bottom_of_ground(view, west) > bottom_of_ground(view, east)


def test_nothing_in_view_fails_loudly() -> None:
    elsewhere = GridFrame(west=50_000.0, north=50_000.0, cell_m=40.0, size=60)
    terrain = Terrain(elevation=cone(), frame=elsewhere, to_grid=to_grid)
    with pytest.raises(ValueError, match="no ground inside the view"):
        _ = render_view(SCENE, terrain)


def test_paint_copies_grid_colors_and_leaves_the_sky_clear() -> None:
    view = view_of(cone())
    colors = np.zeros((FRAME.size, FRAME.size, 3), dtype=np.uint8)
    colors[..., 0] = np.arange(FRAME.size, dtype=np.uint8)[:, None]  # red = grid row
    image = paint(view, colors)
    assert image.shape == (*view.hit.shape, 4)
    assert np.equal(image[~view.hit, 3], 0).all()
    assert np.equal(image[view.hit, 3], 255).all()
    assert np.array_equal(image[view.hit, 0], view.grid_row[view.hit])


def test_seen_values_has_one_entry_per_ground_pixel() -> None:
    view = view_of(cone())
    values = np.full((FRAME.size, FRAME.size), 7, dtype=np.int32)
    seen = seen_values(view, values)
    assert seen.shape == (int(view.hit.sum()),)
    assert np.equal(seen, 7).all()


def test_grid_frame_bounds() -> None:
    assert FRAME.bounds() == (-1200.0, -1200.0, 1200.0, 1200.0)


# The kept ground's middle 400 m east of the summit, as the mountain's center
# sits off the summit point (plan 03).
CENTER_EAST_M = 400.0
OFF_CENTER = replace(
    SCENE, center=LatLon(SUMMIT.lat, SUMMIT.lon + CENTER_EAST_M / (METERS_PER_DEGREE * COS_LAT))
)


def kept_cells_from(view: ViewMap, east_m: float) -> NDArray[np.float64]:
    """How far each ground pixel's grid cell lies from a point east_m east of the summit."""
    x, y = grid_xy()
    rows, cols = view.grid_row[view.hit], view.grid_col[view.hit]
    return np.hypot(x[rows, cols] - east_m, y[rows, cols])


def test_the_kept_ground_is_measured_from_the_center_not_the_summit() -> None:
    terrain = Terrain(elevation=cone(), frame=FRAME, to_grid=to_grid)
    view = render_view(OFF_CENTER, terrain)
    from_center = kept_cells_from(view, CENTER_EAST_M)
    from_summit = kept_cells_from(view, 0.0)
    assert from_center.max() <= OFF_CENTER.radius_m + FRAME.cell_m
    assert from_summit.max() > OFF_CENTER.radius_m + FRAME.cell_m


def test_the_view_stays_aimed_at_the_summit_when_the_center_moves() -> None:
    terrain = Terrain(elevation=cone(), frame=FRAME, to_grid=to_grid)
    view = render_view(OFF_CENTER, terrain)
    middle = OFF_CENTER.width_px // 2
    top = int(np.argmax(view.hit[:, middle]))
    summit_cell = FRAME.size // 2
    assert abs(int(view.grid_row[:, middle].take(top)) - summit_cell) <= 1
    assert abs(int(view.grid_col[:, middle].take(top)) - summit_cell) <= 1
