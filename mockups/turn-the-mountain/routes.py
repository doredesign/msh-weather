#!/usr/bin/env python3
"""Plan 03 stage A: the climbing routes, trails and roads for the 3D prototype, from the Forest Service.

Fetches the named trails and roads once from the USDA Forest Service EDW map
services (public domain, CC0; docs/Data-sources.md), in UTM zone 10 north, keeps
only the parts inside the 3D view's circle (terrain.json), simplifies each line,
adds points every HEIGHTMAP cell so it follows the ground, and gives each point
its height from the same heightmap the 3D view draws.

Writes routes.json beside this script: the source and the date, and each line as
[x, z, y] meters in the 3D view's model space (x east and z south of the fitted
center, y up). Nothing from OpenStreetMap: the Worm Flows route above treeline
is left out (Q-0008, Peter: no) until Peter's own GPX line.

Usage: python3 -I mockups/turn-the-mountain/routes.py
"""

import datetime as dt
import json
import math
import sys
import time
import urllib.parse
import urllib.request
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
USER_AGENT = "msh-weather (+https://msh-weather.nodecreek.com)"
TRAILS_URL = "https://apps.fs.usda.gov/arcx/rest/services/EDW/EDW_TrailNFSPublish_01/MapServer/0/query"
ROADS_URL = "https://apps.fs.usda.gov/arcx/rest/services/EDW/EDW_RoadBasic_01/MapServer/0/query"
UTM_WKID = 32610
SOURCE = "USDA Forest Service, National Forest System Trails and Roads (EDW map services); public domain, CC0 1.0"
CREDIT = "Trails and roads: U.S. Forest Service"


class Layer:
    CLIMBING_WINTER = "climbing-winter"
    CLIMBING_SUMMER = "climbing-summer"
    LOOWIT = "loowit"
    ROADS = "roads"
    TRAILS = "trails"
    SNOW = "snow"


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


# number on the map -> (layer, the name a reader knows)
TRAILS = {
    "244": (Layer.CLIMBING_WINTER, "Swift Creek Trail 244 (lower Worm Flows)"),
    "216A": (Layer.CLIMBING_SUMMER, "Ptarmigan Trail 216A (Monitor Ridge)"),
    "216H": (Layer.CLIMBING_SUMMER, "Monitor Ridge climbing route 216H"),
    "216": (Layer.LOOWIT, "Loowit Trail 216"),
    "234": (Layer.TRAILS, "Ape Canyon Trail 234"),
    "216B": (Layer.TRAILS, "June Lake Trail 216B"),
    "238A": (Layer.TRAILS, "Butte Camp Trail 238A"),
    "238": (Layer.TRAILS, "Toutle Trail 238"),
    "240": (Layer.TRAILS, "Sheep Canyon Trail 240"),
    "216D": (Layer.TRAILS, "Plains of Abraham Trail 216D"),
    "237": (Layer.TRAILS, "Blue Lake Trail 237"),
    "231": (Layer.TRAILS, "Kalama Trail 231"),
    "225": (Layer.TRAILS, "Smith Creek Trail 225"),
    "207": (Layer.TRAILS, "Truman Trail 207"),
    "221": (Layer.TRAILS, "Castle Lake Trail 221"),
    "226": (Layer.TRAILS, "Old 8123 Road Trail 226"),
    "216C": (Layer.TRAILS, "Pine Creek Trail 216C"),
    "216G": (Layer.TRAILS, "Castle Ridge Trail 216G"),
    "216E": (Layer.TRAILS, "Windy Trail 216E"),
    "184": (Layer.TRAILS, "Lava Canyon Trail 184"),
    "231D": (Layer.TRAILS, "Goat Marsh Trail 231D"),
    # Winter: ski trails by Marble Mountain Sno-Park and the groomed snowmobile
    # routes. Swift Creek's own ski line (SNO-244) is left out: it lies on the
    # climbing route, Trail 244.
    "SNO-244A": (Layer.SNOW, "Rock Pit ski trail"),
    "SNO-244B": (Layer.SNOW, "Fir ski trail"),
    "SNO-244C": (Layer.SNOW, "Silver ski trail"),
    "SNO-244D": (Layer.SNOW, "Pika ski trail"),
    "SNO-216B": (Layer.SNOW, "June Lake ski trail"),
    "SNO-236": (Layer.SNOW, "Sasquatch ski loops"),
    "SNO-236A": (Layer.SNOW, "Sasquatch middle leg"),
    "SNO-236B": (Layer.SNOW, "Sasquatch connection"),
    "SNO-R8300": (Layer.SNOW, "Road 83, groomed for snowmobiles"),
    "SNO-R8100": (Layer.SNOW, "Road 81, groomed for snowmobiles"),
    "SNO-243": (Layer.SNOW, "West Fork snowmobile route"),
    "SNO-231": (Layer.SNOW, "Kalama winter route"),
}
ROADS = {
    "8300000": (Layer.ROADS, "Forest Road 83"),
    "8100830": (Layer.ROADS, "Forest Road 830 (to Climbers Bivouac)"),
    "8123000": (Layer.ROADS, "Forest Road 8123"),
}

