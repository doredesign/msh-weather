import datetime as dt
import math
import urllib.parse
from collections.abc import Callable
from pathlib import Path
from typing import cast

import numpy as np
import pytest
from numpy.typing import NDArray

from pipeline.json_shape import as_list, as_object, read_json
from pipeline.mountain import LatLon
from pipeline.mountain_read import config_path, read_mountain
from pipeline.satellite import Sources, grid_frame, main, make_view, run, scene_for
from pipeline.satellite_files import Sampling
from pipeline.satellite_render import Floats, GridFrame
from pipeline.satellite_search import parse_passes
from pipeline.satellite_settings import (
    METERS_PER_DEGREE,
    SATELLITE_FILE,
    SATELLITE_IMAGE_FILE,
    SATELLITE_MAP_IMAGES,
    STAC_SEARCH_URL,
    Asset,
    Scene,
    SceneClass,
)
from pipeline.web import SourceError

FIXTURE = Path(__file__).parent / "fixtures" / "stac_search.json"
ST_HELENS = read_mountain(config_path("mt-st-helens"))
MSH_SCENE = scene_for(ST_HELENS)
MOUNTAIN_CENTER = ST_HELENS.ground.center
NOW = dt.datetime(2026, 12, 3, 22, 0, tzinfo=dt.UTC)
NEWEST = "S2C_10TES_20261202_0_L2A"
OLDER = "S2B_10TES_20261117_1_L2A"
CLOUDY = "S2A_10TES_20261117_0_L2A"
CLOUD_CLASS = 9
SUMMIT_X, SUMMIT_Y = 562_164.0, 5_115_607.0
COS_LAT = math.cos(math.radians(MSH_SCENE.summit.lat))

# Which pass and layer each address in the fixture is.
LAYERS = {
    href: (found.id, asset)
    for found in parse_passes(FIXTURE.read_bytes())
    for asset, href in found.hrefs.items()
}


def to_grid(lon: Floats, lat: Floats) -> tuple[Floats, Floats]:
    """Close enough to UTM near the summit for a test."""
    east = (lon - MSH_SCENE.summit.lon) * METERS_PER_DEGREE * COS_LAT
    north = (lat - MSH_SCENE.summit.lat) * METERS_PER_DEGREE
    return SUMMIT_X + east, SUMMIT_Y + north


def fetch(url: str) -> bytes:
    if url.startswith(STAC_SEARCH_URL):
        return FIXTURE.read_bytes()
    raise AssertionError(f"unexpected fetch {url}")


def cone(frame: GridFrame) -> NDArray[np.float32]:
    centers = (np.arange(frame.size) + 0.5) * frame.cell_m - frame.size * frame.cell_m / 2
    x, y = np.meshgrid(centers, -centers)
    return (2550.0 - 0.25 * np.hypot(x, y)).astype(np.float32)


