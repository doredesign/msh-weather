import datetime as dt
import json
import shutil
from pathlib import Path
from typing import cast

import pytest

from pipeline.check import check_folder, find_problems, main
from pipeline.json_shape import read_json

REFERENCE = Path(__file__).parents[2] / "reference" / "artifact-2026-12-02"
REFERENCE_DAY = dt.date(2026, 12, 2)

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
    assert find_problems(reference("data.json"), reference("forecast.json"), REFERENCE_DAY) == []


def test_a_mountain_level_with_one_model_fails() -> None:
    forecast = reference("forecast.json")
    series = node(forecast, "mountain", "levels", 0, "series")
    series["models"] = {"gfs": node(series, "models")["gfs"]}
    problems = find_problems(reference("data.json"), forecast, REFERENCE_DAY)
    assert problems == [
        "forecast.json: mountain level summit has 1 models (['gfs']), needs at least 2"
    ]


def test_missing_marble_days_fails() -> None:
    forecast = reference("forecast.json")
    node(forecast, "parks", "marble")["days"] = []
    problems = find_problems(reference("data.json"), forecast, REFERENCE_DAY)
    assert problems == ["forecast.json: parks.marble.days is empty"]


def test_park_series_that_stop_before_today_fail() -> None:
    problems = find_problems(
        reference("data.json"), reference("forecast.json"), dt.date(2026, 12, 3)
    )
    assert problems == [
        "data.json: parks.marble.series ends 2026-12-02, before today 2026-12-03",
        "data.json: parks.lonebutte.series ends 2026-12-02, before today 2026-12-03",
    ]


def test_an_empty_park_series_fails() -> None:
    data = reference("data.json")
    node(data, "parks", "lonebutte")["series"] = []
    problems = find_problems(data, reference("forecast.json"), REFERENCE_DAY)
    assert problems == ["data.json: parks.lonebutte.series is empty"]


def test_a_missing_station_fails() -> None:
    data = reference("data.json")
    del node(data, "stations")["sc"]
    problems = find_problems(data, reference("forecast.json"), REFERENCE_DAY)
    found = "['jl', 'pc', 'sl', 'sm', 'sw']"
    expected = "['jl', 'pc', 'sc', 'sl', 'sm', 'sw']"
    assert problems == [f"data.json: stations are {found}, expected {expected}"]


def test_a_file_of_the_wrong_shape_names_what_is_missing() -> None:
    problems = find_problems({"parks": {}}, {"mountain": {"levels": []}}, REFERENCE_DAY)
    assert problems == [
        "forecast.json: mountain.levels is empty",
        "forecast.json: missing parks",
        "data.json: missing marble",
        "data.json: missing stations",
    ]


def test_a_missing_output_file_fails(tmp_path: Path) -> None:
    problems = check_folder(tmp_path, REFERENCE_DAY)
    assert len(problems) == 1
    assert problems[0].startswith(f"Reading the refresh output in {tmp_path}")


def test_main_exits_nonzero_and_zero(tmp_path: Path, caplog: pytest.LogCaptureFixture) -> None:
    assert main([str(tmp_path)]) == 1
    assert "Check failed" in caplog.text
    fresh = reference("data.json")
    today = dt.datetime.now(dt.UTC).date().isoformat()
    for key in ("marble", "lonebutte"):
        series = cast("list[object]", node(fresh, "parks", key)["series"])
        series.append([today, 1.0])
    _ = (tmp_path / "data.json").write_text(json.dumps(fresh), encoding="utf-8")
    _ = shutil.copy(REFERENCE / "forecast.json", tmp_path / "forecast.json")
    assert main([str(tmp_path)]) == 0
