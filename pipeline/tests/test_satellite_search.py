import datetime as dt
import json
import urllib.parse
from pathlib import Path

import pytest

from pipeline.json_shape import JsonObject, ShapeError, as_object, read_json
from pipeline.mountain_read import config_path, read_mountain
from pipeline.satellite_search import parse_passes, search_url
from pipeline.satellite_settings import STAC_SEARCH_URL, Asset

FIXTURE = Path(__file__).parent / "fixtures" / "stac_search.json"
GROUND = read_mountain(config_path("mt-st-helens")).ground
MOUNTAIN_CENTER = GROUND.center


def fixture() -> JsonObject:
    return as_object(read_json(FIXTURE), str(FIXTURE))


def test_passes_come_back_newest_first_with_every_layer() -> None:
    passes = parse_passes(FIXTURE.read_bytes())
    assert [found.id for found in passes] == [
        "S2C_10TES_20261202_0_L2A",
        "S2B_10TES_20261117_1_L2A",
        "S2A_10TES_20261117_0_L2A",
    ]
    assert passes[0].day == dt.date(2026, 12, 2)
    assert set(passes[0].hrefs) == set(Asset)
    assert passes[0].hrefs[Asset.SCENE].endswith("/SCL.tif")


def test_fewer_passes_than_matched_fails_loudly() -> None:
    body = fixture()
    body["numberMatched"] = 120
    with pytest.raises(ShapeError, match="120 passes matched but 3 came back"):
        _ = parse_passes(json.dumps(body).encode())


def test_a_pass_missing_a_layer_fails_naming_it() -> None:
    body = fixture()
    features: list[dict[str, dict[str, object]]] = body["features"]  # pyright: ignore[reportAssignmentType]
    del features[0]["assets"]["swir16"]
    with pytest.raises(ShapeError, match="S2C_10TES_20261202_0_L2A: missing swir16"):
        _ = parse_passes(json.dumps(body).encode())


def test_a_pass_with_a_bad_date_fails_naming_it() -> None:
    body = fixture()
    features: list[dict[str, dict[str, object]]] = body["features"]  # pyright: ignore[reportAssignmentType]
    features[0]["properties"]["datetime"] = "yesterday"
    with pytest.raises(ShapeError, match="'yesterday' is not a date"):
        _ = parse_passes(json.dumps(body).encode())


def test_the_search_covers_the_last_thirty_days_around_the_center() -> None:
    url = search_url(GROUND, dt.date(2026, 12, 3))
    assert url.startswith(STAC_SEARCH_URL + "?")
    query = urllib.parse.parse_qs(urllib.parse.urlparse(url).query)
    assert query["collections"] == ["sentinel-2-l2a"]
    assert query["datetime"] == ["2026-11-03T00:00:00Z/2026-12-03T23:59:59Z"]
    west, south, east, north = (float(value) for value in query["bbox"][0].split(","))
    assert west < MOUNTAIN_CENTER.lon < east
    assert south < MOUNTAIN_CENTER.lat < north
