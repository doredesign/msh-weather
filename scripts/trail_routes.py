"""The climbing routes, trails and roads the 3D view draws (plan 03), and the trail candidates.

Fetches the trails and roads the mountain's setup file names from the USDA
Forest Service EDW map services (public domain, CC0; docs/Data-sources.md), in
UTM zone 10 north, and reads the site's own lines (a GeoJSON file beside the
setup file, where the Forest Service has none). Nothing from OpenStreetMap
(Q-0008). Keeps only the parts inside the 3D view's circle, cuts any stretch
the setup file asks for, ends each climbing route at its top, simplifies each
line, adds points every heightmap cell so it follows the ground, and gives
each point its height from the heightmap the 3D view draws.

routes.json: each route's layer (ROUTE_LAYER in src/lib/settings.ts), name and
lines, each point [x, z, y] in whole meters in the 3D view's model space (x
east and z south of the mountain's fitted center, y up).
"""

import datetime as dt
import json
import math
import urllib.parse
from pathlib import Path

import numpy as np

from elevation_grid import DECIMETERS_PER_METER
from polite_fetch import Fetch, log
from route_geometry import clip_to_circle, densify, length, simplify, stretch_between, to_the_top
from setup_file import Layer, MountainSetup
from utm_zone10 import UTM_ZONE10_WKID, to_utm

TRAILS_URL = "https://apps.fs.usda.gov/arcx/rest/services/EDW/EDW_TrailNFSPublish_01/MapServer/0/query"
ROADS_URL = "https://apps.fs.usda.gov/arcx/rest/services/EDW/EDW_RoadBasic_01/MapServer/0/query"
FOREST_SERVICE_SOURCE = (
    "USDA Forest Service, National Forest System Trails and Roads (EDW map services), public domain, CC0 1.0"
)
ROUTES_FILE = "routes.json"
EVERY_TRAIL = "1=1"
OBJECT_ID = "objectid"

SIMPLIFY_M = 12.0  # Douglas-Peucker tolerance
MIN_PIECE_M = 60.0  # pieces shorter than this, left by the circle's cut, are dropped
CLIMBING_LAYERS = (Layer.CLIMBING,)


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
    MORE = "exceededTransferLimit"
    COORDINATES = "coordinates"
    PROPERTIES = "properties"
    TITLE = "title"


def query(fetch: Fetch, url: str, where: str, fields: str, envelope: tuple[float, ...]) -> list[dict]:
    """Every feature matching where inside the envelope; fails loudly past one page of the service's."""
    params = {
        "where": where,
        "geometry": ",".join(f"{v:.0f}" for v in envelope),
        "geometryType": "esriGeometryEnvelope",
        "inSR": UTM_ZONE10_WKID,
        "outSR": UTM_ZONE10_WKID,
        "spatialRel": "esriSpatialRelIntersects",
        "outFields": fields,
        "returnGeometry": "true",
        "orderByFields": OBJECT_ID,  # the same order every run, so a rerun gives the same file
        "f": "json",
    }
    answer = json.loads(fetch(f"{url}?{urllib.parse.urlencode(params)}"))
    if Field.ERROR in answer:
        raise RuntimeError(f"query {url} where {where}: {answer[Field.ERROR]}")
    if answer.get(Field.MORE):
        raise RuntimeError(f"query {url} where {where}: more features than one page of the service's")
    return answer[Field.FEATURES]


def in_list(field: str, values) -> str:
    return f"{field} IN ({','.join(repr(v) for v in values)})"


class Heights:
    """Bilinear heights from the heightmap, in model space, as the 3D view samples them."""

    def __init__(self, info: dict, folder: Path) -> None:
        hm = info["heightmap"]
        raw = np.fromfile(folder / hm["file"], dtype="<u2").reshape(hm["rows"], hm["columns"])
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


def paths_by_key(features: list[dict], key_field: str) -> dict[str, list[np.ndarray]]:
    found: dict[str, list[np.ndarray]] = {}
    for feature in features:
        key = feature[Field.ATTRIBUTES][key_field]
        for path in feature[Field.GEOMETRY][Field.PATHS]:
            found.setdefault(key, []).append(np.array(path, dtype=np.float64)[:, :2])
    return found


def own_paths(setup: MountainSetup, folder: Path) -> dict[str, list[np.ndarray]]:
    """The site's own lines in UTM 10N, by key."""
    if setup.own_lines is None:
        return {}
    by_title = {line.title: line for line in setup.own_lines.lines}
    collection = json.loads((folder / setup.own_lines.file).read_text())
    found: dict[str, list[np.ndarray]] = {}
    for feature in collection[Field.FEATURES]:
        title = feature[Field.PROPERTIES][Field.TITLE]
        if title not in by_title:
            raise RuntimeError(f"{setup.own_lines.file}: the setup file names no line titled {title!r}")
        points = [to_utm(lat, lon) for lon, lat, *_ in feature[Field.GEOMETRY][Field.COORDINATES]]
        found.setdefault(by_title[title].key, []).append(np.array(points))
    return found


