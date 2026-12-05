#!/usr/bin/env python3
"""Plan 03: the climbing routes, trails and roads the 3D view draws, built once.

Fetches the named trails and roads from the USDA Forest Service EDW map
services (public domain, CC0; docs/Data-sources.md), in UTM zone 10 north, and
reads Peter's own lines (msh-routes-peter.geojson, where the Forest Service has
none). Nothing from OpenStreetMap (Q-0008). Keeps only the parts inside the 3D
view's circle (r2/terrain/mt-st-helens/terrain.json), cuts the Toutle Trail to its
stretch from Red Rock Pass to Butte Camp, ends each climbing route at its top,
simplifies each line, adds points every heightmap cell so it follows the
ground, and gives each point its height from the same heightmap the 3D view
draws (r2/terrain/mt-st-helens/heightmap.u16, from scripts/msh-terrain.py, which runs
first).

Writes r2/terrain/mt-st-helens/routes.json (r2/ mirrors the R2 bucket, where
the ground data is kept instead of git; plan 08, stage B2): the sources, the date, and each route's
layer (ROUTE_LAYER in src/lib/settings.ts), name and lines, each point
[x, z, y] whole meters in the 3D view's model space (x east and z south of the
mountain's fitted center, y up). Rebuild by hand when a trail moves.

Usage: python3 -I scripts/msh-routes.py
"""

import datetime as dt
import importlib.util
import json
import math
import sys
import time
import urllib.parse
import urllib.request
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
TERRAIN_DIR = HERE.parent / "r2" / "terrain" / "mt-st-helens"
OUT_FILE = TERRAIN_DIR / "routes.json"
USER_AGENT = "msh-weather (+https://msh-weather.nodecreek.com)"
TRAILS_URL = "https://apps.fs.usda.gov/arcx/rest/services/EDW/EDW_TrailNFSPublish_01/MapServer/0/query"
ROADS_URL = "https://apps.fs.usda.gov/arcx/rest/services/EDW/EDW_RoadBasic_01/MapServer/0/query"
UTM_WKID = 32610
SOURCE = (
    "USDA Forest Service, National Forest System Trails and Roads (EDW map services), public domain, CC0 1.0;"
    " and this site's own lines (scripts/msh-routes-peter.geojson)"
)


class Layer:
    """ROUTE_LAYER in src/lib/settings.ts."""

    CLIMBING = "climbing"
    LOOWIT = "loowit"
    ROADS = "roads"
    TRAILS = "trails"


class Field:
    TRAIL_NO = "trail_no"
    TRAIL_NAME = "trail_name"
    ROAD_ID = "id"
    ROAD_NAME = "name"
    FEATURES = "features"
    ATTRIBUTES = "attributes"
    GEOMETRY = "geometry"
    PATHS = "paths"
    ERROR = "error"
    COORDINATES = "coordinates"
    PROPERTIES = "properties"
    TITLE = "title"


# number on the map -> (layer, the name a reader knows). Peter's list, 2026-12-04.
TRAILS = {
    "244": (Layer.CLIMBING, "Swift Creek Trail 244 (lower Worm Flows)"),
    "216A": (Layer.CLIMBING, "Ptarmigan Trail 216A (Monitor Ridge)"),
    "216H": (Layer.CLIMBING, "Monitor Ridge climbing route 216H"),
    "216": (Layer.LOOWIT, "Loowit Trail 216"),
    "234": (Layer.TRAILS, "Ape Canyon Trail 234"),
    "216B": (Layer.TRAILS, "June Lake Trail 216B"),
    "238A": (Layer.TRAILS, "Butte Camp Trail 238A"),
    "238": (Layer.TRAILS, "Toutle Trail 238, Red Rock Pass to Butte Camp"),
    "240": (Layer.TRAILS, "Sheep Canyon Trail 240"),
    "237": (Layer.TRAILS, "Blue Lake Trail 237"),
}
ROADS = {
    "8300000": (Layer.ROADS, "Forest Road 83"),
    "8100830": (Layer.ROADS, "Forest Road 830 (to Climbers Bivouac)"),
    "8123000": (Layer.ROADS, "Forest Road 8123"),
}
# Peter's own lines (GeoJSON, longitude and latitude), drawn by him where the
# Forest Service has none: title in his file -> (key, layer, the name a reader knows).
PETER_FILE = "msh-routes-peter.geojson"
PETER_LINES = {
    "Worm Flows Winter Climbing Route": ("worm-flows", Layer.CLIMBING, "Worm Flows winter climbing route"),
    "West Fork Snowmobile trail": ("west-fork", Layer.TRAILS, "West Fork snowmobile trail"),
}
CLIMBING_LAYERS = (Layer.CLIMBING,)

