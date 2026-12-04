#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.12"
# dependencies = ["rasterio", "numpy", "pillow", "pyproj"]
# ///
"""Plan 02, stage A: the mountain as it looked lately, from free Sentinel-2 images.

1. Finds every Sentinel-2 L2A pass over Mount St. Helens in the last DAYS_BACK days
   (Element 84 Earth Search, reading the AWS Open Data copy: no account, no fee).
2. For each pass, keeps only pixels the scene classification calls clear (vegetation,
   bare ground, water, snow), drops cloud, cirrus and cloud shadow, and drops "snow"
   whose snow index says it is cloud.
3. Builds one image where every pixel is its most recent clear pass, plus the age of
   each pixel in days.
4. Drapes it over USGS 3DEP elevation and renders it from the header skyline's
   viewpoint (scripts/msh-skyline.py), the same scale across and up, with ground more
   than SUMMIT_RADIUS_M from the summit left out.

Writes the renders, a flat map of the composite and an index.html to the output folder.

Usage: scripts/satellite-test.py <output folder>
Credit for anything shown: "Contains modified Copernicus Sentinel data 2026".
"""

import datetime as dt
import json
import math
import sys
import time
import urllib.request
from pathlib import Path

import numpy as np
import rasterio
from PIL import Image
from pyproj import Transformer
from rasterio.enums import Resampling
from rasterio.windows import from_bounds

USER_AGENT = "msh-weather (+https://msh-weather.nodecreek.com)"
STAC_SEARCH = "https://earth-search.aws.element84.com/v1/search"
COLLECTION = "sentinel-2-l2a"
DAYS_BACK = 30
UTM = "EPSG:32610"
DEM_URL = (
    "https://elevation.nationalmap.gov/arcgis/rest/services/3DEPElevation/ImageServer/exportImage"
    "?bbox={},{},{},{}&bboxSR=32610&imageSR=32610&size={},{}&format=tiff&pixelType=F32"
    "&interpolation=RSP_BilinearInterpolation&f=image"
)

# Same viewpoint and framing as scripts/msh-skyline.py.
SUMMIT = (46.1912, -122.1944)
VIEWPOINT = (46.000, -122.1218)
EYE_M = 1000.0
SUMMIT_RADIUS_M = 9000.0
HALF_WIDTH_DEG = 16.0
EARTH_RADIUS_M = 6_371_000.0
REFRACTION = 0.87

GRID_M = 10.0  # composite and elevation grid spacing (Sentinel-2 color bands are 10 m)
GRID_HALF_M = 9600.0  # grid runs this far each way from the summit
RENDER_WIDTH = 1600
SKY_ROWS = 140
MARCH_STEP_M = 10.0

# Sentinel-2 scene classification (SCL) values.
SCL_DARK_AREA = 2
SCL_CLOUD_SHADOW = 3
SCL_VEGETATION = 4
SCL_NOT_VEGETATED = 5
SCL_WATER = 6
SCL_SNOW = 11
CLEAR_CLASSES = (SCL_DARK_AREA, SCL_VEGETATION, SCL_NOT_VEGETATED, SCL_WATER, SCL_SNOW)
SNOW_INDEX_MIN = 0.4  # NDSI below this on a "snow" pixel means cloud
CLOUD_PROBABILITY_MAX = 30  # percent, from the L2A cloud probability layer
REFLECTANCE_SCALE = 0.0001  # L2A digital number to surface reflectance, per the catalog
REFLECTANCE_OFFSET = -0.1
TONE_WHITE = 1.15  # reflectance shown as full white; fresh snow sits near 0.9 to 1.0
TONE_GAMMA = 2.0  # lifts dark forest so it isn't black, keeps snow texture

NO_DATA_GRAY = (150, 150, 160)
AGE_COLORS = [(3, (46, 160, 67)), (7, (210, 180, 40)), (14, (230, 120, 30)), (10_000, (200, 50, 50))]


def log(message: str) -> None:
    print(f"{time.strftime('%H:%M:%S')} {message}", file=sys.stderr, flush=True)


def fetch(url: str, body: dict | None = None) -> bytes:
    data = json.dumps(body).encode() if body is not None else None
    headers = {"User-Agent": USER_AGENT}
    if body is not None:
        headers["Content-Type"] = "application/json"
    with urllib.request.urlopen(urllib.request.Request(url, data=data, headers=headers), timeout=120) as response:
        return response.read()


def grid_bounds() -> tuple[float, float, float, float]:
    east, north = Transformer.from_crs("EPSG:4326", UTM, always_xy=True).transform(SUMMIT[1], SUMMIT[0])
    return east - GRID_HALF_M, north - GRID_HALF_M, east + GRID_HALF_M, north + GRID_HALF_M


