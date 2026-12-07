"""Find the Sentinel-2 passes over the mountain in the last DAYS_BACK days.

One GET to the Earth Search STAC catalog, narrowed to the layers the
composite reads. Newest pass first.
"""

import datetime as dt
import math
import urllib.parse
from dataclasses import dataclass

from pipeline.json_shape import ShapeError, as_list, as_object, as_str, field, parse_json
from pipeline.mountain import Ground
from pipeline.satellite_settings import (
    DAYS_BACK,
    METERS_PER_DEGREE,
    SEARCH_LIMIT,
    SENTINEL_COLLECTION,
    STAC_SEARCH_URL,
    Asset,
    StacField,
)

WHERE = "Earth Search"


@dataclass(frozen=True)
class Pass:
    """One satellite pass: its id, the day it was taken, and each layer's address."""

    id: str
    day: dt.date
    hrefs: dict[Asset, str]


def search_url(ground: Ground, today: dt.date) -> str:
    # A box a little wider than the grid around the grid's center, so its
    # corners are always inside.
    center = ground.center
    half_lat = ground.grid_half_m / METERS_PER_DEGREE * 1.1
    half_lon = half_lat / math.cos(math.radians(center.lat))
    bbox = (
        center.lon - half_lon,
        center.lat - half_lat,
        center.lon + half_lon,
        center.lat + half_lat,
    )
    start = today - dt.timedelta(days=DAYS_BACK)
    query = {
        "collections": SENTINEL_COLLECTION,
        "bbox": ",".join(f"{value:.4f}" for value in bbox),
        "datetime": f"{start.isoformat()}T00:00:00Z/{today.isoformat()}T23:59:59Z",
        "limit": str(SEARCH_LIMIT),
    }
    return f"{STAC_SEARCH_URL}?{urllib.parse.urlencode(query)}"


def parse_pass(value: object, index: int) -> Pass:
    where = f"{WHERE} feature {index}"
    item = as_object(value, where)
    pass_id = as_str(field(item, StacField.ID, where), where)
    where = f"{WHERE} {pass_id}"
    properties = as_object(field(item, StacField.PROPERTIES, where), where)
    taken = as_str(field(properties, StacField.DATETIME, where), where)
    try:
        day = dt.date.fromisoformat(taken[:10])
    except ValueError as error:
        raise ShapeError(f"{where}: datetime {taken!r} is not a date") from error
    assets = as_object(field(item, StacField.ASSETS, where), where)
    hrefs = {
        asset: as_str(
            field(as_object(field(assets, asset, where), where), StacField.HREF, where),
            f"{where} {asset}",
        )
        for asset in Asset
    }
    return Pass(id=pass_id, day=day, hrefs=hrefs)


def parse_passes(body: bytes) -> list[Pass]:
    found = as_object(parse_json(body, WHERE), WHERE)
    features = as_list(field(found, StacField.FEATURES, WHERE), WHERE)
    matched = field(found, StacField.MATCHED, WHERE)
    if matched != len(features):
        counted = f"{matched} passes matched but {len(features)} came back"
        raise ShapeError(f"{WHERE}: {counted}; raise SEARCH_LIMIT ({SEARCH_LIMIT})")
    passes = [parse_pass(value, index) for index, value in enumerate(features)]
    return sorted(passes, key=lambda found_pass: (found_pass.day, found_pass.id), reverse=True)
