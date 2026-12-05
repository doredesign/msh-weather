"""Golden-output tests: forecast.py and update.py pinned byte for byte (plan 08, stage B).

The fixtures in tests/fixtures/golden/ are one real refresh, recorded on
2026-12-05 at about 00:20 UTC (every response each script fetched, and the
models' point data after download), replayed through the scripts as they
stood before plan 08, with ADR-0021's chosen NWS grid cells patched in and
the clock frozen. The goldens are what those
scripts wrote, gzipped so that no formatter (the commit hook runs Prettier
on every .json) can change a byte of them. Any change to either script
must leave every byte the same, unless a plan says the numbers change and
the goldens are made again.
"""

import base64
import datetime as dt
import gzip
import json
import os
import subprocess
import sys
import types
from collections.abc import Callable
from pathlib import Path
from typing import cast
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit

import pytest

from pipeline import forecast, update
from pipeline.mountain import Mountain
from pipeline.mountain_read import config_path, read_mountain

GOLDEN = Path(__file__).parent / "fixtures" / "golden"
NOTES = Path(__file__).parent / "fixtures" / "state"
FORECAST_NOW = dt.datetime(2026, 12, 5, 0, 20, 36, tzinfo=dt.UTC)
UPDATE_NOW = dt.datetime(2026, 12, 5, 0, 20, 41, tzinfo=dt.UTC)
# The fetchers are pinned on a few forecast hours, to keep the fixtures small.
GFS_HOURS = (0, 3, 6, 9, 12)
HRRR_HOURS = (0, 3, 6)
ECMWF_STEPS = (6,)
TRIPLETS_PARAM = "stationTriplets"

type Json = dict[str, object]


def read_gz(name: str) -> object:
    with gzip.open(GOLDEN / name, "rt", encoding="utf-8") as file:
        return cast("object", json.load(file))


def golden_bytes(name: str) -> bytes:
    """A golden output exactly as the script wrote it."""
    return gzip.decompress((GOLDEN / f"{name}.gz").read_bytes())


def revive(value: object) -> object:
    """Undo the fixture's encoding of datetimes ($dt) and tuples ($t)."""
    if isinstance(value, dict):
        tagged = cast("Json", value)
        if "$dt" in tagged:
            return dt.datetime.fromisoformat(cast("str", tagged["$dt"]))
        if "$t" in tagged:
            return tuple(revive(item) for item in cast("list[object]", tagged["$t"]))
        return {key: revive(item) for key, item in tagged.items()}
    if isinstance(value, list):
        return [revive(item) for item in cast("list[object]", value)]
    return value


def request_key(url: str, byte_range: tuple[int, int] | None) -> str:
    """The recorded request, with SNOTEL station lists in a fixed order."""
    parts = urlsplit(url)
    query = [
        (name, ",".join(sorted(value.split(","))) if name == TRIPLETS_PARAM else value)
        for name, value in parse_qsl(parts.query, keep_blank_values=True)
    ]
    plain = urlunsplit(parts._replace(query=urlencode(query)))
    return f"{plain}|{byte_range[0]}-{byte_range[1]}" if byte_range else plain


def fake_network(name: str, *, as_text: bool) -> Callable[..., bytes | str]:
    """A get() that answers only what the recorded run fetched, and fails loudly otherwise."""
    bodies = {
        key: base64.b64decode(body) for key, body in cast("dict[str, str]", read_gz(name)).items()
    }

    def get(url: str, rng: tuple[int, int] | None = None, **_options: float) -> bytes | str:
        key = request_key(url, rng)
        if key not in bodies:
            raise AssertionError(f"the recorded run never fetched {key}")
        return bodies[key].decode("utf-8", "replace") if as_text else bodies[key]

    return get


def frozen(now: dt.datetime) -> Callable[[], dt.datetime]:
    return lambda: now


@pytest.fixture
def st_helens() -> Mountain:
    return read_mountain(config_path("mt-st-helens"))


def run_forecast_finish(out: Path, mountain: Mountain) -> None:
    recorded = cast("Json", revive(read_gz("forecast-raw.json.gz")))
    paths = types.SimpleNamespace(
        out=str(out / "forecast.json"),
        log=str(out / "forecast_log.json"),
        notes=str(NOTES / "forecasters.json"),
    )
    forecast.finish(
        paths,
        mountain,
        recorded["runs"],
        recorded["raw"],
        recorded["nws_meta"],
        recorded["errors"],
        frozen(FORECAST_NOW),
    )


