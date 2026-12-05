#!/usr/bin/env python3
"""Mount St. Helens terrain for the turnable 3D view (plan 03), and the mountain's center.

Downloads a USGS 3DEP elevation grid (public domain, USGS The National Map) over
exactly the ground of the satellite grid: a square GRID_HALF_M each way from
MOUNTAIN_CENTER in UTM zone 10 north, at 10 m. The grid's settings are read from
the pipeline's satellite_settings.py, their one home, so the heightmap lies
exactly under the satellite step's top-down photo. Then:

1. Finds the mountain's own center by fitting circles. For each height in
   CONTOUR_HEIGHTS_M it casts RAY_COUNT rays out from a first guess and takes the
   outermost point on each where the ground drops below that height: one point of
   the cone's contour per ray. It fits a circle to them by least squares, drops
   the points far off the fit (the open north side of the crater, the lava flows
   that stick out), and fits again until nothing more drops. The center is the
   median of the fitted centers, and the rays are cast again from it until it
   settles. The fit starts from the summit, not from MOUNTAIN_CENTER, and fails
   loudly if it lands more than CENTER_AGREES_M from MOUNTAIN_CENTER: the setting
   is this fit's answer, and the grid is centered on the setting.
2. Writes a heightmap for the browser at HEIGHTMAP_CELL_M (each cell the mean of
   the 10 m cells under it): raw little-endian unsigned 16 bit integers, ground
   height in decimeters, row 0 at the north edge, column 0 at the west edge. A
   JSON file beside it gives the size, the bounds, the cell size, the center (and
   the fit's own answer), and the landmarks, in UTM meters and degrees.
3. Writes the full 10 m grid for the refresh's still, which reads it instead
   of fetching the elevation every run (the ground does not change): gzip of
   little-endian unsigned 16 bit decimeters, row 0 north, into r2/ground/mt-st-helens/,
   with a JSON file giving its corner, size and cell (the pipeline's
   ELEVATION_* settings).
4. With --map, marks the summit, the lava dome, the fitted center, each height's
   fitted circle and the 9 km circle on a copy of the satellite step's top-down
   photo, and writes it beside that photo as center-map.png.

Prints the heights used, each height's fit, and the center: its position, and its
distance and bearing from the summit and from the lava dome.

Usage: python3 -I scripts/msh-terrain.py r2/terrain/mt-st-helens [--dem <cache.tif>] [--map <map.webp>]

Everything it writes goes under r2/, a gitignored folder that mirrors the R2
bucket's keys (plan 08, stage B2): the ground data is kept in the bucket, not
in git. Upload it with `npx tsx src/scripts/ground/uploadGround.ts`, which
checks the 3D view's files first (Peter runs it; it writes to the bucket).

--dem reuses that GeoTIFF if it exists, or saves the download there if not.
--map is the satellite step's satellite-map-1920.webp, on the same grid.
"""

import gzip
import importlib.util
import json
import math
import sys
import tempfile
import time
import urllib.error
import urllib.request
from dataclasses import dataclass
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw

USER_AGENT = "msh-weather (+https://msh-weather.nodecreek.com)"

# The satellite grid and the view, from their one home. The file imports only the
# standard library, so it loads on its own, outside the pipeline's environment.
SATELLITE_SETTINGS = Path(__file__).resolve().parent.parent / "pipeline/src/pipeline/satellite_settings.py"


def load_satellite_settings():
    spec = importlib.util.spec_from_file_location("satellite_settings", SATELLITE_SETTINGS)
    if spec is None or spec.loader is None:
        raise ImportError(f"loading {SATELLITE_SETTINGS}: not a Python module")
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module  # dataclasses look their module up here
    spec.loader.exec_module(module)
    return module


