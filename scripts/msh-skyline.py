#!/usr/bin/env python3
"""Mount St. Helens skyline, as a camera would see it, from USGS 3DEP elevation data.

Downloads a 3DEP elevation grid around the mountain (public domain, USGS The
National Map), then for each compass direction from a viewpoint finds the
highest angle above the eye of any ground within SUMMIT_RADIUS_M of the summit.
That is the skyline a photo from the viewpoint would show, with foreground
hills left out. Angles on both axes share one scale, so the shape is true to
life (no vertical stretch).

Writes an SVG path to the output file as a small JS module. With --json, also
writes the skyline (viewBox, path and landmarks) as JSON, for the site to import
at build time.

Usage: python3 -I scripts/msh-skyline.py <out.js> [--json <out.json>]
"""

import json
import math
import sys
import tempfile
import time
import urllib.error
import urllib.request
from pathlib import Path

from PIL import Image

USER_AGENT = "msh-weather (+https://msh-weather.nodecreek.com)"
BBOX = (-122.42, 46.02, -121.98, 46.27)  # lon0, lat0, lon1, lat1
GRID_DEG = 0.0004  # pixel size in degrees, the same both ways
# The service keeps pixels square in degrees and widens the extent to fit if the size
# asked for doesn't match, so the size is derived from BBOX and checked on arrival.
GRID_SIZE = (round((BBOX[2] - BBOX[0]) / GRID_DEG), round((BBOX[3] - BBOX[1]) / GRID_DEG))
TIFF_TIEPOINT_TAG = 33922
FETCH_TRIES = 4
POINT_URL = "https://epqs.nationalmap.gov/v1/json?x={lon}&y={lat}&wkid=4326&units=Feet&includeDate=false"
POINT_VALUE_KEY = "value"
FETCH_RETRY_S = 5
TIFF_PIXEL_SCALE_TAG = 33550
DEM_URL = (
    "https://elevation.nationalmap.gov/arcgis/rest/services/3DEPElevation/ImageServer/exportImage"
    "?bbox={},{},{},{}&bboxSR=4326&imageSR=4326&size={},{}&format=tiff&pixelType=F32"
    "&interpolation=RSP_BilinearInterpolation&f=image"
)
SUMMIT = (46.1912, -122.1944)  # lat, lon
# About 22 km south-southeast of the summit, on the line through Marble Mountain Sno-Park,
# with the eye 1,000 m up (a ridge-top view, so the whole cone shows).
VIEWPOINT = (46.000, -122.1218)
EYE_M = 1000.0
SUMMIT_RADIUS_M = 9000.0
HALF_WIDTH_DEG = 16.0  # how far either side of the summit the skyline runs
AZ_STEP_DEG = 0.04
EARTH_RADIUS_M = 6_371_000.0
REFRACTION = 0.87  # standard correction to the curvature drop
VIEW_WIDTH = 1000  # SVG units across
MARBLE_MOUNTAIN = (46.1298, -122.1712)  # lat, lon of the sno-park
CLIMBERS_BIVOUAC = (46.1467, -122.1817)  # lat, lon, as the forecast pipeline uses
MONITOR_ROCK = (46.17252, -122.19075)  # lat, lon, 6,001 ft, given by Peter 2026-12-03
RIM_SEARCH_M = 2500.0
BOTTOM_MARGIN_DEG = 0.25
CROSS_SECTION_PAST_SUMMIT_M = 1500.0  # carry on past the summit into the crater
CROSS_SECTION_STEP_M = 30.0
FEET_PER_METER = 3.28084


def log(message: str) -> None:
    print(f"{time.strftime('%H:%M:%S')} {message}", file=sys.stderr)


