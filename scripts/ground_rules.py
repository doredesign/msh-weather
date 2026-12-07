"""The per-mountain ground choices, each a rule over the mountain's own ground (plan 08, stage C).

Every rule gives Mount St. Helens' values back (its config's "ground" block,
chosen by hand in plans 02 and 03) and scales with the mountain:

- contour heights for the center fit: fractions of the summit's height;
- the views' radius: where the ground around the summit stops falling;
- the grid: the radius plus a margin, in whole steps;
- the heightmap's cell: as fine as keeps it near St. Helens' 640 cells across;
- the header view: on the line from the summit through the main base, at a
  distance in proportion to the radius, so every mountain fills the same
  share of the drawing.
"""

import math
from dataclasses import dataclass

import numpy as np

from elevation_grid import Grid

FEET_PER_METER = 1 / 0.3048

# Contour heights for the center fit. St. Helens used 1,500 to 2,250 m every
# 150 m: the cone's flanks above the plain and below the crater rim, whose open
# north side would pull the fit. As fractions of the summit's height (2,549 m)
# that is 0.59 to 0.88, rounded to 50 m. A cone's flanks scale with its height,
# so the same fractions find the flanks of a taller mountain.
CONTOUR_LOW_OF_SUMMIT = 0.59
CONTOUR_HIGH_OF_SUMMIT = 0.88
CONTOUR_COUNT = 6
CONTOUR_ROUND_M = 50.0

# The survey: a coarse grid around the summit, fetched first, that the radius is
# read from. Wide enough to see the ground level out around the biggest
# mountain named so far, coarse enough to stay a few megabytes.
SURVEY_HALF_M = 20_000.0
SURVEY_CELL_M = 30.0

# The views' radius: the first ring around the summit, in RING_STEP_M steps,
# whose median ground is no higher than the next ring's: where the cone's apron
# meets the country around it. On St. Helens that is 9,000 m, its radius since
# plan 03. It is never less than the farthest base plus BASE_MARGIN_M, so every
# base shows in the 3D view, and never more than MAX_RADIUS_M, where the median
# never levels out (the country falls away on one side) and the grid would grow
# past what the satellite step and the browser handle comfortably.
RING_STEP_M = 1000.0
RING_RAYS = 180  # one ray every 2 degrees
BASE_MARGIN_M = 1000.0
MAX_RADIUS_M = 15_000.0

# The grid: the radius plus GRID_MARGIN_M, so the circle's edge never samples off
# the grid, rounded up to GRID_HALF_STEP_M. St. Helens: 9,000 + 600 = 9,600 m
# (1,920 cells of 10 m). A step of 300 m keeps the cells across a multiple of
# 60, so the heightmap's factor (up to 6) and the half-width phone map divide it.
GRID_MARGIN_M = 600.0
GRID_HALF_STEP_M = 300.0
GRID_CELL_M = 10.0  # the satellite step's GRID_CELL_M: Sentinel-2's color bands are 10 m

# The 3D view's heightmap: whole multiples of the 10 m cell, the finest that keeps
# it at most HEIGHTMAP_MAX_CELLS across (St. Helens: 30 m, 640 across, 0.8 MB).
HEIGHTMAP_MAX_CELLS = 640

# The header view (the skyline and the satellite still). St. Helens' viewpoint
# is 22.0 km from the summit, on the line through Marble Mountain Sno-Park, with
# a 9,000 m radius: 2.45 radii. At the same multiple every mountain fills the
# same share of a view VIEW_HALF_WIDTH_DEG either side of the summit. The eye is
# EYE_ABOVE_GROUND_M over the viewpoint's ground, rounded to EYE_ROUND_M (St.
# Helens: ground 906 m, eye 1,000 m), so the whole cone shows over the ridges.
VIEW_DISTANCE_OF_RADIUS = 2.45
VIEW_HALF_WIDTH_DEG = 16.0
EYE_ABOVE_GROUND_M = 100.0
EYE_ROUND_M = 100.0
VIEWPOINT_DECIMALS = 4
CENTER_DECIMALS = 6  # 0.1 m


def contour_heights(summit_ft: int) -> tuple[float, ...]:
    summit_m = summit_ft / FEET_PER_METER
    low = round(summit_m * CONTOUR_LOW_OF_SUMMIT / CONTOUR_ROUND_M) * CONTOUR_ROUND_M
    high = round(summit_m * CONTOUR_HIGH_OF_SUMMIT / CONTOUR_ROUND_M) * CONTOUR_ROUND_M
    step = (high - low) / (CONTOUR_COUNT - 1)
    return tuple(float(round((low + i * step) / CONTOUR_ROUND_M) * CONTOUR_ROUND_M) for i in range(CONTOUR_COUNT))


@dataclass(frozen=True)
class Ring:
    radius_m: float
    median_m: float


def ring_medians(grid: Grid, center: tuple[float, float], out_to_m: float) -> list[Ring]:
    """The median ground on circles around center, every RING_STEP_M out to out_to_m."""
    angles = np.arange(RING_RAYS) * (2 * math.pi / RING_RAYS)
    rings = []
    for radius in np.arange(RING_STEP_M, out_to_m + RING_STEP_M / 2, RING_STEP_M):
        ground = grid.sample(center[0] + np.sin(angles) * radius, center[1] + np.cos(angles) * radius)
        rings.append(Ring(float(radius), float(np.nanmedian(ground))))
    return rings


def foot_of_cone(rings: list[Ring]) -> float | None:
    """The first ring whose median ground is no higher than the next ring's; None if it keeps falling."""
    for ring, after in zip(rings, rings[1:]):
        if after.median_m >= ring.median_m:
            return ring.radius_m
    return None


@dataclass(frozen=True)
class RadiusChoice:
    radius_m: float
    foot_m: float | None  # where the ground stopped falling, if it did within the survey
    farthest_base_m: float
    capped: bool


def choose_radius(rings: list[Ring], farthest_base_m: float) -> RadiusChoice:
    foot = foot_of_cone([r for r in rings if r.radius_m <= MAX_RADIUS_M + RING_STEP_M])
    base_floor = math.ceil((farthest_base_m + BASE_MARGIN_M) / RING_STEP_M) * RING_STEP_M
    wanted = max(foot if foot is not None else MAX_RADIUS_M, base_floor)
    return RadiusChoice(min(wanted, MAX_RADIUS_M), foot, farthest_base_m, wanted > MAX_RADIUS_M or foot is None)


def grid_half_m(radius_m: float) -> float:
    return math.ceil((radius_m + GRID_MARGIN_M) / GRID_HALF_STEP_M) * GRID_HALF_STEP_M


def heightmap_factor(grid_half: float) -> int:
    cells = round(2 * grid_half / GRID_CELL_M)
    factor = math.ceil(cells / HEIGHTMAP_MAX_CELLS)
    if cells % factor:
        raise ValueError(f"a grid of {cells} cells does not divide into heightmap cells of {factor}")
    return factor


def view_distance_m(radius_m: float) -> float:
    return VIEW_DISTANCE_OF_RADIUS * radius_m


def eye_m(ground_m: float) -> float:
    return round((ground_m + EYE_ABOVE_GROUND_M) / EYE_ROUND_M) * EYE_ROUND_M