_settings = load_satellite_settings()
_scene = _settings.MSH_SCENE
SUMMIT = (_scene.summit.lat, _scene.summit.lon)
CENTER = (_settings.MOUNTAIN_CENTER.lat, _settings.MOUNTAIN_CENTER.lon)
GRID_HALF_M = _settings.GRID_HALF_M
GRID_CELL_M = _settings.GRID_CELL_M
GRID_SIZE = round(2 * GRID_HALF_M / GRID_CELL_M)
HEIGHTMAP_CELL_M = 30.0
HEIGHTMAP_FACTOR = round(HEIGHTMAP_CELL_M / GRID_CELL_M)
HEIGHTMAP_FILE = "heightmap.u16"
TERRAIN_FILE = "terrain.json"
CENTER_MAP_FILE = "center-map.png"
ELEVATION_DIR = Path(__file__).resolve().parent.parent / "r2" / "ground" / "mt-st-helens"
DECIMETERS_PER_METER = 10
CIRCLE_RADIUS_M = _scene.radius_m  # the ground the view keeps
# The fit must land this close to MOUNTAIN_CENTER. It moves a little with the
# grid's cell edges and the service's resampling; more than this means the
# ground or the method changed, and MOUNTAIN_CENTER needs a fresh look.
CENTER_AGREES_M = 2.0

# The still's viewpoint, so the 3D view can open from it.
VIEWPOINT = (_scene.viewpoint.lat, _scene.viewpoint.lon)
VIEWPOINT_EYE_M = _scene.eye_m

# The lava dome: USGS Geographic Names Information System feature 1528456, "Lava Dome",
# 461156N 1221120W, an official name (Board decision, 1983). From the GNIS Washington
# names file, https://prd-tnm.s3.amazonaws.com/StagedProducts/GeographicNames/DomesticNames/DomesticNames_WA_Text.zip
# (checked 2026-12-04). It is one label point; GNIS does not say it is the dome's high point.
DOME = (46.1989981, -122.188899)  # lat, lon
DOME_SOURCE = "USGS GNIS 1528456"

DEM_URL = (
    "https://elevation.nationalmap.gov/arcgis/rest/services/3DEPElevation/ImageServer/exportImage"
    "?bbox={},{},{},{}&bboxSR=32610&imageSR=32610&size={},{}&format=tiff&pixelType=F32"
    "&interpolation=RSP_BilinearInterpolation&f=image"
)
FETCH_TRIES = 4
FETCH_RETRY_S = 5
TIFF_TIEPOINT_TAG = 33922
TIFF_PIXEL_SCALE_TAG = 33550

# The circle fit.
CONTOUR_HEIGHTS_M = (1500.0, 1650.0, 1800.0, 1950.0, 2100.0, 2250.0)
RAY_COUNT = 720
RAY_REACH_M = 7000.0  # contours on the cone at these heights lie well inside this
RAY_STEP_M = 10.0
OUTLIER_MADS = 3.0  # a point further off the fit than this many scaled MADs is dropped
OUTLIER_FLOOR_M = 40.0  # never drop a point closer to the fit than this
MAD_TO_SIGMA = 1.4826
FIT_ROUNDS = 30
CENTER_ROUNDS = 5
CENTER_SETTLED_M = 1.0
MIN_POINTS = 30

# UTM zone 10 north on WGS84 (EPSG:32610), by the Kruger series (Karney 2011, to n^3).
WGS84_A = 6_378_137.0
WGS84_F = 1 / 298.257223563
UTM_K0 = 0.9996
UTM_FALSE_EASTING = 500_000.0
UTM_ZONE10_MERIDIAN_DEG = -123.0
METERS_PER_DEGREE = 111_320.0

# Marks on the map.
MARK_SUMMIT = (255, 210, 0)
MARK_DOME = (255, 60, 90)
MARK_CENTER = (34, 211, 238)
MARK_FIT = (255, 255, 255)
MARK_DROPPED = (255, 140, 0)
POINT_RADIUS_PX = 2
MARK_CIRCLE = (34, 211, 238)
MARK_RADIUS_PX = 9
LINE_PX = 3

FLAG_DEM = "--dem"
FLAG_MAP = "--map"


def log(message: str) -> None:
    print(f"{time.strftime('%H:%M:%S')} {message}", file=sys.stderr)


# --- UTM ------------------------------------------------------------------------

