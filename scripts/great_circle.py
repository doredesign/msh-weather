"""Distance, bearing and units on the earth, for the setup script's data part (plan 08, stage C)."""

import math

# --- Geometry --------------------------------------------------------------------

EARTH_RADIUS_KM = 6371.0088  # IUGG mean radius
KM_PER_MILE = 1.609344
FEET_PER_METER = 1 / 0.3048
KM_PER_DEGREE_LAT = 111.32
UTM_ZONE_WIDTH_DEG = 6
UTM_ZONE = 10  # the satellite grid's zone (EPSG:32610); plan 08 refuses others


# --- Math ------------------------------------------------------------------------------


def distance_km(start: tuple[float, float], end: tuple[float, float]) -> float:
    """Great-circle distance between two (lat, lon) points, by the haversine formula."""
    lat1, lon1, lat2, lon2 = map(math.radians, (*start, *end))
    h = math.sin((lat2 - lat1) / 2) ** 2 + math.cos(lat1) * math.cos(lat2) * math.sin((lon2 - lon1) / 2) ** 2
    return 2 * EARTH_RADIUS_KM * math.asin(math.sqrt(h))


def bearing_deg(start: tuple[float, float], end: tuple[float, float]) -> float:
    """Initial great-circle bearing from start to end, compass degrees 0 to 360."""
    lat1, lon1, lat2, lon2 = map(math.radians, (*start, *end))
    dlon = lon2 - lon1
    x = math.sin(dlon) * math.cos(lat2)
    y = math.cos(lat1) * math.sin(lat2) - math.sin(lat1) * math.cos(lat2) * math.cos(dlon)
    return math.degrees(math.atan2(x, y)) % 360


def bearing_gap_deg(a: float, b: float) -> float:
    """The smaller angle between two bearings, 0 to 180."""
    gap = abs(a - b) % 360
    return min(gap, 360 - gap)


def utm_zone(lon: float) -> int:
    return math.floor((lon + 180) / UTM_ZONE_WIDTH_DEG) + 1


def meters_to_feet(meters: float) -> int:
    return round(meters * FEET_PER_METER)


COMPASS = ("N", "NNE", "NE", "ENE", "E", "ESE", "SE", "SSE", "S", "SSW", "SW", "WSW", "W", "WNW", "NW", "NNW")


def compass_word(bearing: float) -> str:
    return COMPASS[round(bearing / 22.5) % len(COMPASS)]
