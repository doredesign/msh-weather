"""One model download for every live mountain (plan 08, stage D): each mountain's share
holds exactly what downloading for it alone would have."""

import copy
import datetime as dt
import importlib.util
import json
import sys
import types
from pathlib import Path
from typing import TYPE_CHECKING, cast

import pytest

from pipeline import forecast_download, forecast_fetch, forecast_gfs, forecast_hrrr, grib_read
from pipeline.mountain import Box, Mountain, Nomads
from pipeline.mountain_read import config_path, read_mountain, to_mountain
from pipeline.shared_models import (
    ModelDownload,
    ModelRows,
    covering_box,
    model_points,
    mountain_share,
    shared_point_key,
    shared_points,
)

if TYPE_CHECKING:
    from collections.abc import Callable

type Json = dict[str, object]


def _load_golden() -> types.ModuleType:
    """test_golden.py, by its path: it holds the recorded run's replay."""
    path = Path(__file__).with_name("test_golden.py")
    spec = importlib.util.spec_from_file_location("test_golden", path)
    if spec is None or spec.loader is None:
        raise ImportError(f"loading {path}")
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


_golden = _load_golden().__dict__
fake_network = cast("Callable[..., Callable[..., bytes]]", _golden["fake_network"])
frozen = cast("Callable[[dt.datetime], Callable[[], dt.datetime]]", _golden["frozen"])
FORECAST_NOW = cast("dt.datetime", _golden["FORECAST_NOW"])
GFS_HOURS = cast("tuple[int, ...]", _golden["GFS_HOURS"])
HRRR_HOURS = cast("tuple[int, ...]", _golden["HRRR_HOURS"])
ECMWF_STEPS = cast("tuple[int, ...]", _golden["ECMWF_STEPS"])

ST_HELENS = read_mountain(config_path("mt-st-helens"))
OTHER_ID = "mt-other"


def other_mountain() -> Mountain:
    """St. Helens' config moved a degree east under another id: a second mountain."""
    raw = cast("Json", json.loads(config_path("mt-st-helens").read_text(encoding="utf-8")))
    other = copy.deepcopy(raw)
    other["id"] = OTHER_ID
    for item in cast("list[Json]", other["points"]) + cast("list[Json]", other["stations"]):
        item["lon"] = cast("float", item["lon"]) + 1.0
    nomads = cast("dict[str, Json]", other["nomads"])
    for box in nomads.values():
        box["west"] = cast("float", box["west"]) + 1.0
        box["east"] = cast("float", box["east"]) + 1.0
    return to_mountain(other, OTHER_ID)


def test_every_mountain_s_points_are_keyed_by_its_id() -> None:
    other = other_mountain()
    points = shared_points([ST_HELENS, other])
    assert len(points) == len(model_points(ST_HELENS)) + len(model_points(other))
    assert points[shared_point_key("mt-st-helens", "summit")] == model_points(ST_HELENS)["summit"]
    assert points[shared_point_key(OTHER_ID, "summit")] == model_points(other)["summit"]


def test_the_box_covers_every_mountain() -> None:
    boxes = [
        Box(north=46.5, south=45.75, west=-122.5, east=-121.5),
        Box(north=45.6, south=45.1, west=-122.0, east=-121.2),
    ]
    assert covering_box(boxes) == Box(north=46.5, south=45.1, west=-122.5, east=-121.2)


def test_a_box_must_cover_something() -> None:
    with pytest.raises(ValueError, match="no boxes"):
        _ = covering_box([])


def test_a_share_holds_one_mountain_under_its_own_keys() -> None:
    runs = {"gfs": dt.datetime(2026, 12, 5, 0, tzinfo=dt.UTC)}
    raw: dict[str, ModelRows] = {
        "gfs": {
            shared_point_key("mt-st-helens", "summit"): ["helens rows"],
            shared_point_key(OTHER_ID, "summit"): ["other rows"],
        }
    }
    shared = ModelDownload(
        runs=runs,
        raw=raw,
        nws_meta={shared_point_key(OTHER_ID, "summit"): {"grid": "PQR/1,1"}},
        errors={"hrrr": "down"},
    )
    share = mountain_share(shared, OTHER_ID)
    assert share.raw == {"gfs": {"summit": ["other rows"]}}
    assert share.nws_meta == {"summit": {"grid": "PQR/1,1"}}
    assert (share.runs, share.errors) == (runs, {"hrrr": "down"})


def test_a_mountain_s_share_is_what_downloading_for_it_alone_gives(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(
        forecast_fetch, "get", fake_network("forecast-responses.json.gz", as_text=False)
    )
    monkeypatch.setattr(forecast_gfs, "GFS_HOURS", GFS_HOURS)
    monkeypatch.setattr(forecast_hrrr, "HRRR_HOURS", HRRR_HOURS)
    monkeypatch.setattr(forecast_download, "ECMWF_HOURS", ECMWF_STEPS)
    monkeypatch.setattr(forecast_download, "AIFS_HOURS", ECMWF_STEPS)
    monkeypatch.setattr(grib_read, "GRIB_DIR", str(tmp_path))
    clock = frozen(FORECAST_NOW)
    alone = forecast_download.download(model_points(ST_HELENS), ST_HELENS.nomads, clock)
    boxes = Nomads(
        gfs_box=covering_box([ST_HELENS.nomads.gfs_box]),
        hrrr_box=covering_box([ST_HELENS.nomads.hrrr_box]),
    )
    shared = forecast_download.download(shared_points([ST_HELENS]), boxes, clock)
    assert set(alone.raw) >= {"gfs", "hrrr", "ifs", "nws"}
    assert mountain_share(shared, ST_HELENS.id) == alone