_N = WGS84_F / (2 - WGS84_F)
_A = WGS84_A / (1 + _N) * (1 + _N**2 / 4 + _N**4 / 64)
_ALPHA = (_N / 2 - 2 * _N**2 / 3 + 5 * _N**3 / 16, 13 * _N**2 / 48 - 3 * _N**3 / 5, 61 * _N**3 / 240)
_BETA = (_N / 2 - 2 * _N**2 / 3 + 37 * _N**3 / 96, _N**2 / 48 + _N**3 / 15, 17 * _N**3 / 480)
_DELTA = (2 * _N - 2 * _N**2 / 3 - 2 * _N**3, 7 * _N**2 / 3 - 8 * _N**3 / 5, 56 * _N**3 / 15)


def to_utm(lat: float, lon: float) -> tuple[float, float]:
    """Degrees to UTM zone 10 north easting and northing, in meters."""
    phi = math.radians(lat)
    dlam = math.radians(lon - UTM_ZONE10_MERIDIAN_DEG)
    root = 2 * math.sqrt(_N) / (1 + _N)
    t = math.sinh(math.atanh(math.sin(phi)) - root * math.atanh(root * math.sin(phi)))
    xi = math.atan2(t, math.cos(dlam))
    eta = math.atanh(math.sin(dlam) / math.sqrt(1 + t * t))
    east = eta + sum(a * math.cos(2 * j * xi) * math.sinh(2 * j * eta) for j, a in enumerate(_ALPHA, 1))
    north = xi + sum(a * math.sin(2 * j * xi) * math.cosh(2 * j * eta) for j, a in enumerate(_ALPHA, 1))
    return UTM_FALSE_EASTING + UTM_K0 * _A * east, UTM_K0 * _A * north


def from_utm(east: float, north: float) -> tuple[float, float]:
    """UTM zone 10 north easting and northing to degrees (lat, lon)."""
    xi = north / (UTM_K0 * _A)
    eta = (east - UTM_FALSE_EASTING) / (UTM_K0 * _A)
    xi1 = xi - sum(b * math.sin(2 * j * xi) * math.cosh(2 * j * eta) for j, b in enumerate(_BETA, 1))
    eta1 = eta - sum(b * math.cos(2 * j * xi) * math.sinh(2 * j * eta) for j, b in enumerate(_BETA, 1))
    chi = math.asin(math.sin(xi1) / math.cosh(eta1))
    phi = chi + sum(d * math.sin(2 * j * chi) for j, d in enumerate(_DELTA, 1))
    lam = math.atan2(math.sinh(eta1), math.cos(xi1))
    return math.degrees(phi), UTM_ZONE10_MERIDIAN_DEG + math.degrees(lam)


def distance_and_bearing(start: tuple[float, float], end: tuple[float, float]) -> tuple[float, float]:
    """Meters and compass degrees from one lat, lon to another, flat over a few km."""
    north = (end[0] - start[0]) * METERS_PER_DEGREE
    east = (end[1] - start[1]) * METERS_PER_DEGREE * math.cos(math.radians(start[0]))
    return math.hypot(east, north), math.degrees(math.atan2(east, north)) % 360


COMPASS = ("N", "NNE", "NE", "ENE", "E", "ESE", "SE", "SSE", "S", "SSW", "SW", "WSW", "W", "WNW", "NW", "NNW")


def compass_word(bearing: float) -> str:
    return COMPASS[round(bearing / 22.5) % len(COMPASS)]


# --- The grid ---------------------------------------------------------------------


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


def grid_bounds() -> tuple[float, float, float, float]:
    """West, south, east, north of the satellite grid, in UTM meters: centered on MOUNTAIN_CENTER."""
    east, north = to_utm(*CENTER)
    return east - GRID_HALF_M, north - GRID_HALF_M, east + GRID_HALF_M, north + GRID_HALF_M


