"""The composite laid over the elevation grid and seen from the skyline's viewpoint.

Pure numpy; the map projection is passed in. A voxel-space render: each image
column is a ray from the viewpoint, marched outward a step at a time; each
sample's elevation angle (with the earth's curve and refraction) says which
image row it lands on, and the nearest ground covering a row is what shows.
The same scale across and up, so the summit's shape is true.
"""

import math
from collections.abc import Callable
from dataclasses import dataclass
from typing import cast

import numpy as np
from numpy.typing import NDArray

from pipeline.mountain import LatLon
from pipeline.satellite_settings import (
    EARTH_RADIUS_M,
    METERS_PER_DEGREE,
    REFRACTION,
    Scene,
)

type Floats = NDArray[np.float64]
type Indexes = NDArray[np.int32]
type Mask = NDArray[np.bool_]
type Project = Callable[[Floats, Floats], tuple[Floats, Floats]]

NOTHING_SEEN_DEG = -90.0
ALPHA_OPAQUE = 255


@dataclass(frozen=True)
class GridFrame:
    """A square grid in a projected system: its top-left corner, cell size and width."""

    west: float
    north: float
    cell_m: float
    size: int

    def bounds(self) -> tuple[float, float, float, float]:
        span = self.size * self.cell_m
        return self.west, self.north - span, self.west + span, self.north


@dataclass(frozen=True)
class Terrain:
    """Elevation in meters on the grid, and how to put a longitude and latitude on it."""

    elevation: NDArray[np.float32]
    frame: GridFrame
    to_grid: Project


@dataclass(frozen=True)
class ViewMap:
    """For each image pixel: whether ground shows there, and which grid cell it is."""

    hit: Mask
    grid_row: Indexes
    grid_col: Indexes


@dataclass(frozen=True)
class Samples:
    """Every ray sample (step, column): its elevation angle and its grid cell."""

    angle: NDArray[np.float32]
    row: Indexes
    col: Indexes


def scale_px_per_deg(scene: Scene) -> float:
    return scene.width_px / (2 * scene.half_width_deg)


def from_viewpoint(scene: Scene, place: LatLon) -> tuple[float, float]:
    """Meters east and north of the viewpoint, flat over the view's few kilometers."""
    cos_lat = math.cos(math.radians(scene.viewpoint.lat))
    east = (place.lon - scene.viewpoint.lon) * METERS_PER_DEGREE * cos_lat
    north = (place.lat - scene.viewpoint.lat) * METERS_PER_DEGREE
    return east, north


def ray_geometry(scene: Scene) -> tuple[Floats, Floats]:
    """Each column's azimuth (radians) and the distances each ray is sampled at.

    The view is aimed at the summit; the rays reach across the kept circle,
    which is centered on scene.center.
    """
    summit_az = math.degrees(math.atan2(*from_viewpoint(scene, scene.summit)))
    to_center = math.hypot(*from_viewpoint(scene, scene.center))
    offsets = (np.arange(scene.width_px) + 0.5) / scale_px_per_deg(scene)
    azimuths = np.radians(summit_az - scene.half_width_deg + offsets)
    distances = np.arange(
        to_center - scene.radius_m, to_center + scene.radius_m, scene.step_m, dtype=np.float64
    )
    return azimuths, distances


def ray_points(scene: Scene, azimuths: Floats, distance: float) -> tuple[Floats, Floats, Mask]:
    """Every ray's point at this distance: longitude, latitude, and whether it is kept."""
    cos_lat = math.cos(math.radians(scene.viewpoint.lat))
    lat = scene.viewpoint.lat + distance * np.cos(azimuths) / METERS_PER_DEGREE
    lon = scene.viewpoint.lon + distance * np.sin(azimuths) / (METERS_PER_DEGREE * cos_lat)
    from_center = np.hypot(
        (lon - scene.center.lon) * METERS_PER_DEGREE * cos_lat,
        (lat - scene.center.lat) * METERS_PER_DEGREE,
    )
    return lon, lat, from_center <= scene.radius_m