def check_extent(dem: Image.Image) -> None:
    """Fail loudly unless the grid covers exactly BBOX, so every lat, lon lookup is right."""
    _, _, _, west, north, _ = dem.tag_v2[TIFF_TIEPOINT_TAG]
    scale_x, scale_y, _ = dem.tag_v2[TIFF_PIXEL_SCALE_TAG]
    got = (west, north - scale_y * dem.size[1], west + scale_x * dem.size[0], north)
    if any(abs(a - b) > GRID_DEG / 2 for a, b in zip(got, BBOX)):
        raise ValueError(f"elevation grid covers {got}, expected {BBOX}")


def fetch_dem(path: Path) -> None:
    """Download the grid, retrying FETCH_TRIES times: the service answers 502 now and then."""
    url = DEM_URL.format(*BBOX, *GRID_SIZE)
    request = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    for attempt in range(1, FETCH_TRIES + 1):
        try:
            with urllib.request.urlopen(request, timeout=120) as response:
                path.write_bytes(response.read())
            return
        except urllib.error.HTTPError as error:
            if attempt == FETCH_TRIES:
                raise
            log(f"elevation service answered {error.code}; retrying in {FETCH_RETRY_S} s")
            time.sleep(FETCH_RETRY_S)


def skyline(dem: Image.Image) -> tuple[list[float], list[float]]:
    lon0, lat0, lon1, lat1 = BBOX
    width, height = dem.size
    pixels = dem.load()
    vlat, vlon = VIEWPOINT
    cos_lat = math.cos(math.radians(vlat))
    best: dict[int, float] = {}
    for y in range(height):
        lat = lat1 - (y + 0.5) / height * (lat1 - lat0)
        north_m = (lat - vlat) * 111_320
        for x in range(width):
            lon = lon0 + (x + 0.5) / width * (lon1 - lon0)
            from_summit = math.hypot((lon - SUMMIT[1]) * 111_320 * cos_lat, (lat - SUMMIT[0]) * 111_320)
            if from_summit > SUMMIT_RADIUS_M:
                continue
            east_m = (lon - vlon) * 111_320 * cos_lat
            dist = math.hypot(east_m, north_m)
            drop = dist * dist / (2 * EARTH_RADIUS_M) * REFRACTION
            angle = math.degrees(math.atan2(pixels[x, y] - EYE_M - drop, dist))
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


def view_angle(lat: float, lon: float, ground_m: float) -> tuple[float, float]:
    """Compass bearing and angle above the eye, in degrees, of a point seen from VIEWPOINT."""
    vlat, vlon = VIEWPOINT
    east_m = (lon - vlon) * 111_320 * math.cos(math.radians(vlat))
    north_m = (lat - vlat) * 111_320
    dist = math.hypot(east_m, north_m)
    drop = dist * dist / (2 * EARTH_RADIUS_M) * REFRACTION
    return math.degrees(math.atan2(east_m, north_m)), math.degrees(math.atan2(ground_m - EYE_M - drop, dist))


class SkylineView:
    """Maps a bearing and angle onto the skyline SVG, the same scale across and up."""

    def __init__(self, azimuths: list[float], angles: list[float], lowest_mark: float) -> None:
        self.summit_az, _ = view_angle(SUMMIT[0], SUMMIT[1], 0.0)
        self.points = [(a, v) for a, v in zip(azimuths, angles) if abs(a - self.summit_az) <= HALF_WIDTH_DEG]
        self.scale = VIEW_WIDTH / (2 * HALF_WIDTH_DEG)
        # Reach down past the lowest landmark, so every marker lands on the drawn mountain.
        self.low = min(min(v for _, v in self.points), lowest_mark) - BOTTOM_MARGIN_DEG
        top = max(v for _, v in self.points)
        self.height = math.ceil((top - self.low) * self.scale) + 2

    def to_svg(self, azimuth: float, angle: float) -> tuple[float, float]:
        x = (azimuth - self.summit_az + HALF_WIDTH_DEG) * self.scale
        return round(x, 1), round(self.height - (angle - self.low) * self.scale, 1)

    def path(self) -> str:
        coords = " ".join("{},{}".format(*self.to_svg(a, v)) for a, v in self.points)
        return f"M0,{self.height} L{coords} L{VIEW_WIDTH},{self.height} Z"


