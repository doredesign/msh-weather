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

Plan 09 added two fields to each sno-park in data.json (`basis` and
`reported_depths`), written last. With no reported depth usable, dropping them
gives the golden's exact bytes; with one, the shown number, verdict and
projection follow it while the formula's history stays.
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
from pipeline.report_settings import (
    BasisField,
    BasisStationField,
    ParkDataField,
    ReportStatus,
    Way,
)
from pipeline.settings import PARK_LONE_BUTTE, PARK_MARBLE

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


ACCESS_FIELD = "access"
ERRORS_FIELD = "errors"
ACCESS_ERROR_SUFFIX = "_access"
UNAVAILABLE = "HTTP Error 503: Service Unavailable"


# The bug this holds: when the Forest Service's Bivouac page could not be
# fetched, forecast.json was written with no access field at all, and the page,
# which requires one, failed to load for everyone (plan 11, stage D).
def test_forecast_json_keeps_its_access_field_when_the_bivouac_page_cannot_be_fetched(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, st_helens: Mountain
) -> None:
    recorded = fake_network("forecast-responses.json.gz", as_text=False)
    access = st_helens.access
    assert access is not None

    def get(url: str, rng: tuple[int, int] | None = None, **options: float) -> bytes | str:
        if url == access.url:
            raise OSError(UNAVAILABLE)
        return recorded(url, rng, **options)

    monkeypatch.setattr(forecast, "get", get)
    run_forecast_finish(tmp_path, st_helens)
    written = cast("Json", json.loads((tmp_path / "forecast.json").read_text(encoding="utf-8")))
    assert written[ACCESS_FIELD] == {}
    assert written[ERRORS_FIELD] == {f"{access.key}{ACCESS_ERROR_SUFFIX}": UNAVAILABLE}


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


def run_update(folder: Path, monkeypatch: pytest.MonkeyPatch, reports: Json) -> Json:
    """update.py on the recorded run, with this reported depths log; returns data.json."""
    monkeypatch.setattr(update, "get", fake_network("update-responses.json.gz", as_text=True))
    out = folder / "data.json"
    forecast_json = folder / "forecast.json"
    reports_json = folder / "reported_depths.json"
    _ = forecast_json.write_bytes(golden_bytes("forecast.json"))
    _ = reports_json.write_text(json.dumps(reports), encoding="utf-8")
    argv = [
        "msh-update",
        "--out",
        str(out),
        "--notes",
        str(NOTES / "notes.json"),
        "--forecast",
        str(forecast_json),
        "--reports",
        str(reports_json),
    ]
    monkeypatch.setattr(sys, "argv", argv)
    assert update.main(frozen(UPDATE_NOW)) == 0
    return cast("Json", json.loads(out.read_bytes()))


def parks_of(data: Json) -> dict[str, Json]:
    return cast("dict[str, Json]", data["parks"])


def without_plan_09_fields(data: Json) -> bytes:
    """data.json as update.py wrote it before plan 09, from the same dict."""
    for park in parks_of(data).values():
        del park[ParkDataField.BASIS]
        del park[ParkDataField.REPORTED_DEPTHS]
    return json.dumps(data, separators=(",", ":")).encode()


def test_data_json_is_unchanged_without_a_usable_report(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    data = run_update(tmp_path, monkeypatch, {"reports": []})
    marble = parks_of(data)[PARK_MARBLE]
    assert marble[ParkDataField.BASIS] == {
        BasisField.WAY: Way.FORMULA,
        BasisField.FORMULA_IN: 1.7,
        BasisField.REPORTS: [],
        BasisField.STATIONS: [
            {
                BasisStationField.KEY: "jl",
                BasisStationField.NAME: "June Lake",
                BasisStationField.DEPTH_IN: 1.0,
                BasisStationField.TIME_UTC: "2026-12-05 00:00Z",
            },
            {
                BasisStationField.KEY: "pc",
                BasisStationField.NAME: "Pepper Creek",
                BasisStationField.DEPTH_IN: 1.0,
                BasisStationField.TIME_UTC: "2026-12-04 23:00Z",
            },
        ],
    }
    assert marble[ParkDataField.REPORTED_DEPTHS] == []
    assert without_plan_09_fields(data) == golden_bytes("data.json")


# A Forest Service report two days before the recorded run, at Marble Mountain only.
MARBLE_REPORT = {
    "source": "forest_service",
    "park": PARK_MARBLE,
    "date": "2026-12-03",
    "depth_in": 4.0,
    "phrase": 'about 4" of snow at Marble Mountain',
    "url": "https://www.fs.usda.gov/r06/giffordpinchot/recreation/sno-park-marble-mountain",
    "seen_utc": "2026-12-03T22:00:00Z",
}


def test_a_usable_report_carried_forward_is_the_number_shown(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    data = run_update(tmp_path, monkeypatch, {"reports": [MARBLE_REPORT]})
    marble = parks_of(data)[PARK_MARBLE]
    basis = cast("Json", marble[ParkDataField.BASIS])
    reports = cast("list[Json]", basis[BasisField.REPORTS])
    # The formula said 1.7 on Dec 3 and 1.7 now, so the report stands as it is.
    assert basis[BasisField.WAY] == Way.REPORT
    assert reports[0]["status"] == ReportStatus.USED
    assert reports[0]["formula_then_in"] == 1.7
    assert marble["now"] == 4.0
    assert marble["verdict"] == "thin"
    # The first day's melt (0.25 in a degree over 32, mean 37.4 F) comes off 4.0.
    assert cast("list[list[object]]", marble["projection"])[0] == ["2026-12-04", 2.7]
    assert marble[ParkDataField.REPORTED_DEPTHS] == [
        {"source": "forest_service", "date": "2026-12-03", "depth_in": 4.0}
    ]
    assert cast("list[object]", marble["series"])[-1] == ["2026-12-04", 1.7]
    lone_butte = parks_of(data)[PARK_LONE_BUTTE]
    assert cast("Json", lone_butte[ParkDataField.BASIS])[BasisField.WAY] == Way.FORMULA
