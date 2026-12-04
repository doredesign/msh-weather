import gzip
import json
import re
from pathlib import Path

import numpy as np
import pytest

from pipeline.satellite import grid_frame
from pipeline.satellite_files import to_grid
from pipeline.satellite_render import GridFrame
from pipeline.satellite_settings import ELEVATION_FILE, ELEVATION_INFO_FILE, ElevationField
from pipeline.satellite_terrain import ElevationError, load_elevation

FRAME = GridFrame(west=500_000.0, north=5_100_000.0, cell_m=10.0, size=4)
SUMMIT_HEIGHT_M = 2549.0  # Mount St. Helens, USGS


def keep(folder: Path, decimeters: np.ndarray, frame: GridFrame) -> None:
    folder.mkdir(parents=True, exist_ok=True)
    _ = (folder / ELEVATION_FILE).write_bytes(gzip.compress(decimeters.astype("<u2").tobytes()))
    info = {
        ElevationField.WEST: frame.west,
        ElevationField.NORTH: frame.north,
        ElevationField.SIZE: frame.size,
        ElevationField.CELL_M: frame.cell_m,
    }
    _ = (folder / ELEVATION_INFO_FILE).write_text(json.dumps(info))


def test_the_kept_ground_is_read_in_meters(tmp_path: Path) -> None:
    decimeters = np.arange(16).reshape(4, 4) * 1000
    keep(tmp_path, decimeters, FRAME)
    elevation = load_elevation(FRAME, tmp_path)
    assert elevation.dtype == np.float32
    assert elevation[0, 1] == 100.0
    assert elevation[3, 3] == 1500.0


def test_ground_kept_for_another_grid_fails_loudly(tmp_path: Path) -> None:
    keep(tmp_path, np.zeros((4, 4)), FRAME)
    shifted = GridFrame(west=FRAME.west + 100, north=FRAME.north, cell_m=10.0, size=4)
    with pytest.raises(ElevationError, match=re.escape("run scripts/msh-terrain.py again")):
        _ = load_elevation(shifted, tmp_path)


def test_a_damaged_file_fails_loudly(tmp_path: Path) -> None:
    keep(tmp_path, np.zeros((2, 2)), FRAME)
    with pytest.raises(ElevationError, match="expected 4 x 4"):
        _ = load_elevation(FRAME, tmp_path)


def test_missing_ground_fails_naming_the_folder(tmp_path: Path) -> None:
    with pytest.raises(ElevationError, match=re.escape(str(tmp_path))):
        _ = load_elevation(FRAME, tmp_path)


def test_the_kept_ground_covers_the_refresh_grid() -> None:
    # The file in pipeline/terrain/, on the grid the refresh asks for.
    elevation = load_elevation(grid_frame(to_grid))
    assert float(elevation.max()) == pytest.approx(SUMMIT_HEIGHT_M, abs=15)
    assert float(elevation.min()) > 0