def bilinear(pixels, width: int, height: int, lat: float, lon: float) -> float:
    lon0, lat0, lon1, lat1 = BBOX
    fx = (lon - lon0) / (lon1 - lon0) * width - 0.5
    fy = (lat1 - lat) / (lat1 - lat0) * height - 0.5
    x, y = int(fx), int(fy)
    tx, ty = fx - x, fy - y
    top = pixels[x, y] * (1 - tx) + pixels[x + 1, y] * tx
    bottom = pixels[x, y + 1] * (1 - tx) + pixels[x + 1, y + 1] * tx
    return top * (1 - ty) + bottom * ty


def cross_section(dem: Image.Image) -> list[list[int]]:
    """The ground along a straight line from Marble Mountain Sno-Park through the summit.

    Runs CROSS_SECTION_PAST_SUMMIT_M beyond the summit so the crater rim shows.
    Returns [meters from the sno-park, elevation in feet] pairs every
    CROSS_SECTION_STEP_M, so base, mid-mountain and summit can be marked on it
    at their real elevations.
    """
    width, height = dem.size
    pixels = dem.load()
    cos_lat = math.cos(math.radians(SUMMIT[0]))
    north_m = (SUMMIT[0] - MARBLE_MOUNTAIN[0]) * 111_320
    east_m = (SUMMIT[1] - MARBLE_MOUNTAIN[1]) * 111_320 * cos_lat
    to_summit = math.hypot(north_m, east_m)
    points: list[list[int]] = []
    along = 0.0
    while along <= to_summit + CROSS_SECTION_PAST_SUMMIT_M:
        lat = MARBLE_MOUNTAIN[0] + north_m * along / to_summit / 111_320
        lon = MARBLE_MOUNTAIN[1] + east_m * along / to_summit / (111_320 * cos_lat)
        points.append([round(along), round(bilinear(pixels, width, height, lat, lon) * FEET_PER_METER)])
        along += CROSS_SECTION_STEP_M
    return points


def rim_high_point(pixels, size: tuple[int, int]) -> tuple[float, float, float]:
    """The highest ground within RIM_SEARCH_M of SUMMIT: the crater rim's top.

    SUMMIT is the coordinate the forecast pipeline uses, which falls inside the crater.
    """
    best = (SUMMIT[0], SUMMIT[1], -1.0)
    cos_lat = math.cos(math.radians(SUMMIT[0]))
    steps = 80
    for i in range(-steps, steps + 1):
        for j in range(-steps, steps + 1):
            lat = SUMMIT[0] + i * RIM_SEARCH_M / steps / 111_320
            lon = SUMMIT[1] + j * RIM_SEARCH_M / steps / (111_320 * cos_lat)
            ground = bilinear(pixels, size[0], size[1], lat, lon)
            if ground > best[2]:
                best = (lat, lon, ground)
    return best


def point_elevation_m(lat: float, lon: float) -> float:
    """Ground elevation at one point from USGS's point query service (1 m lidar here).

    The grid is too coarse for a marker on a steep slope (30 m across a 32 degree slope is
    about 60 ft of height), so markers take their height from this instead.
    """
    url = POINT_URL.format(lon=lon, lat=lat)
    request = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    for attempt in range(1, FETCH_TRIES + 1):
        try:
            with urllib.request.urlopen(request, timeout=60) as response:
                return float(json.loads(response.read())[POINT_VALUE_KEY]) / FEET_PER_METER
        except urllib.error.HTTPError as error:
            if attempt == FETCH_TRIES:
                raise
            log(f"point elevation service answered {error.code}; retrying in {FETCH_RETRY_S} s")
            time.sleep(FETCH_RETRY_S)
    raise AssertionError("unreachable")


