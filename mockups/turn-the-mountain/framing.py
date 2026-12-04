#!/usr/bin/env python3
"""Plan 03 stage A: the opening view from closer cameras, and what each one sees in front of the circle.

The still is drawn from about 22 km south-southeast of the mountain's center, 1,000 m
up, 32 degrees wide, keeping only ground within the circle around the mountain.
Ground outside the circle that sits between the camera and the circle is left out,
so the page's snow shows through in its shape: the white hill silhouettes along the
still's foot. This tries the same direction from closer in, with the view widened so
the mountain spans about the same share of the frame, and for each camera casts a ray
through every pixel of a 1600:302 frame (the still's shape) over a wide USGS 3DEP grid
to see what it hits first: ground inside the circle, ground outside it in front of the
mountain (the silhouettes), ground outside it behind, or sky.

Writes framing.json (each camera, for the 3D comparison page) and one "x-ray" PNG per
camera beside it. The ground is flat here, as in the 3D view: no curvature.

Usage: python3 -I mockups/turn-the-mountain/framing.py [--dem <cache.tif>]
"""

import importlib.util
import json
import math
import sys
import tempfile
import time
import urllib.request
from pathlib import Path

import numpy as np
from PIL import Image

HERE = Path(__file__).resolve().parent
TERRAIN_SCRIPT = HERE.parent.parent / "scripts" / "msh-terrain.py"
spec = importlib.util.spec_from_file_location("msh_terrain", TERRAIN_SCRIPT)
assert spec is not None and spec.loader is not None
terrain = importlib.util.module_from_spec(spec)
spec.loader.exec_module(terrain)

WIDE_HALF_M = 26_000.0  # the wide grid runs this far each way from the center
WIDE_CELL_M = 30.0
WIDE_SIZE = round(2 * WIDE_HALF_M / WIDE_CELL_M)

STILL_WIDE_DEG = 32.0
STILL_ASPECT = 1600 / 302
SUMMIT_FROM_TOP = 8 / 302  # the still keeps 8 rows of sky above the summit
FRAME_COLUMNS = 400
FRAME_ROWS = round(FRAME_COLUMNS / STILL_ASPECT)
RAY_STEP_M = 15.0
RAY_REACH_M = 45_000.0
HIDDEN_BY_FADE = 0.25  # the header fades its lowest quarter fully into the page's snow
CLEARANCE_M = 50.0  # the still's own viewpoint is 85 m above its ridge

# (distance from the center in km, eye height in m); the first is today's still.
CAMERAS = ((None, 1000.0), (14.0, 1000.0), (11.0, 1200.0), (9.0, 1500.0))


class Hit:
    SKY = 0
    INSIDE = 1
    FRONT = 2  # outside the circle, nearer the camera than the mountain's center
    BEHIND = 3


XRAY_COLORS = {
    Hit.SKY: (0, 0, 0, 0),
    Hit.INSIDE: (205, 214, 222, 255),
    Hit.FRONT: (255, 56, 96, 255),
    Hit.BEHIND: (232, 164, 0, 255),
}
XRAY_SCALE = 2


def log(message: str) -> None:
    print(f"{time.strftime('%H:%M:%S')} {message}", file=sys.stderr)


def wide_grid(info: dict, cache: Path | None):
    cx, cy = info["center"]["east"], info["center"]["north"]
    bounds = (cx - WIDE_HALF_M, cy - WIDE_HALF_M, cx + WIDE_HALF_M, cy + WIDE_HALF_M)
    with tempfile.TemporaryDirectory() as tmp:
        path = cache or Path(tmp) / "wide.tif"
        if not path.exists():
            log(f"downloading USGS 3DEP elevation, {WIDE_SIZE} x {WIDE_SIZE} at {WIDE_CELL_M:.0f} m")
            url = terrain.DEM_URL.format(*bounds, WIDE_SIZE, WIDE_SIZE)
            request = urllib.request.Request(url, headers={"User-Agent": terrain.USER_AGENT})
            with urllib.request.urlopen(request, timeout=300) as response:
                path.write_bytes(response.read())
        image = Image.open(path)
        if image.size != (WIDE_SIZE, WIDE_SIZE):
            raise ValueError(f"wide grid {path} is {image.size}, expected {WIDE_SIZE}")
        heights = np.asarray(image, dtype=np.float32)
    return terrain.Grid(heights, bounds[0], bounds[3], WIDE_CELL_M)


def summit_point(grid, center: tuple[float, float]) -> tuple[float, float, float]:
    """The highest ground within 2 km of the center: the crater rim's top."""
    span = np.arange(-2000.0, 2000.0, WIDE_CELL_M)
    east, north = np.meshgrid(center[0] + span, center[1] + span)
    ground = grid.sample(east, north)
    i = int(np.nanargmax(ground))
    return float(east.flat[i]), float(north.flat[i]), float(ground.flat[i])


