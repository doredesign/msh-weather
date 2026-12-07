"""UTM zone 10 north on WGS84 (EPSG:32610), the satellite grid's and the 3D view's ground.

By the Kruger series (Karney 2011, to n^3): good to well under a millimeter
across the zone. Every mountain plan 08 names lies in zone 10; the setup
script refuses the rest before anything reaches here.
"""

import math

WGS84_A = 6_378_137.0
WGS84_F = 1 / 298.257223563
UTM_K0 = 0.9996
UTM_FALSE_EASTING = 500_000.0
UTM_ZONE10_MERIDIAN_DEG = -123.0
UTM_ZONE10_WKID = 32610
METERS_PER_DEGREE = 111_320.0  # the flat-earth scale the skyline and the still use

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


def flat_offset_m(start: tuple[float, float], end: tuple[float, float]) -> tuple[float, float]:
    """Meters east and north from one lat, lon to another, flat over a few tens of km."""
    north = (end[0] - start[0]) * METERS_PER_DEGREE
    east = (end[1] - start[1]) * METERS_PER_DEGREE * math.cos(math.radians(start[0]))
    return east, north


def distance_and_bearing(start: tuple[float, float], end: tuple[float, float]) -> tuple[float, float]:
    """Meters and compass degrees from one lat, lon to another, flat over a few km."""
    east, north = flat_offset_m(start, end)
    return math.hypot(east, north), math.degrees(math.atan2(east, north)) % 360


def offset_place(start: tuple[float, float], bearing_deg: float, meters: float) -> tuple[float, float]:
    """The lat, lon this many meters from start along a compass bearing, on the same flat scale."""
    east = meters * math.sin(math.radians(bearing_deg))
    north = meters * math.cos(math.radians(bearing_deg))
    lat = start[0] + north / METERS_PER_DEGREE
    return lat, start[1] + east / (METERS_PER_DEGREE * math.cos(math.radians(start[0])))