def replay_finish(folder: str) -> None:
    """The finish step on the recorded run, from a fresh process (the hash seed test)."""
    with pytest.MonkeyPatch.context() as patch:
        patch.setattr(forecast, "get", fake_network("forecast-responses.json.gz", as_text=False))
        run_forecast_finish(Path(folder), read_mountain(config_path("mt-st-helens")))


def test_forecast_json_and_the_log_are_unchanged(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, st_helens: Mountain
) -> None:
    monkeypatch.setattr(forecast, "get", fake_network("forecast-responses.json.gz", as_text=False))
    run_forecast_finish(tmp_path, st_helens)
    assert (tmp_path / "forecast.json").read_bytes() == golden_bytes("forecast.json")
    assert (tmp_path / "forecast_log.json").read_bytes() == golden_bytes("forecast_log.json")


def test_the_forecast_is_the_same_whatever_the_hash_seed(tmp_path: Path) -> None:
    """Python orders a set of strings differently in each process. When models split
    evenly between two wind directions, the period's direction must not depend on it."""
    script = (
        "import sys; sys.path.insert(0, sys.argv[2]); "
        "import test_golden; test_golden.replay_finish(sys.argv[1])"
    )
    written: list[bytes] = []
    for seed in ("1", "2", "3"):
        out = tmp_path / seed
        out.mkdir()
        _ = subprocess.run(  # noqa: S603 (this interpreter, a fixed script)
            [sys.executable, "-c", script, str(out), str(Path(__file__).parent)],
            check=True,
            env={**os.environ, "PYTHONHASHSEED": seed},
        )
        written.append((out / "forecast.json").read_bytes())
    assert written[0] == written[1] == written[2]


def test_the_fetchers_read_the_same_numbers(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, st_helens: Mountain
) -> None:
    monkeypatch.setattr(forecast, "get", fake_network("forecast-responses.json.gz", as_text=False))
    monkeypatch.setattr(forecast, "GFS_HOURS", GFS_HOURS)
    monkeypatch.setattr(forecast, "HRRR_HOURS", HRRR_HOURS)
    monkeypatch.setattr(forecast, "GRIB_DIR", str(tmp_path))
    mountain = st_helens
    points = forecast.model_points(mountain)
    recorded = cast("Json", revive(read_gz("forecast-raw.json.gz")))
    runs = cast("dict[str, dt.datetime]", recorded["runs"])
    nws_raw, nws_meta = forecast.fetch_nws(points)
    fetched: Json = {
        "latest": {
            "gfs": forecast.latest_gfs(FORECAST_NOW),
            "ifs": forecast.latest_ecmwf("ifs/0p25/oper", 144, FORECAST_NOW),
            "aifs": forecast.latest_ecmwf("aifs-single/0p25/oper", 144, FORECAST_NOW),
            "hrrr": forecast.latest_hrrr(FORECAST_NOW),
        },
        "gfs": forecast.fetch_gfs(runs["gfs"], points, mountain.nomads.gfs_box),
        "hrrr": forecast.fetch_hrrr(runs["hrrr"], points, mountain.nomads.hrrr_box),
        "nws": {"raw": nws_raw, "meta": nws_meta},
        "ifs": forecast.fetch_ecmwf("ifs/0p25/oper", runs["ifs"], ECMWF_STEPS, points),
    }
    assert fetched == revive(read_gz("forecast-fetched.json.gz"))


def test_data_json_is_unchanged(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(update, "get", fake_network("update-responses.json.gz", as_text=True))
    out = tmp_path / "data.json"
    forecast_json = tmp_path / "forecast.json"
    _ = forecast_json.write_bytes(golden_bytes("forecast.json"))
    argv = [
        "msh-update",
        "--out",
        str(out),
        "--notes",
        str(NOTES / "notes.json"),
        "--forecast",
        str(forecast_json),
    ]
    monkeypatch.setattr(sys, "argv", argv)
    update.main(frozen(UPDATE_NOW))
    assert out.read_bytes() == golden_bytes("data.json")