def cast(grid, info: dict, camera: dict) -> np.ndarray:
    """What each pixel of the frame sees first."""
    cx, cy = info["center"]["east"], info["center"]["north"]
    radius = info["circle_radius_m"]
    yaw, pitch = math.radians(camera["yaw_deg"]), math.radians(camera["pitch_deg"])
    forward = np.array([math.sin(yaw) * math.cos(pitch), math.cos(yaw) * math.cos(pitch), math.sin(pitch)])
    right = np.array([math.cos(yaw), -math.sin(yaw), 0.0])
    up = np.cross(right, forward)
    tan_wide = math.tan(math.radians(camera["wide_deg"] / 2))
    tan_tall = tan_wide / STILL_ASPECT
    u = (np.arange(FRAME_COLUMNS) + 0.5) / FRAME_COLUMNS * 2 - 1
    origin = np.array([camera["east"], camera["north"], camera["eye_m"]])
    to_center = math.hypot(cx - camera["east"], cy - camera["north"])
    steps = np.arange(RAY_STEP_M, RAY_REACH_M, RAY_STEP_M)
    hits = np.zeros((FRAME_ROWS, FRAME_COLUMNS), dtype=np.uint8)
    for row in range(FRAME_ROWS):
        v = 1 - (row + 0.5) / FRAME_ROWS * 2
        rays = forward + np.outer(u * tan_wide, right) + v * tan_tall * up
        rays /= np.linalg.norm(rays, axis=1, keepdims=True)
        points = origin + rays[:, None, :] * steps[None, :, None]
        ground = grid.sample(points[..., 0], points[..., 1])
        under = np.nan_to_num(points[..., 2] <= ground, nan=False)
        hit_any = under.any(axis=1)
        first = np.argmax(under, axis=1)
        where = points[np.arange(FRAME_COLUMNS), first]
        inside = np.hypot(where[:, 0] - cx, where[:, 1] - cy) <= radius
        nearer = np.hypot(where[:, 0] - camera["east"], where[:, 1] - camera["north"]) < to_center
        hits[row] = np.where(
            ~hit_any, Hit.SKY, np.where(inside, Hit.INSIDE, np.where(nearer, Hit.FRONT, Hit.BEHIND))
        )
    return hits


def place_camera(grid, info: dict, distance_km: float | None, eye_m: float, summit) -> dict:
    cx, cy = info["center"]["east"], info["center"]["north"]
    ve, vn = info["viewpoint"]["east"], info["viewpoint"]["north"]
    still_distance = math.hypot(ve - cx, vn - cy)
    bearing = math.atan2(ve - cx, vn - cy)  # from the center out to the camera
    distance = still_distance if distance_km is None else distance_km * 1000
    east, north = cx + distance * math.sin(bearing), cy + distance * math.cos(bearing)
    ground = float(grid.sample(np.array([east]), np.array([north]))[0])
    if eye_m < ground + CLEARANCE_M:
        raise ValueError(f"camera {distance:.0f} m out at {eye_m:.0f} m is within {CLEARANCE_M:.0f} m of the ground ({ground:.0f} m)")
    wide = 2 * math.degrees(math.atan(math.tan(math.radians(STILL_WIDE_DEG / 2)) * still_distance / distance))
    tan_tall = math.tan(math.radians(wide / 2)) / STILL_ASPECT
    se, sn, sh = summit
    summit_angle = math.atan2(sh - eye_m, math.hypot(se - east, sn - north))
    pitch = summit_angle - math.atan(tan_tall * (1 - 2 * SUMMIT_FROM_TOP))
    yaw = math.degrees(math.atan2(cx - east, cy - north)) % 360
    return {
        "distance_km": round(distance / 1000, 2),
        "eye_m": eye_m,
        "ground_under_m": round(ground),
        "wide_deg": round(wide, 2),
        "pitch_deg": round(math.degrees(pitch), 3),
        "yaw_deg": round(yaw, 3),
        "east": round(east, 1),
        "north": round(north, 1),
        "model": {"x": round(east - cx, 1), "y": eye_m, "z": round(cy - north, 1)},
    }


def share(hits: np.ndarray, kind: int) -> float:
    return round(100 * float((hits == kind).mean()), 1)


def main(argv: list[str]) -> None:
    cache = Path(argv[1]) if len(argv) == 2 and argv[0] == "--dem" else None
    if argv and cache is None:
        raise SystemExit("usage: python3 -I mockups/turn-the-mountain/framing.py [--dem <cache.tif>]")
    info = json.loads((HERE / "terrain.json").read_text())
    grid = wide_grid(info, cache)
    summit = summit_point(grid, (info["center"]["east"], info["center"]["north"]))
    log(f"summit (rim top) {summit[2]:.0f} m")
    cameras = []
    for distance_km, eye_m in CAMERAS:
        camera = place_camera(grid, info, distance_km, eye_m, summit)
        hits = cast(grid, info, camera)
        visible = hits[: round(FRAME_ROWS * (1 - HIDDEN_BY_FADE))]
        name = f"xray-{camera['distance_km']:.0f}km.png"
        colors = np.array([XRAY_COLORS[k] for k in sorted(XRAY_COLORS)], dtype=np.uint8)
        Image.fromarray(colors[hits]).resize(
            (FRAME_COLUMNS * XRAY_SCALE, FRAME_ROWS * XRAY_SCALE), Image.Resampling.NEAREST
        ).save(HERE / name)
        camera.update(
            {
                "xray": name,
                "inside_pct": share(hits, Hit.INSIDE),
                "front_outside_pct": share(hits, Hit.FRONT),
                "front_outside_above_fade_pct": share(visible, Hit.FRONT),
                "behind_outside_pct": share(hits, Hit.BEHIND),
                "sky_pct": share(hits, Hit.SKY),
            }
        )
        cameras.append(camera)
        log(json.dumps(camera))
    (HERE / "framing.json").write_text(json.dumps({"frame": "1600:302", "cameras": cameras}, indent=2) + "\n")
    log(f"wrote {HERE / 'framing.json'}")


if __name__ == "__main__":
    main(sys.argv[1:])
