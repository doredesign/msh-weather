"""USGS 3DEP elevation grids (public domain, The National Map) and the files made from them.

Two kinds of grid are asked of the 3DEP ImageServer's exportImage:

- a square in UTM zone 10 north at 10 m, centered on the mountain's center:
  the satellite grid, which the 3D view's heightmap and the refresh's
  elevation file are cut from;
- a box in degrees, for the skyline, whose pixels the service keeps square in
  degrees (it widens the extent to fit if the size asked for does not match,
  so the size is worked out from the box and the extent checked on arrival).

Both are checked on arrival: a grid that does not cover exactly what was
asked for fails loudly, so every lookup by position is right.
"""

import gzip
import io
import json
from dataclasses import dataclass
from pathlib import Path

import numpy as np
from PIL import Image

import pipeline_on_path  # noqa: F401  (before the pipeline import below)
from pipeline.satellite_settings import ELEVATION_FILE, ELEVATION_INFO_FILE, ElevationField
from polite_fetch import Fetch, log
from utm_zone10 import UTM_ZONE10_WKID

EXPORT_URL = (
    "https://elevation.nationalmap.gov/arcgis/rest/services/3DEPElevation/ImageServer/exportImage"
    "?bbox={},{},{},{}&bboxSR={wkid}&imageSR={wkid}&size={},{}&format=tiff&pixelType=F32"
    "&interpolation=RSP_BilinearInterpolation&f=image"
)
WGS84_WKID = 4326
TIFF_TIEPOINT_TAG = 33922
TIFF_PIXEL_SCALE_TAG = 33550
DECIMETERS_PER_METER = 10
UINT16_MAX = np.iinfo(np.uint16).max
# The most cells a side one exportImage answer is asked for. Measured 2026-12-07:
# 2,160 cell squares (Mount Hood's grid) came back in 12 s and 2,520 (Mount
# Rainier's) in about 20 s, while 3,120 failed with 500 and 504 every time,
# though the service states 8,000. A tiled grid is not byte for byte the one
# piece answer (the service's reprojection depends on the box asked: St. Helens
# in 4 tiles differed by at most 1.5 mm, 58 of 3.7 million cells by 1 dm once
# rounded), so the limit is the largest size seen to work, which keeps every
# mountain set up so far in one piece; a bigger grid is fetched in tiles.
MAX_TILE_CELLS = 2520
SOURCE = "USGS 3DEP via The National Map elevation service (public domain); scripts/mountain-setup.py"

# The heightmap and the elevation file's names and fields, as the site
# (src/lib/terrainFiles.ts) and the pipeline (satellite_settings.py) read them.
HEIGHTMAP_FILE = "heightmap.u16"
TERRAIN_FILE = "terrain.json"
HEIGHTMAP_FORMAT = "little-endian uint16, ground height in decimeters, row 0 north, column 0 west"


@dataclass(frozen=True)
class Grid:
    """Ground heights in meters on a square UTM grid, row 0 at the north edge."""

    heights: np.ndarray
    west: float
    north: float
    cell_m: float

    def sample(self, east: np.ndarray, north: np.ndarray) -> np.ndarray:
        """Bilinear heights at UTM points; NaN off the grid."""
        col = (east - self.west) / self.cell_m - 0.5
        row = (self.north - north) / self.cell_m - 0.5
        rows, cols = self.heights.shape
        inside = (col >= 0) & (col <= cols - 1.001) & (row >= 0) & (row <= rows - 1.001)
        c0 = np.clip(np.floor(col).astype(np.int64), 0, cols - 2)
        r0 = np.clip(np.floor(row).astype(np.int64), 0, rows - 2)
        tc, tr = col - c0, row - r0
        h = self.heights
        top = h[r0, c0] * (1 - tc) + h[r0, c0 + 1] * tc
        bottom = h[r0 + 1, c0] * (1 - tc) + h[r0 + 1, c0 + 1] * tc
        return np.where(inside, top * (1 - tr) + bottom * tr, np.nan)


def square_bounds(center: tuple[float, float], half_m: float) -> tuple[float, float, float, float]:
    """West, south, east, north of a square half_m each way from a UTM center."""
    east, north = center
    return east - half_m, north - half_m, east + half_m, north + half_m


def tiff_extent(image: Image.Image) -> tuple[float, float, float, float]:
    _, _, _, west, north, _ = image.tag_v2[TIFF_TIEPOINT_TAG]
    scale_x, scale_y, _ = image.tag_v2[TIFF_PIXEL_SCALE_TAG]
    return west, north - scale_y * image.size[1], west + scale_x * image.size[0], north


