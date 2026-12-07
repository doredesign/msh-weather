"""update.py on the recorded run, with a base measured at a station or shown from the
nearest one (plan 08, stage D; ADR-0018, Q-0015)."""

import importlib.util
import json
import sys
import types
from pathlib import Path
from typing import TYPE_CHECKING, cast

import pytest

from pipeline import update, update_fetch
from pipeline.mountain_read import config_path

if TYPE_CHECKING:
    import datetime as dt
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
fake_network = cast("Callable[..., Callable[..., str]]", _golden["fake_network"])
frozen = cast("Callable[[dt.datetime], Callable[[], dt.datetime]]", _golden["frozen"])
golden_bytes = cast("Callable[[str], bytes]", _golden["golden_bytes"])
UPDATE_NOW = cast("dt.datetime", _golden["UPDATE_NOW"])
NOTES = cast("Path", _golden["NOTES"])

LONE_BUTTE = "lonebutte"
STATION = "sm"  # Spencer Meadow, one of Lone Butte's stations


def run_update(tmp_path: Path, monkeypatch: pytest.MonkeyPatch, snow: Json) -> Json:
    """data.json from the recorded run, with Lone Butte's snow replaced."""
    config = cast("Json", json.loads(config_path("mt-st-helens").read_text(encoding="utf-8")))
    parks = cast("list[Json]", config["parks"])
    next(park for park in parks if park["key"] == LONE_BUTTE)["snow"] = snow
    config_file = tmp_path / "mt-st-helens.json"
    _ = config_file.write_text(json.dumps(config), encoding="utf-8")

    def config_for(_mountain_id: str) -> Path:
        return config_file

    monkeypatch.setattr(update, "config_path", config_for)
    monkeypatch.setattr(update_fetch, "get", fake_network("update-responses.json.gz", as_text=True))
    forecast_json = tmp_path / "forecast.json"
    _ = forecast_json.write_bytes(golden_bytes("forecast.json"))
    out = tmp_path / "data.json"
    argv = ["msh-update", "--out", str(out), "--notes", str(NOTES / "notes.json")]
    monkeypatch.setattr(sys, "argv", [*argv, "--forecast", str(forecast_json)])
    update.main(frozen(UPDATE_NOW))
    return cast("Json", json.loads(out.read_text(encoding="utf-8")))


def parks_of(data: Json) -> dict[str, Json]:
    return cast("dict[str, Json]", data["parks"])


def golden_parks() -> dict[str, Json]:
    return parks_of(cast("Json", json.loads(golden_bytes("data.json"))))


def test_a_base_measured_at_a_station_shows_the_station_s_reading(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    data = run_update(tmp_path, monkeypatch, {"kind": "measured", "station": STATION})
    station = cast("dict[str, Json]", data["stations"])[STATION]
    lone_butte = parks_of(data)[LONE_BUTTE]
    assert lone_butte["now"] == cast("Json", station["latest"])["depth"]
    assert (lone_butte["method"], lone_butte["err"]) == ("Spencer Meadow", None)
    assert lone_butte["series"] == station["series"]
    assert lone_butte["snow"] == {"kind": "measured", "station": STATION}
    assert parks_of(data)["marble"] == golden_parks()["marble"]


def test_a_base_shown_from_the_nearest_station_has_no_number_of_its_own(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    data = run_update(tmp_path, monkeypatch, {"kind": "nearest_station", "station": STATION})
    lone_butte = parks_of(data)[LONE_BUTTE]
    assert (lone_butte["now"], lone_butte["err"], lone_butte["method"]) == (None, None, None)
    assert lone_butte["verdict"] == "unknown"
    assert (lone_butte["series"], lone_butte["projection"]) == ([], [])
    assert lone_butte["snow"] == {"kind": "nearest_station", "station": STATION}
    assert STATION in cast("Json", data["stations"])
