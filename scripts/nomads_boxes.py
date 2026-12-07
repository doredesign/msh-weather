"""The boxes asked of the NOMADS grib filter for GFS and HRRR: every point with model cells to spare."""

import math
from dataclasses import dataclass

from great_circle import KM_PER_DEGREE_LAT

# --- NOMADS boxes ----------------------------------------------------------------

GFS_CELL_DEG = 0.25  # GFS 0.25 degree grid; box edges on its grid lines
HRRR_CELL_KM = 3.0  # HRRR's 3 km Lambert grid
# The pipeline reads HRRR from the 4 nearest grid points (forecast.py, idw4), and
# its grid is turned against the lines of latitude, so the 4th nearest can lie
# up to 1.12 cells away (a point on a cell edge). Two cells keeps them all in.
HRRR_MARGIN_CELLS = 2
HRRR_SNAP_DEG = 0.05  # HRRR box edges rounded outward to this
BOX_DECIMALS = 4


@dataclass(frozen=True)
class Box:
    north: float
    south: float
    west: float
    east: float


def _snap_down(value: float, step: float) -> float:
    return round(math.floor(round(value / step, 9)) * step, BOX_DECIMALS)


def _snap_up(value: float, step: float) -> float:
    return round(math.ceil(round(value / step, 9)) * step, BOX_DECIMALS)


def gfs_box(points: list[tuple[float, float]]) -> Box:
    """GFS grid lines around every point with at least one 0.25 degree cell to spare."""
    lats = [p[0] for p in points]
    lons = [p[1] for p in points]
    return Box(
        north=_snap_up(max(lats) + GFS_CELL_DEG, GFS_CELL_DEG),
        south=_snap_down(min(lats) - GFS_CELL_DEG, GFS_CELL_DEG),
        west=_snap_down(min(lons) - GFS_CELL_DEG, GFS_CELL_DEG),
        east=_snap_up(max(lons) + GFS_CELL_DEG, GFS_CELL_DEG),
    )


def hrrr_margin_deg(lat: float) -> tuple[float, float]:
    """HRRR_MARGIN_CELLS cells of 3 km in degrees of latitude and of longitude at lat."""
    km = HRRR_MARGIN_CELLS * HRRR_CELL_KM
    return km / KM_PER_DEGREE_LAT, km / (KM_PER_DEGREE_LAT * math.cos(math.radians(lat)))


def hrrr_box(points: list[tuple[float, float]]) -> Box:
    """A box with HRRR_MARGIN_CELLS 3 km cells around every point, snapped outward."""
    lats = [p[0] for p in points]
    lons = [p[1] for p in points]
    lat_margin, lon_margin = hrrr_margin_deg(max(abs(lat) for lat in lats))
    return Box(
        north=_snap_up(max(lats) + lat_margin, HRRR_SNAP_DEG),
        south=_snap_down(min(lats) - lat_margin, HRRR_SNAP_DEG),
        west=_snap_down(min(lons) - lon_margin, HRRR_SNAP_DEG),
        east=_snap_up(max(lons) + lon_margin, HRRR_SNAP_DEG),
    )