def check_center(fitted: tuple[float, float], setting: tuple[float, float]) -> float:
    """How far the fit lands from the setting, in meters; fails loudly past CENTER_AGREES_M."""
    off = math.hypot(fitted[0] - setting[0], fitted[1] - setting[1])
    if off > CENTER_AGREES_M:
        raise ValueError(
            f"the circle fit's center (UTM 10N {fitted[0]:.1f} E, {fitted[1]:.1f} N) lies {off:.1f} m"
            f" from MOUNTAIN_CENTER ({setting[0]:.1f} E, {setting[1]:.1f} N), more than {CENTER_AGREES_M:.0f} m;"
            " check the fit, then update MOUNTAIN_CENTER in pipeline/src/pipeline/satellite_settings.py"
        )
    return off


def fetch_dem(path: Path) -> None:
    """Download the grid, retrying FETCH_TRIES times: the service answers 502 now and then."""
    url = DEM_URL.format(*grid_bounds(), GRID_SIZE, GRID_SIZE)
    request = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    for attempt in range(1, FETCH_TRIES + 1):
        try:
            with urllib.request.urlopen(request, timeout=300) as response:
                path.write_bytes(response.read())
            return
        except urllib.error.HTTPError as error:
            if attempt == FETCH_TRIES:
                raise
            log(f"elevation service answered {error.code}; retrying in {FETCH_RETRY_S} s")
            time.sleep(FETCH_RETRY_S)


def load_grid(path: Path) -> Grid:
    """Read the GeoTIFF and fail loudly unless it covers exactly the satellite grid."""
    image = Image.open(path)
    _, _, _, west, north, _ = image.tag_v2[TIFF_TIEPOINT_TAG]
    scale_x, scale_y, _ = image.tag_v2[TIFF_PIXEL_SCALE_TAG]
    got = (west, north - scale_y * image.size[1], west + scale_x * image.size[0], north)
    want = grid_bounds()
    if image.size != (GRID_SIZE, GRID_SIZE) or any(abs(a - b) > GRID_CELL_M / 2 for a, b in zip(got, want)):
        raise ValueError(f"elevation grid {path} is {image.size} over {got}, expected {GRID_SIZE} over {want}")
    return Grid(np.asarray(image, dtype=np.float32), want[0], want[3], GRID_CELL_M)


# --- The circle fit -----------------------------------------------------------------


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


def contour_points(grid: Grid, center: tuple[float, float], height_m: float) -> np.ndarray:
    """The outermost point on each ray from center where the ground falls below height_m.

    Rays that never reach the height (the open crater) give no point. Returns (n, 2).
    """
    angles = np.arange(RAY_COUNT) * (2 * math.pi / RAY_COUNT)
    reach = np.arange(0.0, RAY_REACH_M, RAY_STEP_M)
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
    grid: Grid, start: tuple[float, float], heights: tuple[float, ...]
) -> tuple[tuple[float, float], list[CircleFit]]:
    """The median of each height's fitted center, recast from the last answer until it settles."""
    center = start
    fits: list[CircleFit] = []
    for _ in range(CENTER_ROUNDS):
        fits = [robust_circle(contour_points(grid, center, h), h) for h in heights]
        moved_to = (float(np.median([f.east for f in fits])), float(np.median([f.north for f in fits])))
        settled = math.hypot(moved_to[0] - center[0], moved_to[1] - center[1]) < CENTER_SETTLED_M
        center = moved_to
        if settled:
            break
    return center, fits


# --- Outputs -------------------------------------------------------------------------