SIMPLIFY_M = 12.0  # Douglas-Peucker tolerance
DENSIFY_M = 30.0  # the heightmap's cell, so a line never cuts through a ridge between points
MIN_PIECE_M = 60.0  # pieces shorter than this, left by the circle's cut, are dropped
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


class Heights:
    """Bilinear heights from heightmap.u16, in model space, as the 3D view samples them."""

    def __init__(self, info: dict) -> None:
        hm = info["heightmap"]
        raw = np.fromfile(HERE / hm["file"], dtype="<u2").reshape(hm["rows"], hm["columns"])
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
    info = json.loads((HERE / "terrain.json").read_text())
    cx, cy = info["center"]["east"], info["center"]["north"]
    radius = info["circle_radius_m"]
    envelope = (cx - radius, cy - radius, cx + radius, cy + radius)
    heights = Heights(info)

    log("querying the Forest Service trails")
    trails = query(TRAILS_URL, in_list(Field.TRAIL_NO, TRAILS), f"{Field.TRAIL_NO},{Field.TRAIL_NAME}", envelope)
    log("querying the Forest Service roads")
    roads = query(ROADS_URL, in_list(Field.ROAD_ID, ROADS), f"{Field.ROAD_ID},{Field.ROAD_NAME}", envelope)

    by_number: dict[str, list[list[list[float]]]] = {}
    for features, key in ((trails, Field.TRAIL_NO), (roads, Field.ROAD_ID)):
        for feature in features:
            number = feature[Field.ATTRIBUTES][key]
            for path in feature[Field.GEOMETRY][Field.PATHS]:
                points = np.array(path, dtype=np.float64)[:, :2]
                model = np.column_stack([points[:, 0] - cx, cy - points[:, 1]])  # x east, z south
                # Clip in east-north space: z is south, but the circle does not care.
                for piece in clip_to_circle(model, radius):
                    piece = densify(simplify(piece, SIMPLIFY_M), DENSIFY_M)
                    if length(piece) < MIN_PIECE_M:
                        continue
                    y = heights.at(piece[:, 0], piece[:, 1])
                    by_number.setdefault(number, []).append(
                        [[round(float(px)), round(float(pz)), round(float(py))] for (px, pz), py in zip(piece, y)]
                    )

    wanted = {**TRAILS, **ROADS}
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
        "credit": CREDIT,
        "services": [TRAILS_URL, ROADS_URL],
        "fetched": dt.date.today().isoformat(),
        "space": "meters; [x east, z south, y up] from the fitted center in terrain.json; y from heightmap.u16",
        "circle_radius_m": radius,
        "simplify_m": SIMPLIFY_M,
        "routes": routes,
    }
    path = HERE / "routes.json"
    path.write_text(json.dumps(out, separators=(",", ":")) + "\n")
    log(f"wrote {path} ({path.stat().st_size / 1024:.0f} KB)")


if __name__ == "__main__":
    main()
