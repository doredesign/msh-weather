"""Line geometry for the 3D view's routes: cut to the circle, simplify, densify, end at the top."""

import math

import numpy as np

NEAR_M = 150.0  # how close a line must pass to a stretch's start or its end trail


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
    span = math.hypot(*d)
    rel = points - a
    off = np.abs(d[0] * rel[:, 1] - d[1] * rel[:, 0]) / span if span else np.hypot(rel[:, 0], rel[:, 1])
    i = int(np.argmax(off))
    if off[i] <= tolerance:
        return np.array([a, b])
    return np.vstack([simplify(points[: i + 1], tolerance)[:-1], simplify(points[i:], tolerance)])


def densify(points: np.ndarray, step: float) -> np.ndarray:
    """Points at most step apart, so a line never cuts through a ridge between two of them."""
    out = [points[0]]
    for a, b in zip(points[:-1], points[1:]):
        count = max(1, math.ceil(math.hypot(*(b - a)) / step))
        out.extend(a + (b - a) * (k / count) for k in range(1, count + 1))
    return np.array(out)


def length(points: np.ndarray) -> float:
    return float(np.sum(np.hypot(*np.diff(points, axis=0).T)))


def nearest(points: np.ndarray, target: tuple[float, float]) -> tuple[int, float]:
    gaps = np.hypot(points[:, 0] - target[0], points[:, 1] - target[1])
    i = int(np.argmin(gaps))
    return i, float(gaps[i])


def stretch_between(paths: list[np.ndarray], end_trail: list[np.ndarray], start: tuple[float, float]) -> np.ndarray:
    """The stretch of a trail from a start place to the end of another trail nearer that start.

    St. Helens: the Toutle Trail from the Red Rock Pass trailhead to the foot of
    the Butte Camp Trail, so Butte Camp reaches its trailhead.
    """
    ends = [path[k] for path in end_trail for k in (0, -1)]
    foot = min(ends, key=lambda e: math.hypot(e[0] - start[0], e[1] - start[1]))
    for path in paths:
        i, gap_start = nearest(path, start)
        j, gap_foot = nearest(path, (foot[0], foot[1]))
        if gap_start < NEAR_M and gap_foot < NEAR_M:
            return path[min(i, j) : max(i, j) + 1]
    raise RuntimeError(f"no line passes within {NEAR_M} m of both the stretch's start and its end trail")


def to_the_top(line: list[list[int]]) -> list[list[int]]:
    """A climbing route ends at its highest point: past it, the line runs down into a crater."""
    top = max(range(len(line)), key=lambda k: line[k][2])
    return line[: top + 1] if top >= len(line) // 2 else line[top:]
