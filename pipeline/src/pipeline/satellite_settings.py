"""Every setting the satellite view uses (plan 02): one home, imported everywhere.

The viewpoint and framing match scripts/msh-skyline.py, so the image lines up
with the header's drawn skyline. The sources and their terms are in
docs/Data-sources.md.
"""

from dataclasses import dataclass
from enum import IntEnum, StrEnum

# --- Where the passes come from ---------------------------------------------

# Element 84 Earth Search: a free STAC catalog of the AWS Open Data copy of
# Sentinel-2 L2A. No account and no key.
STAC_SEARCH_URL = "https://earth-search.aws.element84.com/v1/search"
SENTINEL_COLLECTION = "sentinel-2-l2a"
DAYS_BACK = 30
SEARCH_LIMIT = 100
# The cloud probability layer is an s3:// path in a public bucket; GDAL reads
# it without signing the request.
GDAL_OPTIONS = {"AWS_NO_SIGN_REQUEST": "YES"}

LONLAT_CRS = "EPSG:4326"
GRID_CRS = "EPSG:32610"  # UTM zone 10 north, the Sentinel-2 tiles' own grid

# The mountain's ground: USGS 3DEP elevation over exactly the grid, at its 10 m
# cells, fetched once by scripts/msh-terrain.py and kept in the R2 bucket
# under ground/<mountain id>/ (plan 08, stage B2), not in git. The refresh's
# state job downloads it and the satellite job reads it from the folder given
# as --elevation. The ground does not change between refreshes, so no refresh
# fetches it from USGS (a busy service once cost a run its view: HTTP 504, run
# 47410262436).
ELEVATION_FILE = "elevation-10m.u16.gz"  # gzip of little-endian uint16 decimeters, row 0 north
ELEVATION_INFO_FILE = "elevation-10m.json"


class ElevationField(StrEnum):
    """elevation-10m.json's fields, as scripts/msh-terrain.py writes them."""

    WEST = "west"
    NORTH = "north"
    SIZE = "size"
    CELL_M = "cell_m"


class Asset(StrEnum):
    """The layers read from each pass, by their Earth Search asset names."""

    RED = "red"
    GREEN = "green"
    BLUE = "blue"
    SWIR16 = "swir16"
    SCENE = "scl"
    CLOUD = "cloud"


class StacField(StrEnum):
    FEATURES = "features"
    MATCHED = "numberMatched"
    ID = "id"
    PROPERTIES = "properties"
    DATETIME = "datetime"
    ASSETS = "assets"
    HREF = "href"


# --- The ground covered and the view ----------------------------------------


@dataclass(frozen=True)
class LatLon:
    lat: float
    lon: float


# The mountain's own center (plan 03), found from its shape rather than picked:
# circles fitted by least squares to the cone's contours from 1,500 to 2,250 m,
# with the open north side of the crater and the lava flows dropped, and the
# median of their centers taken. Worked out once by scripts/msh-terrain.py
# (its "fitted_center" in public/terrain/terrain.json), which fails loudly if
# a new fit lands more than 2 m from this. 753 m northeast of the
# summit point below. The grid, the still's kept ground and the 3D view all
# center on it.
MOUNTAIN_CENTER = LatLon(46.196817, -122.188954)


@dataclass(frozen=True)
class Scene:
    """Where the view is from and what it frames, in degrees and meters."""

    summit: LatLon  # the view's azimuth is aimed here
    center: LatLon  # the middle of the ground the view keeps
    viewpoint: LatLon
    eye_m: float  # the eye's height above sea level
    radius_m: float  # ground farther than this from the center is left out
    half_width_deg: float  # half the view's width, either side of the summit
    width_px: int
    sky_rows: int  # empty rows above the summit; the page puts its own gap above the image
    step_m: float  # how far each ray moves per sample


MSH_SCENE = Scene(
    summit=LatLon(46.1912, -122.1944),
    center=MOUNTAIN_CENTER,
    viewpoint=LatLon(46.000, -122.1218),
    eye_m=1000.0,
    radius_m=9000.0,
    half_width_deg=16.0,
    width_px=1600,
    sky_rows=8,
    step_m=10.0,
)

GRID_CELL_M = 10.0  # Sentinel-2's color bands are 10 m
GRID_HALF_M = 9600.0  # the grid runs this far each way from MOUNTAIN_CENTER
EARTH_RADIUS_M = 6_371_000.0
REFRACTION = 0.87  # standard atmospheric refraction, as in msh-skyline.py
METERS_PER_DEGREE = 111_320.0

# --- Telling clear ground from cloud ----------------------------------------


class SceneClass(IntEnum):
    """Sentinel-2 L2A scene classification values the composite uses."""

    DARK_AREA = 2
    VEGETATION = 4
    NOT_VEGETATED = 5
    WATER = 6
    SNOW = 11


CLEAR_CLASSES = (
    SceneClass.DARK_AREA,
    SceneClass.VEGETATION,
    SceneClass.NOT_VEGETATED,
    SceneClass.WATER,
    SceneClass.SNOW,
)
SNOW_INDEX_MIN = 0.4  # a "snow" pixel with a lower snow index is cloud
CLOUD_PROBABILITY_MAX = 30  # percent, from the L2A cloud probability layer
REFLECTANCE_SCALE = 0.0001  # L2A digital number to surface reflectance
REFLECTANCE_OFFSET = -0.1  # so a digital number of 0 (no data) sits here
TONE_WHITE = 1.15  # reflectance shown as full white; fresh snow is near 0.9 to 1.0
TONE_GAMMA = 2.0  # lifts dark forest without flattening the snow
NO_DATA_GRAY = (150, 150, 160)  # ground with no clear pass in DAYS_BACK days

# Publish only when at least this share of the ground in view had a clear
# pass; otherwise the live image stays.
MIN_SEEN_CLEAR_SHARE = 0.5

# --- What the step writes ---------------------------------------------------

SATELLITE_IMAGE_FILE = "satellite.webp"
SATELLITE_FILE = "satellite.json"


@dataclass(frozen=True)
class MapImage:
    """One width of the top-down photo for the 3D view (plan 03)."""

    file: str
    cells_per_px: int  # grid cells averaged into each pixel, across and down


# The top-down photo: the composite's colors on the grid, cut to MSH_SCENE.radius_m
# around MOUNTAIN_CENTER and clear outside it. The grid's own size (never
# enlarged), and half that for phones. The page names them in src/lib/settings.ts.
SATELLITE_MAP_IMAGES = (
    MapImage(file="satellite-map-1920.webp", cells_per_px=1),
    MapImage(file="satellite-map-960.webp", cells_per_px=2),
)
WEBP_QUALITY = 85
SHARE_DECIMALS = 3


class SatelliteField(StrEnum):
    MADE_UTC = "made_utc"
    IMAGE = "image"
    WIDTH = "width"
    HEIGHT = "height"
    DAYS_BACK = "days_back"
    PASSES = "passes"
    DATE = "date"
    SHARE = "share"
    NEVER_CLEAR_SHARE = "never_clear_share"
    MAPS = "maps"  # each top-down photo: its IMAGE, WIDTH and HEIGHT
