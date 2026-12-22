"""msh-check on a run that made no estimate because NRCS was down (ADR-0033)."""

import gzip
import json
from pathlib import Path
from typing import cast

import pytest

from pipeline.check import main

GOLDEN = Path(__file__).parent / "fixtures" / "golden"
DATA_JSON_WARNING = "this run made no estimate"

type Json = dict[str, object]


def write_run(folder: Path, forecast: Json) -> list[str]:
    """A run's folder with a forecast and no data.json; returns msh-check's arguments."""
    _ = (folder / "forecast.json").write_text(json.dumps(forecast), encoding="utf-8")
    log = folder / "forecast_log.json"
    _ = log.write_text(json.dumps({"forecasts": {}}), encoding="utf-8")
    return [str(folder), "--log", str(log), "--previous-log", str(log)]


def golden_forecast() -> Json:
    return cast("Json", json.loads(gzip.decompress((GOLDEN / "forecast.json.gz").read_bytes())))


def test_the_rest_of_the_run_passes(tmp_path: Path, caplog: pytest.LogCaptureFixture) -> None:
    assert main(write_run(tmp_path, golden_forecast())) == 0
    assert DATA_JSON_WARNING in caplog.text


def test_the_forecast_is_still_checked(tmp_path: Path, caplog: pytest.LogCaptureFixture) -> None:
    forecast = golden_forecast()
    cast("dict[str, Json]", forecast["parks"])["marble"]["days"] = []
    assert main(write_run(tmp_path, forecast)) == 1
    assert "forecast.json: parks.marble.days is empty" in caplog.text
