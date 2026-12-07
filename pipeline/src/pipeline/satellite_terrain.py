"""The mountain's ground for the still: the 10 m elevation grid, kept in the R2 bucket.

scripts/mountain-setup.py fetches it once from USGS 3DEP (public domain) over exactly
the satellite grid; Peter uploads it to the bucket under ground/<mountain id>/
(plan 08, stage B2), and the refresh downloads it into the folder the satellite
step is given. The ground does not change between refreshes, so no refresh
fetches it from USGS. The file must cover the grid the run asks for, cell for
cell, or the run fails loudly.
"""

import gzip
from pathlib import Path

import numpy as np
from numpy.typing import NDArray

from pipeline.json_shape import JsonObject, ShapeError, as_object, field, read_json
from pipeline.satellite_render import GridFrame
from pipeline.satellite_settings import (
    ELEVATION_FILE,
    ELEVATION_INFO_FILE,
    ElevationField,
)

DECIMETERS_PER_METER = 10.0
HEIGHT_DTYPE = "<u2"


class ElevationError(Exception):
    """The kept elevation is missing, damaged, or covers other ground."""


def number_in(info: JsonObject, name: str) -> float:
    value = field(info, name, ELEVATION_INFO_FILE)
    if isinstance(value, bool) or not isinstance(value, int | float):
        raise ShapeError(f"{ELEVATION_INFO_FILE}: expected {name} to be a number, got {value!r}")
    return float(value)


def load_elevation(frame: GridFrame, folder: Path) -> NDArray[np.float32]:
    """Ground height in meters on the grid, row 0 north, column 0 west."""
    try:
        info = as_object(read_json(folder / ELEVATION_INFO_FILE), ELEVATION_INFO_FILE)
        packed = (folder / ELEVATION_FILE).read_bytes()
    except OSError as error:
        raise ElevationError(f"Reading the kept elevation in {folder}: {error}") from error
    size = round(number_in(info, ElevationField.SIZE))
    kept = (
        number_in(info, ElevationField.WEST),
        number_in(info, ElevationField.NORTH),
        number_in(info, ElevationField.CELL_M),
    )
    wanted = (frame.west, frame.north, frame.cell_m)
    if size != frame.size or any(
        abs(got - want) > frame.cell_m / 2 for got, want in zip(kept, wanted, strict=True)
    ):
        kept_text = f"{ELEVATION_INFO_FILE} covers {size} cells from west, north, cell {kept}"
        grid_text = f"the grid is {frame.size} from {wanted}"
        raise ElevationError(f"{kept_text}, but {grid_text}: run scripts/mountain-setup.py again")
    raw = gzip.decompress(packed)
    if len(raw) != size * size * np.dtype(HEIGHT_DTYPE).itemsize:
        raise ElevationError(f"{ELEVATION_FILE} holds {len(raw)} bytes, expected {size} x {size}")
    decimeters = np.frombuffer(raw, dtype=HEIGHT_DTYPE).reshape(size, size)
    return (decimeters.astype(np.float32) / DECIMETERS_PER_METER).astype(np.float32)