def tile_spans(size: int, max_cells: int) -> list[tuple[int, int]]:
    """(first cell, cell count) of each tile along one side: as few as fit max_cells, sizes within one cell."""
    count = -(-size // max_cells)
    edges = [size * i // count for i in range(count + 1)]
    return [(a, b - a) for a, b in zip(edges, edges[1:])]


def fetch_utm_box(fetch: Fetch, bounds: tuple[float, float, float, float], cols: int, rows: int, cell_m: float):
    """cols x rows cells over bounds (west, south, east, north), checked to cover exactly that."""
    image = Image.open(io.BytesIO(fetch(EXPORT_URL.format(*bounds, cols, rows, wkid=UTM_ZONE10_WKID))))
    got = tiff_extent(image)
    if image.size != (cols, rows) or any(abs(a - b) > cell_m / 2 for a, b in zip(got, bounds)):
        raise ValueError(f"elevation grid is {image.size} over {got}, expected {(cols, rows)} over {bounds}")
    return np.asarray(image, dtype=np.float32)


def fetch_utm_grid(
    fetch: Fetch, center: tuple[float, float], half_m: float, cell_m: float, max_tile_cells: int = MAX_TILE_CELLS
) -> Grid:
    """The square of ground half_m each way from a UTM center, at cell_m.

    A grid wider than max_tile_cells is asked for in tiles on the grid's own
    cells (each tile's edges a whole number of cells from the grid's corner),
    so the tiles meet with no gap, overlap or shift. The service's heights in a
    tile can differ from a single answer's by millimeters (MAX_TILE_CELLS).
    """
    size = round(2 * half_m / cell_m)
    bounds = square_bounds(center, half_m)
    west, north = bounds[0], bounds[3]
    if size <= max_tile_cells:
        log(f"USGS 3DEP elevation, {size} x {size} at {cell_m:.0f} m")
        return Grid(fetch_utm_box(fetch, bounds, size, size, cell_m), west, north, cell_m)
    spans = tile_spans(size, max_tile_cells)
    log(f"USGS 3DEP elevation, {size} x {size} at {cell_m:.0f} m, in {len(spans) ** 2} tiles")
    heights = np.empty((size, size), dtype=np.float32)
    for r0, rows in spans:
        for c0, cols in spans:
            log(f"  tile at row {r0}, column {c0}: {cols} x {rows}")
            tile_bounds = (
                west + c0 * cell_m,
                north - (r0 + rows) * cell_m,
                west + (c0 + cols) * cell_m,
                north - r0 * cell_m,
            )
            heights[r0 : r0 + rows, c0 : c0 + cols] = fetch_utm_box(fetch, tile_bounds, cols, rows, cell_m)
    return Grid(heights, west, north, cell_m)


def fetch_degree_grid(fetch: Fetch, box: tuple[float, float, float, float], cell_deg: float) -> Image.Image:
    """A box (lon0, lat0, lon1, lat1) at cell_deg both ways, as a float image, row 0 north."""
    size = (round((box[2] - box[0]) / cell_deg), round((box[3] - box[1]) / cell_deg))
    log(f"USGS 3DEP elevation, {size[0]} x {size[1]} at {cell_deg} degrees")
    image = Image.open(io.BytesIO(fetch(EXPORT_URL.format(*box, *size, wkid=WGS84_WKID))))
    got = tiff_extent(image)
    if any(abs(a - b) > cell_deg / 2 for a, b in zip(got, box)):
        raise ValueError(f"elevation grid covers {got}, expected {box}")
    return image


def to_decimeters(heights: np.ndarray) -> np.ndarray:
    return np.clip(np.round(heights * DECIMETERS_PER_METER), 0, UINT16_MAX).astype("<u2")


def coarsen(grid: Grid, factor: int) -> np.ndarray:
    """Each coarse cell the mean of the factor x factor grid cells under it."""
    rows, cols = grid.heights.shape
    f = factor
    return grid.heights[: rows // f * f, : cols // f * f].reshape(rows // f, f, cols // f, f).mean(axis=(1, 3))


def write_heightmap(grid: Grid, factor: int, out_dir: Path, info: dict) -> None:
    """heightmap.u16 for the 3D view, and terrain.json (info, with the heightmap's size added)."""
    out_dir.mkdir(parents=True, exist_ok=True)
    decimeters = to_decimeters(coarsen(grid, factor))
    (out_dir / HEIGHTMAP_FILE).write_bytes(decimeters.tobytes())
    info["heightmap"] = {
        "file": HEIGHTMAP_FILE,
        "format": HEIGHTMAP_FORMAT,
        "columns": int(decimeters.shape[1]),
        "rows": int(decimeters.shape[0]),
        "cell_m": grid.cell_m * factor,
    }
    (out_dir / TERRAIN_FILE).write_text(json.dumps(info, indent=2) + "\n")
    log(f"wrote {out_dir / HEIGHTMAP_FILE} ({decimeters.shape[1]} x {decimeters.shape[0]}) and {TERRAIN_FILE}")


def write_elevation(grid: Grid, out_dir: Path) -> None:
    """The 10 m grid for the refresh's still, in decimeters (the pipeline's satellite_terrain.py)."""
    out_dir.mkdir(parents=True, exist_ok=True)
    decimeters = to_decimeters(grid.heights)
    # mtime=0, so the same ground always gives the same bytes.
    packed = gzip.compress(decimeters.tobytes(), compresslevel=9, mtime=0)
    (out_dir / ELEVATION_FILE).write_bytes(packed)
    info = {
        ElevationField.WEST: grid.west,
        ElevationField.NORTH: grid.north,
        ElevationField.SIZE: int(decimeters.shape[0]),
        ElevationField.CELL_M: grid.cell_m,
        "source": SOURCE,
    }
    (out_dir / ELEVATION_INFO_FILE).write_text(json.dumps(info, indent=2) + "\n")
    log(f"wrote {out_dir / ELEVATION_FILE} ({len(packed) / 1e6:.1f} MB) and {ELEVATION_INFO_FILE}")
