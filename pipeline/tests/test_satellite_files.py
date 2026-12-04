import warnings
from pathlib import Path
from typing import cast

import numpy as np
import pytest
import rasterio
from numpy.typing import NDArray
from rasterio.errors import NotGeoreferencedWarning
from rasterio.transform import from_origin

from pipeline.satellite_files import (
    RasterError,
    Sampling,
    read_elevation,
    read_layer,
    to_grid,
    write_webp,
)
from pipeline.satellite_render import GridFrame
from pipeline.satellite_settings import GRID_CRS, LONLAT_CRS

# A 10 x 10 raster of 20 m pixels; the frame is its middle 4 x 4 pixels at 10 m.
WEST, NORTH = 560_000.0, 5_116_000.0
FRAME = GridFrame(west=WEST + 60, north=NORTH - 60, cell_m=10.0, size=8)


def write_tiff(path: Path, values: NDArray[np.int32 | np.float32], crs: str = GRID_CRS) -> None:
    height, width = cast("tuple[int, int]", values.shape)
    with rasterio.open(
        path,
        "w",
        driver="GTiff",
        width=width,
        height=height,
        count=1,
        dtype=str(values.dtype),
        crs=crs,
        transform=from_origin(WEST, NORTH, 20.0, 20.0),
    ) as dataset:
        dataset.write(values, 1)


def columns_raster() -> NDArray[np.int32]:
    """Each pixel holds its column number."""
    return np.tile(np.arange(10, dtype=np.int32), (10, 1))


def test_a_layer_is_cropped_and_resampled_onto_the_grid(tmp_path: Path) -> None:
    path = tmp_path / "scene.tif"
    write_tiff(path, columns_raster())
    layer = read_layer(str(path), FRAME, Sampling.NEAREST)
    assert layer.dtype == np.int32
    assert layer.shape == (8, 8)
    # The frame starts 60 m (three 20 m pixels) in, and each 20 m pixel is two grid cells.
    assert np.array_equal(layer[0, :], [3, 3, 4, 4, 5, 5, 6, 6])


def test_ground_outside_the_raster_reads_as_no_data(tmp_path: Path) -> None:
    path = tmp_path / "scene.tif"
    write_tiff(path, columns_raster() + 1)
    beyond = GridFrame(west=WEST + 160, north=NORTH, cell_m=20.0, size=4)
    layer = read_layer(str(path), beyond, Sampling.NEAREST)
    assert np.array_equal(layer[0, :], [9, 10, 0, 0])


def test_a_layer_in_another_projection_fails_loudly(tmp_path: Path) -> None:
    path = tmp_path / "scene.tif"
    write_tiff(path, columns_raster(), crs=LONLAT_CRS)
    with pytest.raises(RasterError, match="expected EPSG:32610"):
        _ = read_layer(str(path), FRAME, Sampling.NEAREST)


def test_a_missing_layer_fails_naming_it(tmp_path: Path) -> None:
    with pytest.raises(RasterError, match=r"Reading .*missing\.tif"):
        _ = read_layer(str(tmp_path / "missing.tif"), FRAME, Sampling.NEAREST)


def elevation_bytes(tmp_path: Path, size: int) -> bytes:
    path = tmp_path / "dem.tif"
    with rasterio.open(
        path,
        "w",
        driver="GTiff",
        width=size,
        height=size,
        count=1,
        dtype="float32",
        crs=GRID_CRS,
        transform=from_origin(FRAME.west, FRAME.north, 80.0 / size, 80.0 / size),
    ) as dataset:
        dataset.write(np.full((size, size), 1500.0, dtype=np.float32), 1)
    return path.read_bytes()


def test_elevation_covering_the_grid_is_read(tmp_path: Path) -> None:
    elevation = read_elevation(elevation_bytes(tmp_path, 8), FRAME)
    assert elevation.dtype == np.float32
    assert elevation.shape == (8, 8)
    assert float(elevation.take(0)) == 1500.0


def test_elevation_at_another_size_fails_loudly(tmp_path: Path) -> None:
    with pytest.raises(RasterError, match=r"Elevation is \(16, 16\), expected \(8, 8\)"):
        _ = read_elevation(elevation_bytes(tmp_path, 16), FRAME)


def test_elevation_covering_other_ground_fails_loudly(tmp_path: Path) -> None:
    shifted = GridFrame(west=FRAME.west + 50, north=FRAME.north, cell_m=10.0, size=8)
    with pytest.raises(RasterError, match="Elevation covers"):
        _ = read_elevation(elevation_bytes(tmp_path, 8), shifted)


def test_the_summit_lands_where_utm_zone_10_puts_it() -> None:
    x, y = to_grid(np.array([-122.1944]), np.array([46.1912]))
    assert abs(float(x.take(0)) - 562_164) < 1
    assert abs(float(y.take(0)) - 5_115_607) < 1


def test_the_image_keeps_its_transparency(tmp_path: Path) -> None:
    rgba = np.zeros((6, 10, 4), dtype=np.uint8)
    rgba[3:, :, :3] = 200
    rgba[3:, :, 3] = 255
    path = tmp_path / "view.webp"
    write_webp(path, rgba)
    with warnings.catch_warnings():
        warnings.simplefilter("ignore", NotGeoreferencedWarning)
        with rasterio.open(path) as image:
            alpha = image.read(4)
    assert path.read_bytes()[8:12] == b"WEBP"
    assert np.array_equal(alpha[0, :], [0] * 10)
    assert np.array_equal(alpha[5, :], [255] * 10)


def test_an_image_without_an_alpha_band_is_refused(tmp_path: Path) -> None:
    with pytest.raises(RasterError, match="expected 4 bands, got 3"):
        write_webp(tmp_path / "view.webp", np.zeros((2, 2, 3), dtype=np.uint8))