def find_passes(today: dt.date) -> list[dict]:
    lon_lat = Transformer.from_crs(UTM, "EPSG:4326", always_xy=True)
    west, south, east, north = grid_bounds()
    lon0, lat0 = lon_lat.transform(west, south)
    lon1, lat1 = lon_lat.transform(east, north)
    start = (today - dt.timedelta(days=DAYS_BACK)).isoformat()
    body = {
        "collections": [COLLECTION],
        "bbox": [lon0, lat0, lon1, lat1],
        "datetime": f"{start}T00:00:00Z/{today.isoformat()}T23:59:59Z",
        "limit": 100,
    }
    items = json.loads(fetch(STAC_SEARCH, body))["features"]
    items.sort(key=lambda item: item["properties"]["datetime"], reverse=True)
    return items


def read_band(href: str, bounds: tuple[float, float, float, float], size: int, resampling: Resampling) -> np.ndarray:
    # Some layers are listed as s3:// paths; the bucket is public, so read them unsigned.
    with rasterio.Env(AWS_NO_SIGN_REQUEST="YES"), rasterio.open(href) as src:
        window = from_bounds(*bounds, transform=src.transform)
        return src.read(window=window, out_shape=(src.count, size, size), resampling=resampling, boundless=True, fill_value=0)


def reflectance(digital_number: np.ndarray) -> np.ndarray:
    """Surface reflectance from an L2A band; no-data (0) comes out at REFLECTANCE_OFFSET."""
    return digital_number.astype(np.float32) * REFLECTANCE_SCALE + REFLECTANCE_OFFSET


def tone(rgb_reflectance: np.ndarray) -> np.ndarray:
    """Reflectance to display color: a gamma curve with headroom so snow keeps its texture."""
    scaled = np.clip(rgb_reflectance / TONE_WHITE, 0.0, 1.0) ** (1.0 / TONE_GAMMA)
    return (scaled * 255).astype(np.uint8)


def build_composite(items: list[dict], size: int, today: dt.date) -> tuple[np.ndarray, np.ndarray, list[dict]]:
    bounds = grid_bounds()
    rgb = np.zeros((size, size, 3), dtype=np.uint8)
    age = np.full((size, size), -1, dtype=np.int32)
    report = []
    for item in items:
        assets = item["assets"]
        day = dt.date.fromisoformat(item["properties"]["datetime"][:10])
        log(f"reading {item['id']}")
        scl = read_band(assets["scl"]["href"], bounds, size, Resampling.nearest)[0]
        red, green, blue, swir = (
            reflectance(read_band(assets[name]["href"], bounds, size, Resampling.bilinear)[0])
            for name in ("red", "green", "blue", "swir16")
        )
        cloud = read_band(assets["cloud"]["href"], bounds, size, Resampling.bilinear)[0]
        snow_index = (green - swir) / np.maximum(green + swir, 1e-3)
        clear = np.isin(scl, CLEAR_CLASSES) & (cloud <= CLOUD_PROBABILITY_MAX)
        clear &= ~((scl == SCL_SNOW) & (snow_index < SNOW_INDEX_MIN))
        clear &= (red > REFLECTANCE_OFFSET) & (green > REFLECTANCE_OFFSET) & (blue > REFLECTANCE_OFFSET)
        fill = clear & (age < 0)
        rgb[fill] = tone(np.stack([red, green, blue], axis=-1))[fill]
        age[fill] = (today - day).days
        report.append(
            {
                "id": item["id"],
                "date": day.isoformat(),
                "clear_pct": round(100 * clear.mean(), 1),
                "used_pct": round(100 * fill.mean(), 1),
            }
        )
    return rgb, age, report


def load_dem(size: int, out_dir: Path) -> np.ndarray:
    path = out_dir / "dem.tif"
    path.write_bytes(fetch(DEM_URL.format(*grid_bounds(), size, size)))
    with rasterio.open(path) as src:
        # The service widens the extent if pixels wouldn't be square; fail loudly if it did.
        if any(abs(a - b) > GRID_M / 2 for a, b in zip(src.bounds, grid_bounds())):
            raise ValueError(f"elevation grid covers {tuple(src.bounds)}, expected {grid_bounds()}")
        dem = src.read(1)
    path.unlink()
    return dem