def grid_cells(terrain: Terrain, lon: Floats, lat: Floats) -> tuple[Indexes, Indexes, Mask]:
    """The grid row and column under each point (clipped), and whether it is on the grid."""
    frame = terrain.frame
    x, y = terrain.to_grid(lon, lat)
    col = np.floor((x - frame.west) / frame.cell_m).astype(np.int32)
    row = np.floor((frame.north - y) / frame.cell_m).astype(np.int32)
    inside = (col >= 0) & (col < frame.size) & (row >= 0) & (row < frame.size)
    return np.clip(row, 0, frame.size - 1), np.clip(col, 0, frame.size - 1), inside


def sample_rays(scene: Scene, terrain: Terrain) -> Samples:
    azimuths, distances = ray_geometry(scene)
    shape = (len(distances), scene.width_px)
    samples = Samples(
        angle=np.full(shape, NOTHING_SEEN_DEG, dtype=np.float32),
        row=np.zeros(shape, dtype=np.int32),
        col=np.zeros(shape, dtype=np.int32),
    )
    for step in range(len(distances)):
        distance = float(distances.take(step))
        lon, lat, in_range = ray_points(scene, azimuths, distance)
        row, col, inside = grid_cells(terrain, lon, lat)
        drop = distance * distance / (2 * EARTH_RADIUS_M) * REFRACTION
        rise = terrain.elevation[row, col] - scene.eye_m - drop
        angle = np.degrees(np.arctan2(rise, distance))
        samples.angle[step] = np.where(inside & in_range, angle, NOTHING_SEEN_DEG)
        samples.row[step], samples.col[step] = row, col
    return samples


def picture(samples: Samples, scene: Scene) -> ViewMap:
    """Which sample shows at each image pixel: the nearest ground that covers the row."""
    seen = samples.angle > NOTHING_SEEN_DEG
    if not seen.any():
        raise ValueError("Rendering the satellite view: no ground inside the view")
    scale = scale_px_per_deg(scene)
    low, top = float(samples.angle[seen].min()), float(samples.angle[seen].max())
    height = int((top - low) * scale) + scene.sky_rows
    pixel_row = height - (samples.angle - low) * scale  # smaller is higher
    pixel_row[~seen] = np.inf
    running_top: NDArray[np.float32] = np.minimum.accumulate(pixel_row, axis=0)
    view = ViewMap(
        hit=np.zeros((height, scene.width_px), dtype=np.bool_),
        grid_row=np.zeros((height, scene.width_px), dtype=np.int32),
        grid_col=np.zeros((height, scene.width_px), dtype=np.int32),
    )
    targets = np.arange(height)
    for column in np.nonzero(seen.any(axis=0))[0]:
        reach = -running_top[:, column]
        first = np.searchsorted(reach, -targets - 1, side="left")
        # Nothing is drawn below the nearest ground in view: ground nearer
        # than the radius is left out, not smeared down from the first sample.
        nearest_row = float(running_top[:, column].take(int(np.argmax(seen[:, column]))))
        found = (first < len(reach)) & (targets <= nearest_row)
        rows, steps = targets[found], first[found]
        view.hit[rows, column] = True
        view.grid_row[rows, column] = samples.row[steps, column]
        view.grid_col[rows, column] = samples.col[steps, column]
    return view


def render_view(scene: Scene, terrain: Terrain) -> ViewMap:
    return picture(sample_rays(scene, terrain), scene)


def paint(view: ViewMap, colors: NDArray[np.uint8]) -> NDArray[np.uint8]:
    """The image: each pixel the grid color it shows, transparent where no ground shows."""
    height, width = cast("tuple[int, int]", view.hit.shape)
    rgba = np.zeros((height, width, 4), dtype=np.uint8)
    rgba[view.hit, :3] = colors[view.grid_row[view.hit], view.grid_col[view.hit]]
    rgba[view.hit, 3] = ALPHA_OPAQUE
    return rgba


def seen_values(view: ViewMap, grid_values: Indexes) -> Indexes:
    """The grid value under every pixel where ground shows, one entry per pixel."""
    return grid_values[view.grid_row[view.hit], view.grid_col[view.hit]]
