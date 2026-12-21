import math
from typing import cast

import numpy as np
import pytest

from pipeline.candidate_grid import (
    Floats,
    GridError,
    GridWeights,
    nearest_weights,
    regular_weights,
    values_at,
)

JUNE_LAKE = (46.14778, -122.15413)
LATS = np.array([45.75, 46.0, 46.25, 46.5])
LONS_EAST_OF_GREENWICH = np.array([237.5, 237.75, 238.0, 238.25, 238.5])
LONS_EITHER_SIDE = LONS_EAST_OF_GREENWICH - 360.0


def plane(lats: Floats, lons: Floats) -> Floats:
    """A field that is flat in both directions, which bilinear weights read exactly."""
    lat_grid, lon_grid = np.meshgrid(lats, lons, indexing="ij")
    return 10.0 * lat_grid + 0.5 * lon_grid


def plane_at(lat: float, lon: float) -> float:
    return 10.0 * lat + 0.5 * lon


def test_a_place_reads_between_the_four_corners_of_its_cell() -> None:
    field = np.array(
        [
            [0.0, 0.0, 0.0, 0.0, 0.0],
            [0.0, 600.0, 800.0, 0.0, 0.0],
            [0.0, 1000.0, 1100.0, 0.0, 0.0],
            [0.0, 0.0, 0.0, 0.0, 0.0],
        ]
    )
    weights = regular_weights(LATS, LONS_EITHER_SIDE, [(46.125, -122.125)])
    assert values_at(field, weights) == (pytest.approx(875.0),)
    assert weights.positions.tolist() == [[6, 7, 11, 12]]
    assert weights.weights.tolist() == [[0.25, 0.25, 0.25, 0.25]]


def test_a_grid_counted_0_to_360_reads_a_place_west_of_greenwich() -> None:
    field = plane(LATS, LONS_EAST_OF_GREENWICH)
    weights = regular_weights(LATS, LONS_EAST_OF_GREENWICH, [JUNE_LAKE])
    assert values_at(field, weights) == (pytest.approx(plane_at(46.14778, 237.84587)),)


def test_a_grid_counted_from_minus_180_reads_the_same_place() -> None:
    field = plane(LATS, LONS_EITHER_SIDE)
    weights = regular_weights(LATS, LONS_EITHER_SIDE, [JUNE_LAKE])
    assert values_at(field, weights) == (pytest.approx(plane_at(*JUNE_LAKE)),)


def test_rows_that_run_north_to_south_read_the_same_as_south_to_north() -> None:
    falling = LATS[::-1].copy()
    weights = regular_weights(falling, LONS_EITHER_SIDE, [JUNE_LAKE, (45.8, -121.6)])
    assert values_at(plane(falling, LONS_EITHER_SIDE), weights) == (
        pytest.approx(plane_at(*JUNE_LAKE)),
        pytest.approx(plane_at(45.8, -121.6)),
    )


def test_a_place_on_a_grid_point_or_the_grids_last_line_reads_that_point() -> None:
    field = plane(LATS, LONS_EITHER_SIDE)
    weights = regular_weights(LATS, LONS_EITHER_SIDE, [(46.0, -122.25), (46.5, -121.5)])
    assert values_at(field, weights) == (
        pytest.approx(plane_at(46.0, -122.25)),
        pytest.approx(plane_at(46.5, -121.5)),
    )


def test_a_place_north_of_the_grid_is_refused() -> None:
    with pytest.raises(GridError, match=r"latitude 47\.0 is outside the grid's 45\.75 to 46\.5"):
        _ = regular_weights(LATS, LONS_EITHER_SIDE, [(47.0, -122.0)])


def test_a_place_east_of_the_grid_is_refused() -> None:
    with pytest.raises(GridError, match=r"longitude 239\.0 is outside the grid's 237\.5 to 238\.5"):
        _ = regular_weights(LATS, LONS_EAST_OF_GREENWICH, [(46.0, -121.0)])


def lambert_like() -> tuple[Floats, Floats]:
    """Five rows and six columns of points, a tenth of a degree apart, counted east of Greenwich."""
    lat_grid, lon_grid = np.meshgrid(
        46.0 + 0.1 * np.arange(5), 237.6 + 0.1 * np.arange(6), indexing="ij"
    )
    return lat_grid.astype(np.float64), lon_grid.astype(np.float64)


def numbers(values: Floats) -> list[float]:
    return cast("list[float]", values.tolist())


def test_the_four_nearest_points_are_found_nearest_first() -> None:
    lats, lons = lambert_like()
    weights = nearest_weights(lats, lons, [(46.11, -122.29)])
    # Row 1 (46.1), column 1 (237.7 east, which is -122.3) is nearest; then its
    # east neighbor, its west neighbor (a degree east is shorter than a degree
    # north), and the point north of it.
    assert weights.positions.tolist() == [[7, 8, 6, 13]]
    shares = numbers(weights.weights.ravel())
    assert sum(shares) == pytest.approx(1.0)
    assert shares[0] == max(shares)


def test_each_point_weighs_one_over_its_distance() -> None:
    lats, lons = lambert_like()
    place = (46.11, -122.29)
    weights = nearest_weights(lats, lons, [place])
    shrink = math.cos(math.radians(place[0]))
    inverse = [
        1 / math.hypot(0.01, 0.01 * shrink),
        1 / math.hypot(0.01, 0.09 * shrink),
        1 / math.hypot(0.01, 0.11 * shrink),
        1 / math.hypot(0.09, 0.01 * shrink),
    ]
    shares = numbers(weights.weights.ravel())
    assert shares == pytest.approx([each / sum(inverse) for each in inverse])


def test_a_place_on_a_point_reads_that_points_value() -> None:
    lats, lons = lambert_like()
    field = np.arange(30, dtype=np.float64).reshape(5, 6)
    weights = nearest_weights(lats, lons, [(46.2, -122.2)])
    assert values_at(field, weights) == (pytest.approx(14.0, abs=1e-3),)


def test_every_place_gets_its_own_four_points() -> None:
    lats, lons = lambert_like()
    weights = nearest_weights(lats, lons, [(46.11, -122.29), (46.35, -121.95), JUNE_LAKE])
    assert weights.positions.shape == (3, 4)
    assert weights.weights.shape == (3, 4)
    assert weights.weights.sum(axis=1).tolist() == pytest.approx([1.0, 1.0, 1.0])


def test_a_place_beside_a_missing_point_reads_as_missing() -> None:
    field = np.array([[1.0, 2.0], [np.nan, 4.0]])
    weights = GridWeights(
        positions=np.array([[0, 1, 2, 3], [0, 1, 1, 3]], dtype=np.intp),
        weights=np.full((2, 4), 0.25),
    )
    missing, whole = values_at(field, weights)
    assert math.isnan(missing)
    assert whole == pytest.approx(2.25)