def landmark_places(dem: Image.Image) -> dict[str, tuple[float, float, float]]:
    """Where each forecast level sits on the skyline drawing, at its real place on the ground.

    Mid-mountain is Monitor Rock, on the Monitor Ridge climbing route at about 6,000 ft.
    The summit is the rim's high point found on the grid. Every marker's height comes from
    the point elevation service, not the grid.
    """
    rim_lat, rim_lon, _ = rim_high_point(dem.load(), dem.size)
    spots = {"summit": (rim_lat, rim_lon), "mid": MONITOR_ROCK, "bivouac": CLIMBERS_BIVOUAC, "marble": MARBLE_MOUNTAIN}
    places = {}
    for name, (lat, lon) in spots.items():
        places[name] = (lat, lon, point_elevation_m(lat, lon))
        log(f"{name}: {places[name][2] * FEET_PER_METER:,.0f} ft")
    return places


def place_landmarks(places: dict[str, tuple[float, float, float]], view: SkylineView) -> dict[str, dict[str, float]]:
    out: dict[str, dict[str, float]] = {}
    for name, (lat, lon, ground) in places.items():
        x, y = view.to_svg(*view_angle(lat, lon, ground))
        out[name] = {"x": x, "y": y, "ground_ft": round(ground * FEET_PER_METER)}
    return out


JSON_FLAG = "--json"


def parse_args(argv: list[str]) -> tuple[str, str | None]:
    """The JS module's path, and the JSON file's path when --json is given."""
    if len(argv) == 1:
        return argv[0], None
    if len(argv) == 3 and argv[1] == JSON_FLAG:
        return argv[0], argv[2]
    raise SystemExit(f"usage: python3 -I scripts/msh-skyline.py <out.js> [{JSON_FLAG} <out.json>]")


def main(out: str, json_out: str | None) -> None:
    with tempfile.TemporaryDirectory() as tmp:
        dem_path = Path(tmp) / "dem.tif"
        log("downloading USGS 3DEP elevation grid")
        fetch_dem(dem_path)
        dem = Image.open(dem_path)
        check_extent(dem)
        log("computing skyline")
        azimuths, angles = skyline(dem)
        log("computing the cross-section from Marble Mountain to the crater")
        profile = cross_section(dem)
        places = landmark_places(dem)
        lowest = min(view_angle(*place)[1] for place in places.values())
        view = SkylineView(azimuths, angles, lowest)
        marks = place_landmarks(places, view)
    view_height = view.height
    path = view.path()
    skyline_data = {"viewBox": f"0 0 {VIEW_WIDTH} {view_height}", "d": path, "landmarks": marks}
    module = (
        "// Mount St. Helens from USGS 3DEP elevation data (public domain).\n"
        "// Generated by scripts/msh-skyline.py; do not edit by hand.\n"
        "// MSH_SKYLINE: the skyline a camera sees from about 22 km south-southeast, as an SVG path,\n"
        "// and landmarks: where summit, mid-mountain (Monitor Rock, 6,000 ft), Climbers Bivouac\n"
        "// and Marble Mountain Sno-Park sit on that drawing, as SVG x, y and the ground's elevation.\n"
        f"window.MSH_SKYLINE = {json.dumps(skyline_data)};\n"
        "// MSH_PROFILE: the ground on a straight line from Marble Mountain Sno-Park through the summit\n"
        "// and 1.5 km into the crater, as [meters from the sno-park, elevation ft]. The 30 m grid\n"
        "// rounds the rim down a little; the true summit is 8,363 ft.\n"
        f"window.MSH_PROFILE = {json.dumps(profile, separators=(',', ':'))};\n"
    )
    Path(out).write_text(module)
    log(f"wrote {out} (viewBox 0 0 {VIEW_WIDTH} {view_height})")
    if json_out is not None:
        Path(json_out).parent.mkdir(parents=True, exist_ok=True)
        Path(json_out).write_text(json.dumps(skyline_data, indent=2) + "\n")
        log(f"wrote {json_out}")


if __name__ == "__main__":
    main(*parse_args(sys.argv[1:]))
