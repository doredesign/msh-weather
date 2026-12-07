"""The mountain's skyline as a camera at the header's viewpoint would see it (ADR-0005).

For each compass direction from the viewpoint it finds the highest angle above
the eye of any ground within the views' radius of the summit: the skyline a
photo from there would show, with foreground hills left out. Angles on both
axes share one scale, so the shape is true to life (no vertical stretch). Each
mark (the summit, the mid level's place, each base) is placed on the drawing
where it projects from its real place on the ground, its height from USGS's
point elevation service (1 m lidar where there is some), not the grid.

Writes mountains/<id>/skyline.json: the viewBox, the SVG path and the marks,
which the site imports at build time.
"""

import json
import math
from dataclasses import dataclass
from pathlib import Path

from PIL import Image

from elevation_grid import fetch_degree_grid
from ground_config import SUMMIT_KEY
from polite_fetch import Fetch, log
from utm_zone10 import METERS_PER_DEGREE

GRID_DEG = 0.0004  # pixel size in degrees, the same both ways
# The box asked for: the circle around the summit, edges snapped outward to
# BOX_SNAP_DEG, a whole number of pixels, so every mountain's pixels lie on the
# same lattice of GRID_DEG.
BOX_SNAP_DEG = 0.01
POINT_URL = "https://epqs.nationalmap.gov/v1/json?x={lon}&y={lat}&wkid=4326&units=Feet&includeDate=false"
POINT_VALUE_KEY = "value"
AZ_STEP_DEG = 0.04
EARTH_RADIUS_M = 6_371_000.0
REFRACTION = 0.87  # standard correction to the curvature drop
VIEW_WIDTH = 1000  # SVG units across
RIM_SEARCH_M = 2500.0  # the summit mark is the highest ground this close to the summit point
RIM_SEARCH_STEPS = 80
BOTTOM_MARGIN_DEG = 0.25
FEET_PER_METER = 3.28084
SKYLINE_FILE = "skyline.json"


@dataclass(frozen=True)
class View:
    summit: tuple[float, float]
    radius_m: float  # ground farther than this from the summit is left out
    viewpoint: tuple[float, float]
    eye_m: float  # above sea level
    half_width_deg: float


def skyline_box(summit: tuple[float, float], radius_m: float) -> tuple[float, float, float, float]:
    """(lon0, lat0, lon1, lat1) holding the circle around the summit, snapped outward."""
    lat_half = radius_m / METERS_PER_DEGREE
    lon_half = radius_m / (METERS_PER_DEGREE * math.cos(math.radians(summit[0])))
    lattice = round(BOX_SNAP_DEG / GRID_DEG)

    def snap(value: float, outward) -> float:
        return round(outward(round(value / BOX_SNAP_DEG, 9)) * lattice * GRID_DEG, 4)

    return (
        snap(summit[1] - lon_half, math.floor),
        snap(summit[0] - lat_half, math.floor),
        snap(summit[1] + lon_half, math.ceil),
        snap(summit[0] + lat_half, math.ceil),
    )


def view_angle(view: View, lat: float, lon: float, ground_m: float) -> tuple[float, float]:
    """Compass bearing and angle above the eye, in degrees, of a point seen from the viewpoint."""
    vlat, vlon = view.viewpoint
    east_m = (lon - vlon) * METERS_PER_DEGREE * math.cos(math.radians(vlat))
    north_m = (lat - vlat) * METERS_PER_DEGREE
    dist = math.hypot(east_m, north_m)
    drop = dist * dist / (2 * EARTH_RADIUS_M) * REFRACTION
    return math.degrees(math.atan2(east_m, north_m)), math.degrees(math.atan2(ground_m - view.eye_m - drop, dist))


def skyline(dem: Image.Image, box: tuple[float, float, float, float], view: View) -> tuple[list[float], list[float]]:
    lon0, lat0, lon1, lat1 = box
    width, height = dem.size
    pixels = dem.load()
    vlat, vlon = view.viewpoint
    cos_lat = math.cos(math.radians(vlat))
    best: dict[int, float] = {}
    for y in range(height):
        lat = lat1 - (y + 0.5) / height * (lat1 - lat0)
        north_m = (lat - vlat) * METERS_PER_DEGREE
        for x in range(width):
            lon = lon0 + (x + 0.5) / width * (lon1 - lon0)
            from_summit = math.hypot(
                (lon - view.summit[1]) * METERS_PER_DEGREE * cos_lat, (lat - view.summit[0]) * METERS_PER_DEGREE
            )
            if from_summit > view.radius_m:
                continue
            east_m = (lon - vlon) * METERS_PER_DEGREE * cos_lat
            dist = math.hypot(east_m, north_m)
            drop = dist * dist / (2 * EARTH_RADIUS_M) * REFRACTION
            angle = math.degrees(math.atan2(pixels[x, y] - view.eye_m - drop, dist))
            key = round(math.degrees(math.atan2(east_m, north_m)) / AZ_STEP_DEG)
            if angle > best.get(key, -90.0):
                best[key] = angle
    keys = sorted(best)
    angles: list[float] = []
    for key in range(keys[0], keys[-1] + 1):
        angles.append(best.get(key, angles[-1] if angles else -90.0))
    # Sampling leaves thin dropouts: take a small running max, then smooth lightly.
    angles = [max(angles[max(0, i - 3) : i + 4]) for i in range(len(angles))]
    angles = [sum(w) / len(w) for w in (angles[max(0, i - 2) : i + 3] for i in range(len(angles)))]
    azimuths = [(keys[0] + i) * AZ_STEP_DEG for i in range(len(angles))]
    return azimuths, angles