def read_layer(href: str, frame: GridFrame, sampling: Sampling) -> NDArray[np.int32]:
    """The newest pass is cloudy on the west half, one older pass is clear, one is all cloud."""
    pass_id, asset = LAYERS[href]
    shape = (frame.size, frame.size)
    if asset == Asset.SCENE:
        assert sampling == Sampling.NEAREST
        scene = np.full(shape, SceneClass.SNOW, dtype=np.int32)
        if pass_id == CLOUDY:
            scene[:] = CLOUD_CLASS
        if pass_id == NEWEST:
            scene[:, : frame.size // 2] = CLOUD_CLASS
        return scene
    if asset == Asset.CLOUD:
        return np.zeros(shape, dtype=np.int32)
    return np.full(shape, 1500 if asset == Asset.SWIR16 else 9000, dtype=np.int32)


def sources(
    reader: Callable[[str, GridFrame, Sampling], NDArray[np.int32]] = read_layer,
) -> Sources:
    return Sources(fetch=fetch, read_layer=reader, load_elevation=cone, to_grid=to_grid)


def test_the_view_and_its_age_shares_are_written(tmp_path: Path) -> None:
    assert run(tmp_path, sources(), NOW, ST_HELENS) == 0
    summary = as_object(read_json(tmp_path / SATELLITE_FILE), SATELLITE_FILE)
    passes = [as_object(entry, "pass") for entry in as_list(summary["passes"], "passes")]
    assert summary["made_utc"] == "2026-12-03T22:00+00:00"
    assert summary["image"] == SATELLITE_IMAGE_FILE
    assert summary["days_back"] == 30
    assert summary["never_clear_share"] == 0.0
    assert [entry["date"] for entry in passes] == ["2026-12-02", "2026-11-17"]
    shares = [entry["share"] for entry in passes]
    assert all(isinstance(share, float) for share in shares)
    assert abs(sum(cast("list[float]", shares)) - 1.0) < 0.002
    assert summary["width"] == MSH_SCENE.width_px
    assert (tmp_path / SATELLITE_IMAGE_FILE).read_bytes()[8:12] == b"WEBP"


def test_the_top_down_photos_are_written_and_listed(tmp_path: Path) -> None:
    # Plan 03: the 3D view lays the composite on the terrain, at the grid's
    # own width and at half of it for phones.
    assert run(tmp_path, sources(), NOW, ST_HELENS) == 0
    summary = as_object(read_json(tmp_path / SATELLITE_FILE), SATELLITE_FILE)
    maps = [as_object(entry, "map") for entry in as_list(summary["maps"], "maps")]
    assert [entry["image"] for entry in maps] == [image.file for image in SATELLITE_MAP_IMAGES]
    assert [entry["width"] for entry in maps] == [1920, 960]
    assert [entry["height"] for entry in maps] == [1920, 960]
    kinds = [(tmp_path / image.file).read_bytes()[8:12] for image in SATELLITE_MAP_IMAGES]
    assert kinds == [b"WEBP"] * len(SATELLITE_MAP_IMAGES)


def test_too_little_clear_ground_keeps_the_live_image(tmp_path: Path) -> None:
    def all_cloud(href: str, frame: GridFrame, sampling: Sampling) -> NDArray[np.int32]:
        layer = read_layer(href, frame, sampling)
        return np.full_like(layer, CLOUD_CLASS) if LAYERS[href][1] == Asset.SCENE else layer

    out = tmp_path / "out"
    assert run(out, sources(all_cloud), NOW, ST_HELENS) == 1
    assert not out.exists()


def test_a_failed_fetch_writes_nothing(tmp_path: Path) -> None:
    def offline(url: str) -> bytes:
        raise SourceError(f"Fetching {url}: offline")

    failing = Sources(fetch=offline, read_layer=read_layer, load_elevation=cone, to_grid=to_grid)
    assert run(tmp_path, failing, NOW, ST_HELENS) == 1
    assert list(tmp_path.iterdir()) == []


def center_xy() -> tuple[float, float]:
    x, y = to_grid(np.array([MOUNTAIN_CENTER.lon]), np.array([MOUNTAIN_CENTER.lat]))
    return float(x.take(0)), float(y.take(0))


def test_the_grid_is_centered_on_the_mountain_center() -> None:
    # Plan 03: the 3D view circles the mountain's center, so the grid (and the
    # top-down photo cut from it) is centered there, not on the summit point.
    frame = grid_frame(to_grid, ST_HELENS.ground)
    west, south, east, north = frame.bounds()
    center_x, center_y = center_xy()
    assert frame.size == 1920
    assert (west + east) / 2 == pytest.approx(center_x)
    assert (south + north) / 2 == pytest.approx(center_y)


def test_the_pass_search_is_centered_on_the_grid() -> None:
    asked: list[str] = []

    def recording(url: str) -> bytes:
        asked.append(url)
        return fetch(url)

    recorded = Sources(fetch=recording, read_layer=read_layer, load_elevation=cone, to_grid=to_grid)
    _ = make_view(recorded, NOW, ST_HELENS)
    search = next(url for url in asked if url.startswith(STAC_SEARCH_URL))
    query = urllib.parse.parse_qs(urllib.parse.urlparse(search).query)
    west, south, east, north = (float(value) for value in query["bbox"][0].split(","))
    assert (west + east) / 2 == pytest.approx(MOUNTAIN_CENTER.lon, abs=1e-4)
    assert (south + north) / 2 == pytest.approx(MOUNTAIN_CENTER.lat, abs=1e-4)


def test_main_needs_an_output_folder() -> None:
    with pytest.raises(SystemExit):
        _ = main([])


def test_main_needs_the_kept_elevation_folder(tmp_path: Path) -> None:
    """The elevation lives in the R2 bucket, not the repo (plan 08, B2): the run is told where."""
    with pytest.raises(SystemExit):
        _ = main(["--out", str(tmp_path)])


def test_the_refresh_never_asks_usgs_for_the_elevation(tmp_path: Path) -> None:
    # Peter, 2026-12-04: the mountain's ground does not change, so it is fetched
    # once (scripts/mountain-setup.py) and kept, not fetched every refresh, where a
    # busy USGS answer (504, run 47410262436) cost the whole satellite view.
    asked: list[str] = []

    def recording(url: str) -> bytes:
        asked.append(url)
        return fetch(url)

    recorded = Sources(fetch=recording, read_layer=read_layer, load_elevation=cone, to_grid=to_grid)
    assert run(tmp_path, recorded, NOW, ST_HELENS) == 0
    assert [url for url in asked if "3DEPElevation" in url] == []


# Plan 08 moved the view and the grid from satellite_settings.py into the
# mountain's config. These are the settings as they stood before the move.
def test_st_helens_view_is_the_one_the_settings_had() -> None:
    assert (
        Scene(
            summit=LatLon(46.1912, -122.1944),
            center=LatLon(46.196817, -122.188954),
            viewpoint=LatLon(46.000, -122.1218),
            eye_m=1000.0,
            radius_m=9000.0,
            half_width_deg=16.0,
            width_px=1600,
            sky_rows=8,
            step_m=10.0,
        )
        == MSH_SCENE
    )
    assert ST_HELENS.ground.grid_half_m == 9600.0
