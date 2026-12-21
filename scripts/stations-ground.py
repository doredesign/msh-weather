#!/usr/bin/env python3
"""The ground under "Snow at the stations" (plan 14): a relief map and a skyline.

The section shows every SNOTEL station and sno-park twice, on one frame: from
above on a shaded relief map, and from the south on a west to east skyline,
drawn to the same width so a station's dot sits straight above its stake. This
script makes both from one USGS 3DEP elevation grid (public domain; credited in
the page's footer), once: the ground does not change. Run it again when the
mountain's config gains or moves a station or sno-park.

The frame is a box in UTM zone 10 north that holds every station, sno-park and
the summit, with FRAME_MARGIN_M around them.

Writes:
  src/lib/stationsGround.json   the frame's size, the summit, the skyline (the
                                highest ground in each column of the map, so a
                                view from the south with no perspective), and
                                where each station and sno-park sits in the frame
                                (0 to 1 from the west edge and from the north
                                edge) with its distance and compass point from
                                the summit
  src/assets/stations/relief-light.webp, relief-dark.webp
                                the shaded relief, for the light and dark page

Usage, from the repo root, with the pipeline's Python (numpy and rasterio):

    uv run --project pipeline python scripts/stations-ground.py [--dem <cache.tif>]

--dem reuses that GeoTIFF if it exists, or saves the download there if not.
One request to USGS, retried: the service answers 502 now and then.
"""

from __future__ import annotations

import datetime as dt
import json
import math
import sys
import tempfile
import time
import urllib.error
import urllib.request
from pathlib import Path

import numpy as np
import rasterio
from rasterio.warp import transform

REPO = Path(__file__).resolve().parent.parent
MOUNTAIN_FILE = REPO / "mountains" / "mt-st-helens.json"
GROUND_FILE = REPO / "src" / "lib" / "stationsGround.json"
RELIEF_FOLDER = REPO / "src" / "assets" / "stations"

USER_AGENT = "msh-weather (+https://msh-weather.nodecreek.com)"
DEM_URL = (
    "https://elevation.nationalmap.gov/arcgis/rest/services/3DEPElevation/ImageServer/exportImage"
    "?bbox={},{},{},{}&bboxSR=32610&imageSR=32610&size={},{}&format=tiff&pixelType=F32&f=image"
)
FETCH_TRIES = 4
FETCH_WAIT_S = 20

UTM_ZONE_10N = "EPSG:32610"
DEGREES = "EPSG:4326"
CELL_M = 40.0
FRAME_MARGIN_M = 3_500.0
# The frame's sides are whole multiples of this, so the image's size is whole.
FRAME_STEP_M = 400.0
# One skyline point every this many cells (200 m).
SKYLINE_STEP = 5
FEET_PER_METER = 3.28084
MILES_PER_KM = 0.621371
COMPASS = ("north", "northeast", "east", "southeast", "south", "southwest", "west", "northwest")

# The relief's colors, low ground to high, and how deep the shading goes.
LIGHT = {"low": (190, 209, 221), "high": (255, 255, 255), "depth": 0.6}
DARK = {"low": (20, 32, 45), "high": (74, 94, 114), "depth": 0.75}
TINT_LOW_FT, TINT_HIGH_FT = 1000.0, 7000.0
WEBP_QUALITY = 82


def log(message: str) -> None:
    print(f"{dt.datetime.now().isoformat(timespec='seconds')} {message}", flush=True)


def utm(lat: float, lon: float) -> tuple[float, float]:
    east, north = transform(DEGREES, UTM_ZONE_10N, [lon], [lat])
    return east[0], north[0]


def places_of(mountain: dict) -> dict[str, tuple[float, float]]:
    """Every station and sno-park by key, in UTM meters."""
    points = {point["key"]: point for point in mountain["points"]}
    found = {
        station["key"]: utm(station["lat"], station["lon"])
        for station in mountain["stations"] + mountain.get("context_stations", [])
    }
    for park in mountain["parks"]:
        point = points[park["point"]]
        found[park["key"]] = utm(point["lat"], point["lon"])
    return found


def frame_of(positions: list[tuple[float, float]]) -> tuple[float, float, float, float]:
    """West, south, east, north of the box that holds every position, with its margin."""
    easts = [east for east, _ in positions]
    norths = [north for _, north in positions]

    def down(value: float) -> float:
        return math.floor((value - FRAME_MARGIN_M) / FRAME_STEP_M) * FRAME_STEP_M

    def up(value: float) -> float:
        return math.ceil((value + FRAME_MARGIN_M) / FRAME_STEP_M) * FRAME_STEP_M

    return down(min(easts)), down(min(norths)), up(max(easts)), up(max(norths))


def fetch_dem(path: Path, frame: tuple[float, float, float, float], size: tuple[int, int]) -> None:
    url = DEM_URL.format(*frame, *size)
    request = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    for attempt in range(1, FETCH_TRIES + 1):
        try:
            with urllib.request.urlopen(request, timeout=300) as response:
                path.write_bytes(response.read())
            return
        except urllib.error.HTTPError as error:
            if attempt == FETCH_TRIES:
                raise
            log(f"USGS answered {error.code}; try {attempt} of {FETCH_TRIES}, waiting {FETCH_WAIT_S} s")
            time.sleep(FETCH_WAIT_S)


