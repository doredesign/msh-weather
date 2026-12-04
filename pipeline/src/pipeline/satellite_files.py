"""The only module that touches raster files: rasterio (GDAL) reads and writes here.

rasterio ships no type information; typings/rasterio/ declares the calls made
here, and every value read is converted to a numpy type before it leaves.
"""

import warnings
from enum import Enum
from pathlib import Path
from typing import cast

import numpy as np
import rasterio
from numpy.typing import NDArray
from rasterio.enums import Resampling
from rasterio.errors import NotGeoreferencedWarning, RasterioIOError
from rasterio.io import MemoryFile
from rasterio.warp import transform
from rasterio.windows import from_bounds

from pipeline.satellite_render import Floats, GridFrame
from pipeline.satellite_settings import GDAL_OPTIONS, GRID_CRS, LONLAT_CRS, WEBP_QUALITY

WEBP_DRIVER = "WEBP"
UINT8 = "uint8"
RGBA_BANDS = 4


class Sampling(Enum):
    """How a layer is brought onto the grid: categories keep their values, colors blend."""

    NEAREST = Resampling.nearest
    BILINEAR = Resampling.bilinear


class RasterError(Exception):
    """A raster could not be read, or did not cover the grid it was asked for."""


def read_layer(href: str, frame: GridFrame, sampling: Sampling) -> NDArray[np.int32]:
    """One band of a remote image, cropped and resampled onto the grid (0 outside it)."""
    try:
        with rasterio.Env(**GDAL_OPTIONS), rasterio.open(href) as dataset:
            crs = str(dataset.crs)
            if crs != GRID_CRS:
                raise RasterError(f"Reading {href}: in {crs}, expected {GRID_CRS}")
            band = dataset.read(
                1,
                window=from_bounds(*frame.bounds(), transform=dataset.transform),
                out_shape=(frame.size, frame.size),
                resampling=sampling.value,
                boundless=True,
                fill_value=0,
            )
    except RasterioIOError as error:
        raise RasterError(f"Reading {href}: {error}") from error
    return band.astype(np.int32)


def read_elevation(tiff: bytes, frame: GridFrame) -> NDArray[np.float32]:
    """Elevation from a GeoTIFF that must cover exactly the grid, at its size."""
    with MemoryFile(tiff) as memory, memory.open() as dataset:
        bounds = tuple(dataset.bounds)
        # The elevation service widens the extent if pixels would not be
        # square; fail loudly if it did.
        if any(
            abs(got - want) > frame.cell_m / 2
            for got, want in zip(bounds, frame.bounds(), strict=True)
        ):
            raise RasterError(f"Elevation covers {bounds}, expected {frame.bounds()}")
        elevation = dataset.read(1)
    if elevation.shape != (frame.size, frame.size):
        raise RasterError(f"Elevation is {elevation.shape}, expected {(frame.size, frame.size)}")
    return elevation.astype(np.float32)


def to_grid(lon: Floats, lat: Floats) -> tuple[Floats, Floats]:
    """Longitude and latitude (degrees) to the grid's UTM meters."""
    x, y = transform(LONLAT_CRS, GRID_CRS, lon, lat)
    return np.asarray(x, dtype=np.float64), np.asarray(y, dtype=np.float64)


def write_webp(path: Path, rgba: NDArray[np.uint8]) -> None:
    """An RGBA image, as a lossy WebP that keeps its transparency."""
    height, width, bands = cast("tuple[int, int, int]", rgba.shape)
    if bands != RGBA_BANDS:
        raise RasterError(f"Writing {path}: expected {RGBA_BANDS} bands, got {bands}")
    # A picture, not a map: it has no place on the earth, which GDAL warns about.
    with warnings.catch_warnings():
        warnings.simplefilter("ignore", NotGeoreferencedWarning)
        with rasterio.open(
            path,
            "w",
            driver=WEBP_DRIVER,
            width=width,
            height=height,
            count=RGBA_BANDS,
            dtype=UINT8,
            QUALITY=WEBP_QUALITY,
        ) as image:
            image.write(np.moveaxis(rgba, -1, 0))
