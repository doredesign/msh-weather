import datetime as dt
import json
import shutil
from dataclasses import replace
from pathlib import Path
from typing import cast

import pytest

from pipeline.check import check_folder, check_log_kept, find_problems, main
from pipeline.json_shape import read_json
from pipeline.mountain import BaseSnow, NearestStation, NoSnowNumber
from pipeline.mountain_read import config_path, read_mountain

REFERENCE = Path(__file__).parents[2] / "reference" / "artifact-2026-12-02"
REFERENCE_DAY = dt.date(2026, 12, 2)
ST_HELENS = read_mountain(config_path("mt-st-helens"))

type Json = dict[str, object]


def reference(name: str) -> Json:
    return node(read_json(REFERENCE / name))


def node(value: object, *path: str | int) -> Json:
    """The object at path, the same object (not a copy), so a test can change it."""
    current = value
    for step in path:
        if isinstance(step, int):
            current = cast("list[object]", current)[step]
        else:
            current = cast("Json", current)[step]
    if not isinstance(current, dict):
        raise TypeError(f"expected an object at {path}")
    return cast("Json", current)


def test_the_reference_output_passes_on_its_own_day() -> None:
    assert (
        find_problems(reference("data.json"), reference("forecast.json"), REFERENCE_DAY, ST_HELENS)
        == []
    )


def test_a_mountain_level_with_one_model_fails() -> None:
    forecast = reference("forecast.json")
    series = node(forecast, "mountain", "levels", 0, "series")
    series["models"] = {"gfs": node(series, "models")["gfs"]}
    problems = find_problems(reference("data.json"), forecast, REFERENCE_DAY, ST_HELENS)
    assert problems == [
        "forecast.json: mountain level summit has 1 models (['gfs']), needs at least 2"
    ]


def test_missing_marble_days_fails() -> None:
    forecast = reference("forecast.json")
    node(forecast, "parks", "marble")["days"] = []
    problems = find_problems(reference("data.json"), forecast, REFERENCE_DAY, ST_HELENS)
    assert problems == ["forecast.json: parks.marble.days is empty"]


def test_park_series_that_stop_before_today_fail() -> None:
    problems = find_problems(
        reference("data.json"), reference("forecast.json"), dt.date(2026, 12, 3), ST_HELENS
    )
    assert problems == [
        "data.json: parks.marble.series ends 2026-12-02, before today 2026-12-03",
        "data.json: parks.lonebutte.series ends 2026-12-02, before today 2026-12-03",
    ]


def test_an_empty_park_series_fails() -> None:
    data = reference("data.json")
    node(data, "parks", "lonebutte")["series"] = []
    problems = find_problems(data, reference("forecast.json"), REFERENCE_DAY, ST_HELENS)
    assert problems == ["data.json: parks.lonebutte.series is empty"]


# Plan 08, stage D (ADR-0018): a base shown from the nearest station, or with no
# station near enough, has no series of its own, and that is not a failure.
@pytest.mark.parametrize("snow", [NearestStation(station="sw"), NoSnowNumber()])
def test_a_base_with_no_number_of_its_own_needs_no_series(snow: BaseSnow) -> None:
    data = reference("data.json")
    node(data, "parks", "lonebutte")["series"] = []
    parks = (ST_HELENS.parks[0], replace(ST_HELENS.parks[1], snow=snow))
    mountain = replace(ST_HELENS, parks=parks)
    assert find_problems(data, reference("forecast.json"), REFERENCE_DAY, mountain) == []


def test_a_missing_station_fails() -> None:
    data = reference("data.json")
    del node(data, "stations")["sc"]
    problems = find_problems(data, reference("forecast.json"), REFERENCE_DAY, ST_HELENS)
    found = "['jl', 'pc', 'sl', 'sm', 'sw']"
    expected = "['jl', 'pc', 'sc', 'sl', 'sm', 'sw']"
    assert problems == [f"data.json: stations are {found}, expected {expected}"]


def test_a_file_of_the_wrong_shape_names_what_is_missing() -> None:
    problems = find_problems({"parks": {}}, {"mountain": {"levels": []}}, REFERENCE_DAY, ST_HELENS)
    assert problems == [
        "forecast.json: mountain.levels is empty",
        "forecast.json: missing parks",
        "data.json: missing marble",
        "data.json: missing stations",
    ]


def test_a_missing_output_file_fails(tmp_path: Path) -> None:
    problems = check_folder(tmp_path, REFERENCE_DAY, ST_HELENS)
    assert len(problems) == 1
    assert problems[0].startswith(f"Reading the refresh output in {tmp_path}")


def forecast_log(*issued: str) -> Json:
    """A forecast log holding one entry for each issue date."""
    return {"about": "test", "forecasts": {day: {} for day in issued}, "obs": {}}


def write_log(path: Path, log: Json) -> Path:
    _ = path.write_text(json.dumps(log), encoding="utf-8")
    return path


def test_a_log_that_gained_an_entry_passes() -> None:
    before = forecast_log("2026-12-01", "2026-12-02")
    after = forecast_log("2026-12-01", "2026-12-02", "2026-12-03")
    assert check_log_kept(before, after) == []


def test_a_log_reset_to_empty_fails() -> None:
    # What update_log (forecast_log.py) does when it cannot read the log: start
    # over. Uploading that would erase the calibration history in R2.
    before = forecast_log("2026-12-01", "2026-12-02")
    problems = check_log_kept(before, forecast_log())
    assert problems == [
        "forecast_log.json: 0 issued forecasts, fewer than the 2 downloaded at the start"
    ]


def test_a_log_of_the_wrong_shape_names_what_is_missing() -> None:
    problems = check_log_kept(forecast_log("2026-12-01"), {"about": "test"})
    assert problems == ["forecast_log.json: missing forecasts"]


def test_main_fails_when_the_downloaded_log_is_missing(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    log = write_log(tmp_path / "forecast_log.json", forecast_log("2026-12-03"))
    missing = tmp_path / "previous.json"
    assert main([str(tmp_path), "--log", str(log), "--previous-log", str(missing)]) == 1
    assert f"Reading the forecast logs {missing}" in caplog.text


def test_main_refuses_a_shrunken_log(tmp_path: Path, caplog: pytest.LogCaptureFixture) -> None:
    previous = write_log(tmp_path / "previous.json", forecast_log("2026-12-01", "2026-12-02"))
    log = write_log(tmp_path / "forecast_log.json", forecast_log("2026-12-03"))
    assert main([str(tmp_path), "--log", str(log), "--previous-log", str(previous)]) == 1
    assert "fewer than the 2 downloaded" in caplog.text


def test_main_exits_nonzero_and_zero(tmp_path: Path, caplog: pytest.LogCaptureFixture) -> None:
    previous = write_log(tmp_path / "previous.json", forecast_log("2026-12-01"))
    log = write_log(tmp_path / "forecast_log.json", forecast_log("2026-12-01", "2026-12-02"))
    logs = ["--log", str(log), "--previous-log", str(previous)]
    assert main([str(tmp_path), *logs]) == 1
    assert "Check failed" in caplog.text
    fresh = reference("data.json")
    today = dt.datetime.now(dt.UTC).date().isoformat()
    for key in ("marble", "lonebutte"):
        series = cast("list[object]", node(fresh, "parks", key)["series"])
        series.append([today, 1.0])
    _ = (tmp_path / "data.json").write_text(json.dumps(fresh), encoding="utf-8")
    _ = shutil.copy(REFERENCE / "forecast.json", tmp_path / "forecast.json")
    assert main([str(tmp_path), *logs]) == 0