class SkylineView:
    """Maps a bearing and angle onto the skyline SVG, the same scale across and up."""

    def __init__(self, view: View, azimuths: list[float], angles: list[float], lowest_mark: float) -> None:
        self.summit_az, _ = view_angle(view, view.summit[0], view.summit[1], 0.0)
        half = view.half_width_deg
        self.half_width = half
        self.points = [(a, v) for a, v in zip(azimuths, angles) if abs(a - self.summit_az) <= half]
        self.scale = VIEW_WIDTH / (2 * half)
        # Reach down past the lowest mark, so every marker lands on the drawn mountain.
        self.low = min(min(v for _, v in self.points), lowest_mark) - BOTTOM_MARGIN_DEG
        top = max(v for _, v in self.points)
        self.height = math.ceil((top - self.low) * self.scale) + 2

    def to_svg(self, azimuth: float, angle: float) -> tuple[float, float]:
        x = (azimuth - self.summit_az + self.half_width) * self.scale
        return round(x, 1), round(self.height - (angle - self.low) * self.scale, 1)

    def path(self) -> str:
        coords = " ".join("{},{}".format(*self.to_svg(a, v)) for a, v in self.points)
        return f"M0,{self.height} L{coords} L{VIEW_WIDTH},{self.height} Z"


def bilinear(pixels, size: tuple[int, int], box: tuple[float, float, float, float], lat: float, lon: float) -> float:
    lon0, lat0, lon1, lat1 = box
    width, height = size
    fx = (lon - lon0) / (lon1 - lon0) * width - 0.5
    fy = (lat1 - lat) / (lat1 - lat0) * height - 0.5
    x, y = int(fx), int(fy)
    tx, ty = fx - x, fy - y
    top = pixels[x, y] * (1 - tx) + pixels[x + 1, y] * tx
    bottom = pixels[x, y + 1] * (1 - tx) + pixels[x + 1, y + 1] * tx
    return top * (1 - ty) + bottom * ty


def rim_high_point(dem: Image.Image, box: tuple[float, float, float, float], summit: tuple[float, float]):
    """The highest ground within RIM_SEARCH_M of the summit point: the true top, or a crater's rim."""
    pixels = dem.load()
    best = (summit[0], summit[1], -1.0)
    cos_lat = math.cos(math.radians(summit[0]))
    steps = RIM_SEARCH_STEPS
    for i in range(-steps, steps + 1):
        for j in range(-steps, steps + 1):
            lat = summit[0] + i * RIM_SEARCH_M / steps / METERS_PER_DEGREE
            lon = summit[1] + j * RIM_SEARCH_M / steps / (METERS_PER_DEGREE * cos_lat)
            ground = bilinear(pixels, dem.size, box, lat, lon)
            if ground > best[2]:
                best = (lat, lon, ground)
    return best


def point_elevation_m(fetch: Fetch, lat: float, lon: float) -> float:
    """Ground elevation at one point from USGS's point query service.

    The grid is too coarse for a marker on a steep slope (30 m across a 32 degree
    slope is about 60 ft of height), so markers take their height from this.
    """
    return float(json.loads(fetch(POINT_URL.format(lon=lon, lat=lat)))[POINT_VALUE_KEY]) / FEET_PER_METER


def draw_skyline(fetch: Fetch, view: View, marks: list[tuple[str, float, float]]) -> dict:
    """The skyline JSON: viewBox, path, and each mark (key, lat, lon; the summit mark is found)."""
    box = skyline_box(view.summit, view.radius_m)
    dem = fetch_degree_grid(fetch, box, GRID_DEG)
    log("drawing the skyline")
    azimuths, angles = skyline(dem, box, view)
    places = {}
    for key, lat, lon in marks:
        if key == SUMMIT_KEY:
            lat, lon, _ = rim_high_point(dem, box, view.summit)
        places[key] = (lat, lon, point_elevation_m(fetch, lat, lon))
        log(f"{key}: {places[key][2] * FEET_PER_METER:,.0f} ft")
    lowest = min(view_angle(view, *place)[1] for place in places.values())
    drawing = SkylineView(view, azimuths, angles, lowest)
    landmarks = {}
    for key, (lat, lon, ground) in places.items():
        x, y = drawing.to_svg(*view_angle(view, lat, lon, ground))
        landmarks[key] = {"x": x, "y": y, "ground_ft": round(ground * FEET_PER_METER)}
    return {"viewBox": f"0 0 {VIEW_WIDTH} {drawing.height}", "d": drawing.path(), "landmarks": landmarks}


def write_skyline(drawing: dict, folder: Path) -> Path:
    folder.mkdir(parents=True, exist_ok=True)
    path = folder / SKYLINE_FILE
    path.write_text(json.dumps(drawing, indent=2) + "\n")
    log(f"wrote {path} ({drawing['viewBox']})")
    return path