def write_heightmap(grid: Grid, out_dir: Path, info: dict) -> None:
    rows, cols = grid.heights.shape
    f = HEIGHTMAP_FACTOR
    coarse = grid.heights[: rows // f * f, : cols // f * f].reshape(rows // f, f, cols // f, f).mean(axis=(1, 3))
    decimeters = np.clip(np.round(coarse * DECIMETERS_PER_METER), 0, np.iinfo(np.uint16).max).astype("<u2")
    (out_dir / HEIGHTMAP_FILE).write_bytes(decimeters.tobytes())
    info["heightmap"] = {
        "file": HEIGHTMAP_FILE,
        "format": "little-endian uint16, ground height in decimeters, row 0 north, column 0 west",
        "columns": int(decimeters.shape[1]),
        "rows": int(decimeters.shape[0]),
        "cell_m": HEIGHTMAP_CELL_M,
    }
    (out_dir / TERRAIN_FILE).write_text(json.dumps(info, indent=2) + "\n")
    log(f"wrote {out_dir / HEIGHTMAP_FILE} ({decimeters.shape[1]} x {decimeters.shape[0]}) and {TERRAIN_FILE}")


def write_elevation(grid: Grid, out_dir: Path) -> None:
    """The 10 m grid for the refresh's still, in decimeters (the pipeline's satellite_terrain.py)."""
    out_dir.mkdir(parents=True, exist_ok=True)
    decimeters = np.clip(np.round(grid.heights * DECIMETERS_PER_METER), 0, np.iinfo(np.uint16).max).astype("<u2")
    # mtime=0, so the same ground always gives the same bytes and git sees no change.
    packed = gzip.compress(decimeters.tobytes(), compresslevel=9, mtime=0)
    (out_dir / _settings.ELEVATION_FILE).write_bytes(packed)
    field = _settings.ElevationField
    info = {
        field.WEST: grid.west,
        field.NORTH: grid.north,
        field.SIZE: int(decimeters.shape[0]),
        field.CELL_M: grid.cell_m,
        "source": "USGS 3DEP via The National Map elevation service (public domain); scripts/msh-terrain.py",
    }
    (out_dir / _settings.ELEVATION_INFO_FILE).write_text(json.dumps(info, indent=2) + "\n")
    log(f"wrote {out_dir / _settings.ELEVATION_FILE} ({len(packed) / 1e6:.1f} MB) and {_settings.ELEVATION_INFO_FILE}")


def mark_map(map_path: Path, out_path: Path, grid: Grid, fits: list[CircleFit], center, circle_m: float) -> None:
    image = Image.open(map_path).convert("RGB")  # clear ground outside the circle comes out black
    if image.size != (GRID_SIZE, GRID_SIZE):
        raise ValueError(f"{map_path} is {image.size}, expected the {GRID_SIZE} px satellite grid")
    draw = ImageDraw.Draw(image)

    def px(east: float, north: float) -> tuple[float, float]:
        return (east - grid.west) / grid.cell_m, (grid.north - north) / grid.cell_m

    for fit in fits:
        for (east, north), kept in zip(fit.points, fit.keep):
            x, y = px(east, north)
            p = POINT_RADIUS_PX
            draw.ellipse((x - p, y - p, x + p, y + p), fill=MARK_FIT if kept else MARK_DROPPED)
        x, y = px(fit.east, fit.north)
        r = fit.radius_m / grid.cell_m
        draw.ellipse((x - r, y - r, x + r, y + r), outline=MARK_FIT, width=1)
    x, y = px(*center)
    r = circle_m / grid.cell_m
    draw.ellipse((x - r, y - r, x + r, y + r), outline=MARK_CIRCLE, width=LINE_PX)
    for (lat, lon), color in ((SUMMIT, MARK_SUMMIT), (DOME, MARK_DOME), (CENTER, MARK_CENTER)):
        x, y = px(*to_utm(lat, lon))
        m = MARK_RADIUS_PX
        draw.ellipse((x - m, y - m, x + m, y + m), fill=color, outline=(0, 0, 0), width=2)
    image.save(out_path)
    log(f"wrote {out_path}")


def parse_args(argv: list[str]) -> tuple[Path, Path | None, Path | None]:
    usage = f"usage: python3 -I scripts/msh-terrain.py <out dir> [{FLAG_DEM} <cache.tif>] [{FLAG_MAP} <map.webp>]"
    if not argv or len(argv) % 2 == 0:
        raise SystemExit(usage)
    options = dict(zip(argv[1::2], argv[2::2]))
    if set(options) - {FLAG_DEM, FLAG_MAP}:
        raise SystemExit(usage)
    dem = options.get(FLAG_DEM)
    map_png = options.get(FLAG_MAP)
    return Path(argv[0]), Path(dem) if dem else None, Path(map_png) if map_png else None


def describe(name: str, place: tuple[float, float], center_ll: tuple[float, float]) -> str:
    dist, bearing = distance_and_bearing(place, center_ll)
    return f"{dist:,.0f} m at {bearing:.0f} degrees ({compass_word(bearing)}) from the {name}"


def main(out_dir: Path, dem_cache: Path | None, map_png: Path | None) -> None:
    out_dir.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory() as tmp:
        dem_path = dem_cache or Path(tmp) / "dem.tif"
        if not dem_path.exists():
            log(f"downloading USGS 3DEP elevation, {GRID_SIZE} x {GRID_SIZE} at {GRID_CELL_M:.0f} m")
            fetch_dem(dem_path)
        grid = load_grid(dem_path)
    log(f"ground {grid.heights.min():.0f} to {grid.heights.max():.0f} m")

    fitted, fits = find_center(grid, to_utm(*SUMMIT), CONTOUR_HEIGHTS_M)
    center = to_utm(*CENTER)
    fit_off_m = check_center(fitted, center)
    center_ll = CENTER
    print("height_m  center_east  center_north  radius_m  rms_m  kept  dropped  off_median_m")
    for fit in fits:
        off = math.hypot(fit.east - fitted[0], fit.north - fitted[1])
        print(
            f"{fit.height_m:8.0f}  {fit.east:11.1f}  {fit.north:12.1f}  {fit.radius_m:8.0f}"
            f"  {fit.rms_m:5.0f}  {fit.kept:4d}  {fit.dropped:7d}  {off:12.0f}"
        )
    spread = [math.hypot(f.east - fitted[0], f.north - fitted[1]) for f in fits]
    fitted_ll = from_utm(*fitted)
    print(f"fitted center: {fitted_ll[0]:.6f}, {fitted_ll[1]:.6f}; UTM 10N {fitted[0]:.1f} E, {fitted[1]:.1f} N")
    print(f"per-height centers lie {min(spread):.0f} to {max(spread):.0f} m from it (median {np.median(spread):.0f} m)")
    print(f"MOUNTAIN_CENTER: {CENTER[0]:.6f}, {CENTER[1]:.6f}; the fit lands {fit_off_m:.1f} m from it")
    print("center is " + describe("summit", SUMMIT, center_ll))
    print("center is " + describe(f"lava dome ({DOME_SOURCE})", DOME, center_ll))

    west, south, east, north = grid_bounds()
    if CIRCLE_RADIUS_M > GRID_HALF_M:
        raise ValueError(f"the {CIRCLE_RADIUS_M:.0f} m circle runs off the {GRID_HALF_M:.0f} m half-wide grid")
    circle_m = CIRCLE_RADIUS_M

    def place(lat: float, lon: float) -> dict:
        e, n = to_utm(lat, lon)
        return {"lat": round(lat, 6), "lon": round(lon, 6), "east": round(e, 1), "north": round(n, 1)}

    info = {
        "source": "USGS 3DEP via The National Map elevation service (public domain); scripts/msh-terrain.py",
        "crs": "EPSG:32610",
        "bounds": {"west": west, "south": south, "east": east, "north": north},
        "center": place(*center_ll),
        "fitted_center": {**place(*fitted_ll), "from_center_m": round(fit_off_m, 1)},
        "center_from_heights_m": list(CONTOUR_HEIGHTS_M),
        "fits": [
            {
                "height_m": f.height_m,
                "east": round(f.east, 1),
                "north": round(f.north, 1),
                "radius_m": round(f.radius_m),
                "rms_m": round(f.rms_m),
                "kept": f.kept,
                "dropped": f.dropped,
                "from_fitted_center_m": round(math.hypot(f.east - fitted[0], f.north - fitted[1])),
            }
            for f in fits
        ],
        "circle_radius_m": circle_m,
        "summit": place(*SUMMIT),
        "dome": place(*DOME),
        "viewpoint": {**place(*VIEWPOINT), "eye_m": VIEWPOINT_EYE_M},
    }
    write_heightmap(grid, out_dir, info)
    write_elevation(grid, ELEVATION_DIR)
    if map_png is not None:
        mark_map(map_png, map_png.with_name(CENTER_MAP_FILE), grid, fits, center, circle_m)


if __name__ == "__main__":
    main(*parse_args(sys.argv[1:]))