def model_lines(paths: list[np.ndarray], center: tuple[float, float], radius: float, heights: Heights, climbing: bool):
    """Each path's pieces inside the circle, as [x, z, y] whole meter points."""
    cx, cy = center
    lines = []
    for points in paths:
        model = np.column_stack([points[:, 0] - cx, cy - points[:, 1]])  # x east, z south
        # Clip in east-north space: z is south, but the circle does not care.
        for piece in clip_to_circle(model, radius):
            piece = densify(simplify(piece, SIMPLIFY_M), heights.cell)
            if length(piece) < MIN_PIECE_M:
                continue
            y = heights.at(piece[:, 0], piece[:, 1])
            line = [[round(float(px)), round(float(pz)), round(float(py))] for (px, pz), py in zip(piece, y)]
            lines.append(to_the_top(line) if climbing else line)
    return lines


def build_routes(fetch: Fetch, setup: MountainSetup, setup_folder: Path, info: dict, terrain_dir: Path, today: dt.date):
    """routes.json's content, from the setup file's picks."""
    cx, cy = info["center"]["east"], info["center"]["north"]
    radius = info["circle_radius_m"]
    envelope = (cx - radius, cy - radius, cx + radius, cy + radius)
    heights = Heights(info, terrain_dir)
    found: dict[str, list[np.ndarray]] = {}
    trails = {r.number: r for r in setup.trails}
    roads = {r.number: r for r in setup.roads}
    if trails:
        log("querying the Forest Service trails")
        fields = f"{Field.TRAIL_NO},{Field.TRAIL_NAME}"
        found |= paths_by_key(
            query(fetch, TRAILS_URL, in_list(Field.TRAIL_NO, trails), fields, envelope), Field.TRAIL_NO
        )
    if roads:
        log("querying the Forest Service roads")
        fields = f"{Field.ROAD_ID},{Field.ROAD_NAME}"
        found |= paths_by_key(query(fetch, ROADS_URL, in_list(Field.ROAD_ID, roads), fields, envelope), Field.ROAD_ID)
    found |= own_paths(setup, setup_folder)
    landmarks = {mark.key: to_utm(mark.lat, mark.lon) for mark in setup.landmarks}
    for cut in setup.stretches:
        found[cut.number] = [stretch_between(found[cut.number], found[cut.to_nearer_end_of], landmarks[cut.start])]
    own = {line.key: line for line in setup.own_lines.lines} if setup.own_lines else {}
    wanted = {**trails, **roads, **own}
    routes = []
    for number, pick in wanted.items():
        lines = model_lines(found.get(number, []), (cx, cy), radius, heights, pick.layer in CLIMBING_LAYERS)
        if not lines:
            raise RuntimeError(f"not found inside the circle: {number} ({pick.name})")
        km = sum(length(np.array(line)[:, :2]) for line in lines) / 1000
        log(f"{pick.name}: {len(lines)} lines, {sum(len(l) for l in lines)} points, {km:.1f} km inside the circle")
        routes.append(
            {"layer": pick.layer, "name": pick.name, "number": number, "km_inside": round(km, 1), "lines": lines}
        )
    source = FOREST_SERVICE_SOURCE
    if setup.own_lines is not None:
        source += f"; and this site's own lines ({setup.own_lines.path_in_repo})"
    return {
        "source": source,
        "services": [TRAILS_URL, ROADS_URL],
        "fetched": today.isoformat(),
        "space": "meters; [x east, z south, y up] from the fitted center in terrain.json; y from heightmap.u16",
        "circle_radius_m": radius,
        "simplify_m": SIMPLIFY_M,
        "routes": routes,
    }


def write_routes(routes: dict, terrain_dir: Path) -> None:
    path = terrain_dir / ROUTES_FILE
    path.write_text(json.dumps(routes, separators=(",", ":")) + "\n")
    log(f"wrote {path} ({path.stat().st_size / 1024:.0f} KB)")


def trail_candidates(fetch: Fetch, info: dict, terrain_dir: Path) -> list[dict]:
    """Every named trail with a piece inside the circle: its number, name, km inside, lowest and highest ground."""
    cx, cy = info["center"]["east"], info["center"]["north"]
    radius = info["circle_radius_m"]
    envelope = (cx - radius, cy - radius, cx + radius, cy + radius)
    heights = Heights(info, terrain_dir)
    log("querying every Forest Service trail in the circle, for the candidates")
    features = query(fetch, TRAILS_URL, EVERY_TRAIL, f"{Field.TRAIL_NO},{Field.TRAIL_NAME}", envelope)
    names = {f[Field.ATTRIBUTES][Field.TRAIL_NO]: f[Field.ATTRIBUTES][Field.TRAIL_NAME] for f in features}
    found = []
    for number, paths in paths_by_key(features, Field.TRAIL_NO).items():
        lines = model_lines(paths, (cx, cy), radius, heights, climbing=False)
        if not lines or not names.get(number):
            continue
        ys = [p[2] for line in lines for p in line]
        nearest = min(math.hypot(p[0], p[1]) for line in lines for p in line)
        km = sum(length(np.array(line)[:, :2]) for line in lines) / 1000
        found.append(
            {
                "number": number,
                "name": names[number],
                "km_inside": round(km, 1),
                "low_m": min(ys),
                "high_m": max(ys),
                "nearest_center_m": round(nearest),
            }
        )
    return sorted(found, key=lambda c: -c["high_m"])
