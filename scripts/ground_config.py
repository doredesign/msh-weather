"""What the ground step reads from a mountain's config, and the "ground" block it writes.

It reads the raw JSON rather than through the pipeline's reader, because a
draft (with {"draft": ...} placeholders the reader refuses) must work too. The
field names are the pipeline's (Key in pipeline/src/pipeline/mountain_fields.py),
their one home.
"""

from dataclasses import dataclass

import pipeline_on_path  # noqa: F401  (before the pipeline import below)
from pipeline.mountain_fields import Key

SUMMIT_KEY = "summit"  # the summit's point key and level id in every config
DRAFT_KEY = "draft"  # the key of a {"draft": "..."} placeholder, which the reader refuses


@dataclass(frozen=True)
class GroundBlock:
    """The config's "ground": center (lat, lon), grid and radius in meters, and the header view."""

    center: tuple[float, float]
    grid_half_m: float
    radius_m: float
    viewpoint: tuple[float, float]
    eye_m: float
    half_width_deg: float


@dataclass(frozen=True)
class MountainPlaces:
    summit: tuple[float, float]
    summit_ft: int
    points: dict[str, tuple[float, float]]  # every point by key
    levels: dict[str, str]  # level id -> its point's key, in the config's order
    bases: dict[str, tuple[float, float]]  # every level's point but the summit's
    main_base: tuple[float, float]  # the first sno-park's point, else the first base


def is_draft(value: object) -> bool:
    if isinstance(value, dict):
        return set(value) == {DRAFT_KEY} or any(is_draft(item) for item in value.values())
    if isinstance(value, list):
        return any(is_draft(item) for item in value)
    return False


def places_from_config(config: dict) -> MountainPlaces:
    summit = config[Key.SUMMIT]
    points = {p[Key.KEY]: (p[Key.LAT], p[Key.LON]) for p in config[Key.POINTS]}
    levels = {level[Key.ID]: level[Key.POINT] for level in config[Key.LEVELS]}
    bases = {key: points[key] for key in dict.fromkeys(levels.values()) if key != SUMMIT_KEY}
    if not bases:
        raise ValueError("the config's levels name no base: the ground step needs one for the radius and the view")
    parks = [park for park in config.get(Key.PARKS, []) if isinstance(park, dict) and Key.POINT in park]
    main = points[parks[0][Key.POINT]] if parks else next(iter(bases.values()))
    return MountainPlaces((summit[Key.LAT], summit[Key.LON]), summit[Key.ELEV_FT], points, levels, bases, main)


def ground_from_config(config: dict) -> GroundBlock | None:
    """The config's ground block, or None when it has none or it is still a draft."""
    ground = config.get(Key.GROUND)
    if not isinstance(ground, dict) or is_draft(ground):
        return None
    view = ground[Key.VIEW]
    return GroundBlock(
        center=(ground[Key.CENTER][Key.LAT], ground[Key.CENTER][Key.LON]),
        grid_half_m=ground[Key.GRID_HALF_M],
        radius_m=ground[Key.RADIUS_M],
        viewpoint=(view[Key.VIEWPOINT][Key.LAT], view[Key.VIEWPOINT][Key.LON]),
        eye_m=view[Key.EYE_M],
        half_width_deg=view[Key.HALF_WIDTH_DEG],
    )


def whole(value: float) -> float | int:
    """JSON writes 9000 for a whole number of meters, as the configs have it."""
    return int(value) if float(value).is_integer() else value


def ground_json(block: GroundBlock) -> dict:
    return {
        Key.CENTER: {Key.LAT: block.center[0], Key.LON: block.center[1]},
        Key.GRID_HALF_M: whole(block.grid_half_m),
        Key.RADIUS_M: whole(block.radius_m),
        Key.VIEW: {
            Key.VIEWPOINT: {Key.LAT: block.viewpoint[0], Key.LON: block.viewpoint[1]},
            Key.EYE_M: whole(block.eye_m),
            Key.HALF_WIDTH_DEG: whole(block.half_width_deg),
        },
    }