def shade(elevation_m: np.ndarray) -> np.ndarray:
    """Hillshade lit from the northwest, 0 to 1."""
    dy, dx = np.gradient(elevation_m * 1.6, CELL_M)
    slope = np.pi / 2 - np.arctan(np.hypot(dx, dy))
    aspect = np.arctan2(-dx, dy)
    azimuth, altitude = np.radians(315), np.radians(45)
    lit = np.sin(altitude) * np.sin(slope) + np.cos(altitude) * np.cos(slope) * np.cos(azimuth - aspect)
    return np.clip(lit, 0, 1)


def relief(elevation_m: np.ndarray, lit: np.ndarray, look: dict) -> np.ndarray:
    """Color by height between two colors, darkened by the shade."""
    feet = elevation_m * FEET_PER_METER
    share = np.clip((feet - TINT_LOW_FT) / (TINT_HIGH_FT - TINT_LOW_FT), 0, 1)[..., None]
    base = np.array(look["low"])[None, None, :] * (1 - share) + np.array(look["high"])[None, None, :] * share
    light = np.minimum((1 - look["depth"]) + look["depth"] * (lit[..., None] / 0.707), 1.06)
    return np.clip(base * light, 0, 255).astype(np.uint8)


def write_webp(path: Path, rgb: np.ndarray) -> None:
    with rasterio.open(
        path, "w", driver="WEBP", width=rgb.shape[1], height=rgb.shape[0], count=3, dtype="uint8", QUALITY=WEBP_QUALITY
    ) as out:
        out.write(np.moveaxis(rgb, 2, 0))
    path.with_name(path.name + ".aux.xml").unlink(missing_ok=True)


def place(position: tuple[float, float], frame: tuple[float, float, float, float], summit: tuple[float, float]) -> dict:
    west, south, east, north = frame
    d_east, d_north = position[0] - summit[0], position[1] - summit[1]
    bearing = math.degrees(math.atan2(d_east, d_north)) % 360
    return {
        "fx": round((position[0] - west) / (east - west), 4),
        "fy": round((north - position[1]) / (north - south), 4),
        "miles": round(math.hypot(d_east, d_north) / 1000 * MILES_PER_KM, 1),
        "compass": COMPASS[int((bearing + 22.5) // 45) % 8],
    }


def main() -> None:
    mountain = json.loads(MOUNTAIN_FILE.read_text())
    summit = utm(mountain["summit"]["lat"], mountain["summit"]["lon"])
    positions = places_of(mountain)
    frame = frame_of([summit, *positions.values()])
    west, south, east, north = frame
    size = (round((east - west) / CELL_M), round((north - south) / CELL_M))
    log(f"frame {(east - west) / 1000:.1f} by {(north - south) / 1000:.1f} km, {size[0]} by {size[1]} cells")

    dem = Path(sys.argv[sys.argv.index("--dem") + 1]) if "--dem" in sys.argv else None
    with tempfile.TemporaryDirectory() as scratch:
        tiff = dem if dem is not None else Path(scratch) / "elevation.tif"
        if not tiff.exists():
            log("fetching the elevation grid from USGS 3DEP")
            fetch_dem(tiff, frame, size)
        with rasterio.open(tiff) as source:
            elevation_m = source.read(1).astype(np.float64)
    if elevation_m.shape != (size[1], size[0]):
        raise SystemExit(f"The elevation grid is {elevation_m.shape[::-1]}, not the frame's {size}: fetch it again")

    RELIEF_FOLDER.mkdir(parents=True, exist_ok=True)
    lit = shade(elevation_m)
    write_webp(RELIEF_FOLDER / "relief-light.webp", relief(elevation_m, lit, LIGHT))
    write_webp(RELIEF_FOLDER / "relief-dark.webp", relief(elevation_m, lit, DARK))

    tops = elevation_m.max(axis=0) * FEET_PER_METER
    skyline = [
        [round(column / size[0], 4), round(float(tops[column : column + SKYLINE_STEP].max()))]
        for column in range(0, size[0], SKYLINE_STEP)
    ]
    ground = {
        "source": "USGS 3DEP via The National Map elevation service (public domain); scripts/stations-ground.py",
        "width_km": (east - west) / 1000,
        "height_km": (north - south) / 1000,
        "image": {"width": size[0], "height": size[1]},
        "summit": {"elev_ft": mountain["summit"]["elev_ft"], **place(summit, frame, summit)},
        "places": {key: place(position, frame, summit) for key, position in positions.items()},
        "skyline": skyline,
    }
    GROUND_FILE.write_text(json.dumps(ground, indent=2) + "\n")
    log(f"wrote {GROUND_FILE.relative_to(REPO)} and two relief images in {RELIEF_FOLDER.relative_to(REPO)}")


if __name__ == "__main__":
    main()
