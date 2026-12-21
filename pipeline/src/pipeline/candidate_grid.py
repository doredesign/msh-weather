"""A field's value at a place, from the grid points around it. Pure numpy.

Either way a place gets four grid points and a weight for each, worked out
once per grid and used for every field on it:

- a regular grid (rows of latitude, columns of longitude): the four corners
  of the cell the place is in, weighted bilinearly;
- a Lambert grid (HRRR, RRFS): the four nearest points, weighted by one over
  their distance, as forecast.py reads the HRRR.

Only across the ground: no value is moved up or down to the place's height.
"""

import math
from bisect import bisect_right
from collections.abc import Sequence
from dataclasses import dataclass
from typing import cast

import numpy as np
from numpy.typing import NDArray

from pipeline.candidate_settings import DISTANCE_FLOOR, NEAREST_POINTS

type Floats = NDArray[np.float64]
type LatLon = tuple[float, float]

FULL_TURN = 360.0
HALF_TURN = 180.0


class GridError(Exception):
    """A place is not on the grid it was asked for."""


@dataclass(frozen=True)
class GridWeights:
    """For each place: four grid points, as positions in the flattened field, and their weights.

    Both are shaped (places, 4), and each place's weights add up to 1.
    """

    positions: NDArray[np.intp]
    weights: Floats


def regular_weights(lats: Floats, lons: Floats, places: Sequence[LatLon]) -> GridWeights:
    """Bilinear weights on a grid whose rows are `lats` and columns `lons`, rising or falling."""
    rows, columns = _numbers(lats), _numbers(lons)
    width = len(columns)
    west = min(columns[0], columns[-1])
    positions: list[list[int]] = []
    weights: list[list[float]] = []
    for lat, lon in places:
        row, next_row, down = _bracket(rows, lat, "latitude")
        # The grid's own way of counting east: 0 to 360 for GFS, -180 to 180 for ECMWF.
        east = west + (lon - west) % FULL_TURN
        column, next_column, across = _bracket(columns, east, "longitude")
        positions.append(
            [
                row * width + column,
                row * width + next_column,
                next_row * width + column,
                next_row * width + next_column,
            ]
        )
        weights.append(
            [(1 - down) * (1 - across), (1 - down) * across, down * (1 - across), down * across]
        )
    return GridWeights(np.array(positions, dtype=np.intp), np.array(weights, dtype=np.float64))


def nearest_weights(lats: Floats, lons: Floats, places: Sequence[LatLon]) -> GridWeights:
    """Inverse-distance weights of the four nearest points, from each point's own position."""
    flat_lats, flat_lons = lats.ravel(), lons.ravel()
    positions: list[NDArray[np.intp]] = []
    weights: list[Floats] = []
    for lat, lon in places:
        east = (flat_lons - lon + HALF_TURN) % FULL_TURN - HALF_TURN
        squared = (flat_lats - lat) ** 2 + (east * math.cos(math.radians(lat))) ** 2
        nearest = np.argpartition(squared, NEAREST_POINTS)[:NEAREST_POINTS]
        nearest = nearest[np.argsort(squared[nearest])]
        inverse = 1 / np.sqrt(squared[nearest] + DISTANCE_FLOOR)
        positions.append(nearest.astype(np.intp))
        weights.append(inverse / inverse.sum())
    return GridWeights(np.stack(positions), np.stack(weights))


def values_at(field: Floats, weights: GridWeights) -> tuple[float, ...]:
    """The field at each place. A place with a missing point among its four reads NaN."""
    weighted = (field.ravel()[weights.positions] * weights.weights).sum(axis=1)
    return tuple(_numbers(weighted))


def _numbers(values: Floats) -> list[float]:
    return cast("list[float]", values.tolist())


def _bracket(axis: list[float], value: float, what: str) -> tuple[int, int, float]:
    """The two grid lines a value sits between, and how far it is toward the second (0 to 1)."""
    falling = axis[0] > axis[-1]
    rising = axis[::-1] if falling else axis
    if not rising[0] <= value <= rising[-1]:
        raise GridError(f"{what} {value} is outside the grid's {rising[0]} to {rising[-1]}")
    low = min(bisect_right(rising, value) - 1, len(rising) - 2)
    share = (value - rising[low]) / (rising[low + 1] - rising[low])
    if falling:
        last = len(axis) - 1
        return last - low, last - low - 1, share
    return low, low + 1, share