def render(rgb: np.ndarray, age_rgb: np.ndarray, dem: np.ndarray) -> tuple[Image.Image, Image.Image]:
    """Voxel-space render: march each column's ray outward and keep the nearest ground per pixel row."""
    to_utm = Transformer.from_crs("EPSG:4326", UTM, always_xy=True)
    west, _, _, north = grid_bounds()
    size = dem.shape[0]
    vlat, vlon = VIEWPOINT
    cos_lat = math.cos(math.radians(vlat))
    east_s = (SUMMIT[1] - vlon) * 111_320 * cos_lat
    north_s = (SUMMIT[0] - vlat) * 111_320
    summit_az = math.degrees(math.atan2(east_s, north_s))
    to_summit = math.hypot(east_s, north_s)
    scale = RENDER_WIDTH / (2 * HALF_WIDTH_DEG)
    azimuths = np.radians(summit_az - HALF_WIDTH_DEG + (np.arange(RENDER_WIDTH) + 0.5) / scale)
    distances = np.arange(to_summit - SUMMIT_RADIUS_M, to_summit + SUMMIT_RADIUS_M, MARCH_STEP_M)

    angles = np.full((len(distances), RENDER_WIDTH), -90.0, dtype=np.float32)
    rows_i = np.zeros((len(distances), RENDER_WIDTH), dtype=np.int32)
    cols_i = np.zeros((len(distances), RENDER_WIDTH), dtype=np.int32)
    for step, dist in enumerate(distances):
        lat = vlat + dist * np.cos(azimuths) / 111_320
        lon = vlon + dist * np.sin(azimuths) / (111_320 * cos_lat)
        x, y = to_utm.transform(lon, lat)
        col = ((x - west) / GRID_M).astype(np.int32)
        row = ((north - y) / GRID_M).astype(np.int32)
        inside = (col >= 0) & (col < size) & (row >= 0) & (row < size)
        from_summit = np.hypot((lon - SUMMIT[1]) * 111_320 * cos_lat, (lat - SUMMIT[0]) * 111_320)
        keep = inside & (from_summit <= SUMMIT_RADIUS_M)
        col_c, row_c = np.clip(col, 0, size - 1), np.clip(row, 0, size - 1)
        drop = dist * dist / (2 * EARTH_RADIUS_M) * REFRACTION
        angle = np.degrees(np.arctan2(dem[row_c, col_c] - EYE_M - drop, dist))
        angles[step] = np.where(keep, angle, -90.0)
        rows_i[step], cols_i[step] = row_c, col_c

    seen = angles > -90
    low = float(angles[seen].min()) if seen.any() else 0.0
    top = float(angles[seen].max())
    height = int((top - low) * scale) + SKY_ROWS
    pixel_row = height - (angles - low) * scale  # float row per sample, smaller is higher
    pixel_row[~seen] = np.inf
    running_top = np.minimum.accumulate(pixel_row, axis=0)  # nearest ground wins each row

    # Transparent wherever no ground is drawn: the sky, and below the nearest ground kept.
    images = [np.zeros((height, RENDER_WIDTH, 4), dtype=np.uint8) for _ in (rgb, age_rgb)]
    targets = np.arange(height)
    for column in range(RENDER_WIDTH):
        reach = -running_top[:, column]
        first = np.searchsorted(reach, -targets - 1, side="left")  # first step whose ground covers the row
        hit = first < len(distances)
        hit[hit] = running_top[first[hit], column] <= targets[hit] + 1
        steps_hit = first[hit]
        for image, source in zip(images, (rgb, age_rgb)):
            image[targets[hit], column, :3] = source[rows_i[steps_hit, column], cols_i[steps_hit, column]]
            image[targets[hit], column, 3] = 255
    return Image.fromarray(images[0]), Image.fromarray(images[1])


def age_colors(age: np.ndarray) -> np.ndarray:
    out = np.zeros(age.shape + (3,), dtype=np.uint8)
    out[:] = NO_DATA_GRAY
    lower = 0
    for upper, color in AGE_COLORS:
        out[(age >= lower) & (age <= upper)] = color
        lower = upper + 1
    return out


def main(out: str) -> None:
    out_dir = Path(out)
    out_dir.mkdir(parents=True, exist_ok=True)
    today = dt.date.today()
    size = int(2 * GRID_HALF_M / GRID_M)
    log("searching for Sentinel-2 passes")
    items = find_passes(today)
    log(f"{len(items)} passes since {today - dt.timedelta(days=DAYS_BACK)}")
    rgb, age, report = build_composite(items, size, today)
    no_data = age < 0
    rgb_shown = rgb.copy()
    rgb_shown[no_data] = NO_DATA_GRAY
    age_rgb = age_colors(age)
    log("downloading USGS 3DEP elevation")
    dem = load_dem(size, out_dir)
    log("rendering from the skyline viewpoint")
    view, view_age = render(rgb_shown, age_rgb, dem)
    view.save(out_dir / "render.png")
    view_age.save(out_dir / "render-age.png")
    Image.fromarray(rgb_shown).save(out_dir / "map.png")
    Image.fromarray(age_rgb).save(out_dir / "map-age.png")
    ages = age[~no_data]
    summary = {
        "made": dt.datetime.now().isoformat(timespec="minutes"),
        "passes": report,
        "no_clear_pass_pct": round(100 * no_data.mean(), 1),
        "older_than_7_days_pct": round(100 * ((age > 7) | no_data).mean(), 1),
        "older_than_14_days_pct": round(100 * ((age > 14) | no_data).mean(), 1),
        "median_age_days": int(np.median(ages)) if ages.size else None,
    }
    (out_dir / "summary.json").write_text(json.dumps(summary, indent=1))
    log(f"done: {json.dumps({k: v for k, v in summary.items() if k != 'passes'})}")


if __name__ == "__main__":
    main(sys.argv[1])