# Only the Toutle Trail's stretch from the Red Rock Pass trailhead to the foot
# of the Butte Camp Trail, so Butte Camp reaches its trailhead. The trailhead is
# the Forest Service's "RED ROCK PASS TH" (EDW_InfraRecreationSites_01), UTM 10N.
TOUTLE = "238"
BUTTE_CAMP = "238A"
RED_ROCK_PASS_TH = (559178.0, 5110314.0)

SIMPLIFY_M = 12.0  # Douglas-Peucker tolerance
DENSIFY_M = 30.0  # the heightmap's cell, so a line never cuts through a ridge between points
MIN_PIECE_M = 60.0
NEAR_M = 150.0  # how close a line must pass to a trailhead or a junction  # pieces shorter than this, left by the circle's cut, are dropped
DECIMETERS_PER_METER = 10
FETCH_TIMEOUT_S = 60


def log(message: str) -> None:
    print(f"{time.strftime('%H:%M:%S')} {message}", file=sys.stderr)


def query(url: str, where: str, fields: str, envelope: tuple[float, float, float, float]) -> list[dict]:
    params = {
        "where": where,
        "geometry": ",".join(f"{v:.0f}" for v in envelope),
        "geometryType": "esriGeometryEnvelope",
        "inSR": UTM_WKID,
        "outSR": UTM_WKID,
        "spatialRel": "esriSpatialRelIntersects",
        "outFields": fields,
        "returnGeometry": "true",
        "f": "json",
    }
    request = urllib.request.Request(f"{url}?{urllib.parse.urlencode(params)}", headers={"User-Agent": USER_AGENT})
    with urllib.request.urlopen(request, timeout=FETCH_TIMEOUT_S) as response:
        answer = json.loads(response.read())
    if Field.ERROR in answer:
        raise RuntimeError(f"query {url} where {where}: {answer[Field.ERROR]}")
    return answer[Field.FEATURES]


def in_list(field: str, values) -> str:
    return f"{field} IN ({','.join(repr(v) for v in values)})"


def clip_to_circle(path: np.ndarray, radius: float) -> list[np.ndarray]:
    """The runs of a path inside the circle around (0, 0), cut exactly at the edge."""
    pieces: list[list[np.ndarray]] = []
    current: list[np.ndarray] = []
    inside = np.hypot(path[:, 0], path[:, 1]) <= radius
    for i in range(len(path)):
        if i > 0 and inside[i] != inside[i - 1]:
            a, b = path[i - 1], path[i]
            d = b - a
            # Solve |a + t d| = radius for t in [0, 1].
            qa, qb, qc = d @ d, 2 * (a @ d), a @ a - radius * radius
            roots = [(-qb + s * math.sqrt(max(qb * qb - 4 * qa * qc, 0))) / (2 * qa) for s in (-1, 1)]
            t = min((r for r in roots if 0 <= r <= 1), key=lambda r: r, default=0.0)
            edge = a + t * d
            if inside[i - 1]:
                current.append(edge)
                pieces.append(current)
                current = []
            else:
                current = [edge]
        if inside[i]:
            current.append(path[i])
    if current:
        pieces.append(current)
    return [np.array(p) for p in pieces if len(p) > 1]


def simplify(points: np.ndarray, tolerance: float) -> np.ndarray:
    """Douglas-Peucker."""
    if len(points) < 3:
        return points
    a, b = points[0], points[-1]
    d = b - a
    length = math.hypot(*d)
    rel = points - a
    off = np.abs(d[0] * rel[:, 1] - d[1] * rel[:, 0]) / length if length else np.hypot(rel[:, 0], rel[:, 1])
    i = int(np.argmax(off))
    if off[i] <= tolerance:
        return np.array([a, b])
    return np.vstack([simplify(points[: i + 1], tolerance)[:-1], simplify(points[i:], tolerance)])


