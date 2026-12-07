"""The mountain's own center, found from the cone's shape (plan 03) rather than picked.

For each contour height it casts RAY_COUNT rays out from a first guess and
takes the outermost point on each where the ground drops below that height:
one point of the cone's contour per ray. It fits a circle to them by least
squares, drops the points far off the fit (an open crater side, lava flows,
ridges and canyons), and fits again until nothing more drops. The center is
the median of the fitted centers, and the rays are cast again from it until
it settles.
"""

import math
from dataclasses import dataclass

import numpy as np

from elevation_grid import Grid

RAY_COUNT = 720
RAY_STEP_M = 10.0
OUTLIER_MADS = 3.0  # a point further off the fit than this many scaled MADs is dropped
OUTLIER_FLOOR_M = 40.0  # never drop a point closer to the fit than this
MAD_TO_SIGMA = 1.4826
FIT_ROUNDS = 30
CENTER_ROUNDS = 5
CENTER_SETTLED_M = 1.0
MIN_POINTS = 30
# The fit must land this close to the config's center. It moves a little with the
# grid's cell edges and the service's resampling; more than this means the ground
# or the method changed, and the config's center needs a fresh look.
CENTER_AGREES_M = 2.0


@dataclass(frozen=True)
class CircleFit:
    height_m: float
    east: float
    north: float
    radius_m: float
    rms_m: float
    kept: int
    dropped: int
    points: np.ndarray  # every contour point, (n, 2) east and north
    keep: np.ndarray  # which points the final fit used


def contour_points(grid: Grid, center: tuple[float, float], height_m: float, reach_m: float) -> np.ndarray:
    """The outermost point on each ray from center, out to reach_m, where the ground falls below height_m.

    Rays that never reach the height (an open crater) give no point. Returns (n, 2).
    """
    angles = np.arange(RAY_COUNT) * (2 * math.pi / RAY_COUNT)
    reach = np.arange(0.0, reach_m, RAY_STEP_M)
    east = center[0] + np.outer(np.sin(angles), reach)
    north = center[1] + np.outer(np.cos(angles), reach)
    ground = grid.sample(east, north)
    above = np.nan_to_num(ground, nan=-1e9) >= height_m
    points = []
    for ray in range(RAY_COUNT):
        hits = np.flatnonzero(above[ray, :-1] & ~above[ray, 1:])
        if hits.size == 0:
            continue
        i = hits[-1]
        z0, z1 = ground[ray, i], ground[ray, i + 1]
        if np.isnan(z1):
            continue
        along = reach[i] + (z0 - height_m) / (z0 - z1) * RAY_STEP_M
        points.append((center[0] + math.sin(angles[ray]) * along, center[1] + math.cos(angles[ray]) * along))
    return np.array(points, dtype=np.float64).reshape(-1, 2)


def fit_circle(points: np.ndarray) -> tuple[float, float, float]:
    """Least-squares circle (east, north, radius) through points, by the algebraic (Kasa) fit."""
    x, y = points[:, 0], points[:, 1]
    mx, my = x.mean(), y.mean()  # work about the mean, for a well conditioned system
    u, v = x - mx, y - my
    design = np.column_stack([u, v, np.ones_like(u)])
    (a, b, c), *_ = np.linalg.lstsq(design, u * u + v * v, rcond=None)
    cx, cy = a / 2, b / 2
    return mx + cx, my + cy, math.sqrt(c + cx * cx + cy * cy)


def robust_circle(points: np.ndarray, height_m: float) -> CircleFit:
    """Fit, drop the points far off the fit, and fit again until nothing more drops."""
    if len(points) < MIN_POINTS:
        raise ValueError(f"circle fit at {height_m:.0f} m: only {len(points)} contour points")
    keep = np.ones(len(points), dtype=bool)
    for _ in range(FIT_ROUNDS):
        east, north, radius = fit_circle(points[keep])
        off = np.hypot(points[:, 0] - east, points[:, 1] - north) - radius
        mad = float(np.median(np.abs(off[keep] - np.median(off[keep]))))
        limit = max(OUTLIER_MADS * MAD_TO_SIGMA * mad, OUTLIER_FLOOR_M)
        new_keep = np.abs(off) <= limit
        if new_keep.sum() < MIN_POINTS:
            raise ValueError(f"circle fit at {height_m:.0f} m: only {new_keep.sum()} points within {limit:.0f} m")
        if np.array_equal(new_keep, keep):
            break
        keep = new_keep
    rms = float(np.sqrt(np.mean(off[keep] ** 2)))
    return CircleFit(height_m, east, north, radius, rms, int(keep.sum()), int((~keep).sum()), points, keep)


def find_center(
    grid: Grid, start: tuple[float, float], heights: tuple[float, ...], reach_m: float
) -> tuple[tuple[float, float], list[CircleFit]]:
    """The median of each height's fitted center, recast from the last answer until it settles."""
    center = start
    fits: list[CircleFit] = []
    for _ in range(CENTER_ROUNDS):
        fits = [robust_circle(contour_points(grid, center, h, reach_m), h) for h in heights]
        moved_to = (float(np.median([f.east for f in fits])), float(np.median([f.north for f in fits])))
        settled = math.hypot(moved_to[0] - center[0], moved_to[1] - center[1]) < CENTER_SETTLED_M
        center = moved_to
        if settled:
            break
    return center, fits


def check_center(fitted: tuple[float, float], setting: tuple[float, float], config_path: str) -> float:
    """How far the fit lands from the config's center, in meters; fails loudly past CENTER_AGREES_M."""
    off = math.hypot(fitted[0] - setting[0], fitted[1] - setting[1])
    if off > CENTER_AGREES_M:
        raise ValueError(
            f"the circle fit's center (UTM 10N {fitted[0]:.1f} E, {fitted[1]:.1f} N) lies {off:.1f} m"
            f" from the config's ground.center ({setting[0]:.1f} E, {setting[1]:.1f} N), more than"
            f" {CENTER_AGREES_M:.0f} m; check the fit, then update ground.center in {config_path}"
        )
    return off


def spread_m(fits: list[CircleFit], center: tuple[float, float]) -> list[float]:
    """Each height's fitted center's distance from the overall center."""
    return [math.hypot(f.east - center[0], f.north - center[1]) for f in fits]