def densify(points: np.ndarray, step: float) -> np.ndarray:
    out = [points[0]]
    for a, b in zip(points[:-1], points[1:]):
        count = max(1, math.ceil(math.hypot(*(b - a)) / step))
        out.extend(a + (b - a) * (k / count) for k in range(1, count + 1))
    return np.array(out)


def length(points: np.ndarray) -> float:
    return float(np.sum(np.hypot(*np.diff(points, axis=0).T)))


def load_terrain_script():
    """scripts/msh-terrain.py, for its UTM conversion (its name has a hyphen, so no plain import)."""
    path = HERE / "msh-terrain.py"
    spec = importlib.util.spec_from_file_location("msh_terrain", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def peter_paths() -> dict[str, list[np.ndarray]]:
    """Peter's lines in UTM 10N, by key."""
    to_utm = load_terrain_script().to_utm
    collection = json.loads((HERE / PETER_FILE).read_text())
    found: dict[str, list[np.ndarray]] = {}
    for feature in collection[Field.FEATURES]:
        title = feature[Field.PROPERTIES][Field.TITLE]
        if title not in PETER_LINES:
            raise RuntimeError(f"{PETER_FILE}: no layer for the line titled {title!r}")
        key = PETER_LINES[title][0]
        points = [to_utm(lat, lon) for lon, lat, *_ in feature[Field.GEOMETRY][Field.COORDINATES]]
        found.setdefault(key, []).append(np.array(points))
    return found


def nearest(points: np.ndarray, target: tuple[float, float]) -> tuple[int, float]:
    gaps = np.hypot(points[:, 0] - target[0], points[:, 1] - target[1])
    i = int(np.argmin(gaps))
    return i, float(gaps[i])


def red_rock_pass_stretch(toutle_paths: list[np.ndarray], butte_camp_paths: list[np.ndarray]) -> np.ndarray:
    """The Toutle Trail between the Red Rock Pass trailhead and the Butte Camp Trail's nearer end."""
    ends = [path[k] for path in butte_camp_paths for k in (0, -1)]
    butte_foot = min(ends, key=lambda e: math.hypot(e[0] - RED_ROCK_PASS_TH[0], e[1] - RED_ROCK_PASS_TH[1]))
    for path in toutle_paths:
        i, gap_th = nearest(path, RED_ROCK_PASS_TH)
        j, gap_foot = nearest(path, (butte_foot[0], butte_foot[1]))
        if gap_th < NEAR_M and gap_foot < NEAR_M:
            return path[min(i, j) : max(i, j) + 1]
    raise RuntimeError(f"Toutle Trail {TOUTLE}: no line passes within {NEAR_M} m of both Red Rock Pass and Butte Camp")


def to_the_top(line: list[list[int]]) -> list[list[int]]:
    """A climbing route ends at its highest point: past it, the line runs down into the crater."""
    top = max(range(len(line)), key=lambda k: line[k][2])
    return line[: top + 1] if top >= len(line) // 2 else line[top:]


class Heights:
    """Bilinear heights from heightmap.u16, in model space, as the 3D view samples them."""

    def __init__(self, info: dict) -> None:
        hm = info["heightmap"]
        raw = np.fromfile(TERRAIN_DIR / hm["file"], dtype="<u2").reshape(hm["rows"], hm["columns"])
        self.heights = raw.astype(np.float64) / DECIMETERS_PER_METER
        self.cell = hm["cell_m"]
        self.west = info["bounds"]["west"]
        self.north = info["bounds"]["north"]
        self.center = (info["center"]["east"], info["center"]["north"])

    def at(self, x: np.ndarray, z: np.ndarray) -> np.ndarray:
        col = (x + self.center[0] - self.west) / self.cell - 0.5
        row = (self.north - (self.center[1] - z)) / self.cell - 0.5
        rows, cols = self.heights.shape
        c0 = np.clip(np.floor(col).astype(int), 0, cols - 2)
        r0 = np.clip(np.floor(row).astype(int), 0, rows - 2)
        tc, tr = np.clip(col - c0, 0, 1), np.clip(row - r0, 0, 1)
        h = self.heights
        top = h[r0, c0] * (1 - tc) + h[r0, c0 + 1] * tc
        bottom = h[r0 + 1, c0] * (1 - tc) + h[r0 + 1, c0 + 1] * tc
        return top * (1 - tr) + bottom * tr


def main() -> None:
    info = json.loads((TERRAIN_DIR / "terrain.json").read_text())
    cx, cy = info["center"]["east"], info["center"]["north"]
    radius = info["circle_radius_m"]
    envelope = (cx - radius, cy - radius, cx + radius, cy + radius)
    heights = Heights(info)

    log("querying the Forest Service trails")
    trails = query(TRAILS_URL, in_list(Field.TRAIL_NO, TRAILS), f"{Field.TRAIL_NO},{Field.TRAIL_NAME}", envelope)
    log("querying the Forest Service roads")
    roads = query(ROADS_URL, in_list(Field.ROAD_ID, ROADS), f"{Field.ROAD_ID},{Field.ROAD_NAME}", envelope)

    paths_by_number: dict[str, list[np.ndarray]] = {}
    for features, key in ((trails, Field.TRAIL_NO), (roads, Field.ROAD_ID)):
        for feature in features:
            number = feature[Field.ATTRIBUTES][key]
            for path in feature[Field.GEOMETRY][Field.PATHS]:
                paths_by_number.setdefault(number, []).append(np.array(path, dtype=np.float64)[:, :2])
    paths_by_number.update(peter_paths())
    if TOUTLE in paths_by_number:
        paths_by_number[TOUTLE] = [red_rock_pass_stretch(paths_by_number[TOUTLE], paths_by_number[BUTTE_CAMP])]

    peter = {key: (layer, name) for key, layer, name in PETER_LINES.values()}
    layer_of = {number: layer for number, (layer, _) in {**TRAILS, **ROADS, **peter}.items()}
    by_number: dict[str, list[list[list[float]]]] = {}
    for number, paths in paths_by_number.items():
        for points in paths:
            model = np.column_stack([points[:, 0] - cx, cy - points[:, 1]])  # x east, z south
            # Clip in east-north space: z is south, but the circle does not care.
            for piece in clip_to_circle(model, radius):
                piece = densify(simplify(piece, SIMPLIFY_M), DENSIFY_M)
                if length(piece) < MIN_PIECE_M:
                    continue
                y = heights.at(piece[:, 0], piece[:, 1])
                line = [[round(float(px)), round(float(pz)), round(float(py))] for (px, pz), py in zip(piece, y)]
                if layer_of[number] in CLIMBING_LAYERS:
                    line = to_the_top(line)
                by_number.setdefault(number, []).append(line)

    wanted = {**TRAILS, **ROADS, **peter}
    missing = [n for n in wanted if n not in by_number]
    if missing:
        raise RuntimeError(f"not found inside the circle: {missing}")
    routes = []
    for number, (layer, name) in wanted.items():
        lines = by_number[number]
        km = sum(length(np.array(line)[:, :2]) for line in lines) / 1000
        log(f"{name}: {len(lines)} lines, {sum(len(l) for l in lines)} points, {km:.1f} km inside the circle")
        routes.append({"layer": layer, "name": name, "number": number, "km_inside": round(km, 1), "lines": lines})
    out = {
        "source": SOURCE,
        "services": [TRAILS_URL, ROADS_URL],
        "fetched": dt.date.today().isoformat(),
        "space": "meters; [x east, z south, y up] from the fitted center in terrain.json; y from heightmap.u16",
        "circle_radius_m": radius,
        "simplify_m": SIMPLIFY_M,
        "routes": routes,
    }
    OUT_FILE.write_text(json.dumps(out, separators=(",", ":")) + "\n")
    log(f"wrote {OUT_FILE} ({OUT_FILE.stat().st_size / 1024:.0f} KB)")


if __name__ == "__main__":
    main()
