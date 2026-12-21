import datetime as dt
import gzip
import json
import shutil
from pathlib import Path
from typing import cast

import pytest

from pipeline.check import (
    check_estimate_log_kept,
    check_folder,
    check_log_kept,
    find_problems,
    main,
)
from pipeline.json_shape import parse_json, read_json
from pipeline.mountain_read import config_path, read_mountain
from pipeline.parts_settings import PART_FILE, PartId
from pipeline.settings import PACIFIC

REFERENCE = Path(__file__).parents[2] / "reference" / "artifact-2026-12-02"
REFERENCE_DAY = dt.date(2026, 12, 2)
# A real stations part, kept with the page's test data (src/lib/testing/refreshParts.ts).
STATIONS_PART = (
    Path(__file__).parents[2] / "src" / "lib" / "testing" / "stations-2026-12-20.json.gz"
)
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
    # What update_log in forecast.py does when it cannot read the log: start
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


def estimate_log(*refreshes: str) -> Json:
    """An estimate log holding one entry for each refresh time."""
    return {"entries": [{"refresh_utc": refresh} for refresh in refreshes]}


def test_an_estimate_log_that_gained_an_entry_passes() -> None:
    before = estimate_log("2026-12-05T00:20:41+00:00")
    after = estimate_log("2026-12-05T00:20:41+00:00", "2026-12-05T12:20:41+00:00")
    assert check_estimate_log_kept(before, after) == []


def test_an_estimate_log_reset_to_empty_fails() -> None:
    before = estimate_log("2026-12-05T00:20:41+00:00", "2026-12-05T12:20:41+00:00")
    problems = check_estimate_log_kept(before, estimate_log())
    assert problems == ["estimate_log.json: 0 entries, fewer than the 2 downloaded at the start"]


def test_an_estimate_log_of_the_wrong_shape_names_what_is_missing() -> None:
    problems = check_estimate_log_kept(estimate_log(), {"forecasts": {}})
    assert problems == ["estimate_log.json: missing entries"]


def test_main_refuses_a_shrunken_estimate_log(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    previous = write_log(tmp_path / "previous.json", forecast_log("2026-12-01"))
    log = write_log(tmp_path / "forecast_log.json", forecast_log("2026-12-01"))
    previous_estimates = write_log(
        tmp_path / "previous_estimate_log.json", estimate_log("2026-12-05T00:20:41+00:00")
    )
    estimates = write_log(tmp_path / "estimate_log.json", estimate_log())
    assert (
        main(
            [
                str(tmp_path),
                *("--log", str(log), "--previous-log", str(previous)),
                *("--estimate-log", str(estimates)),
                *("--previous-estimate-log", str(previous_estimates)),
            ]
        )
        == 1
    )
    assert "estimate_log.json: 0 entries, fewer than the 1 downloaded" in caplog.text


def test_main_fails_when_the_downloaded_estimate_log_is_missing(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    log = write_log(tmp_path / "forecast_log.json", forecast_log("2026-12-01"))
    estimates = write_log(tmp_path / "estimate_log.json", estimate_log())
    missing = tmp_path / "previous_estimate_log.json"
    logs = ["--log", str(log), "--previous-log", str(log)]
    estimate_logs = ["--estimate-log", str(estimates), "--previous-estimate-log", str(missing)]
    assert main([str(tmp_path), *logs, *estimate_logs]) == 1
    assert f"Reading the estimate logs {missing}" in caplog.text


def test_main_passes_with_a_kept_estimate_log(tmp_path: Path) -> None:
    log = write_log(tmp_path / "forecast_log.json", forecast_log("2026-12-01"))
    estimates = write_log(tmp_path / "estimate_log.json", estimate_log("2026-12-05T00:20:41+00:00"))
    fresh = reference("data.json")
    today = dt.datetime.now(PACIFIC).date().isoformat()
    for key in ("marble", "lonebutte"):
        series = cast("list[object]", node(fresh, "parks", key)["series"])
        series.append([today, 1.0])
    _ = (tmp_path / "data.json").write_text(json.dumps(fresh), encoding="utf-8")
    _ = shutil.copy(REFERENCE / "forecast.json", tmp_path / "forecast.json")
    logs = ["--log", str(log), "--previous-log", str(log)]
    estimate_logs = ["--estimate-log", str(estimates), "--previous-estimate-log", str(estimates)]
    assert main([str(tmp_path), *logs, *estimate_logs]) == 0


@pytest.mark.parametrize("given", ["--estimate-log", "--previous-estimate-log"])
def test_main_refuses_one_estimate_log_without_the_other(tmp_path: Path, given: str) -> None:
    log = write_log(tmp_path / "forecast_log.json", forecast_log("2026-12-01"))
    estimates = write_log(tmp_path / "estimate_log.json", estimate_log())
    logs = ["--log", str(log), "--previous-log", str(log)]
    with pytest.raises(SystemExit) as raised:
        _ = main([str(tmp_path), *logs, given, str(estimates)])
    assert raised.value.code == 2


def test_main_warns_about_a_reported_depth_far_from_the_formula(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    previous = write_log(tmp_path / "previous.json", forecast_log("2026-12-01"))
    log = write_log(tmp_path / "forecast_log.json", forecast_log("2026-12-01"))
    fresh = reference("data.json")
    node(fresh, "parks", "marble")["basis"] = {
        "way": "formula",
        "formula_in": 11.0,
        "stations": [],
        "reports": [
            {
                "source": "forest_service",
                "date": "2026-12-14",
                "depth_in": 2700.0,
                "phrase": "2,700 feet",
                "url": "https://www.fs.usda.gov/r06/giffordpinchot/recreation/sno-park-marble-mountain",
                "formula_then_in": 12.6,
                "change_in": -1.6,
                "status": "changed",
            }
        ],
    }
    _ = (tmp_path / "data.json").write_text(json.dumps(fresh), encoding="utf-8")
    _ = shutil.copy(REFERENCE / "forecast.json", tmp_path / "forecast.json")
    _ = main([str(tmp_path), "--log", str(log), "--previous-log", str(previous)])
    assert "Reported depth far from the formula: data.json parks.marble" in caplog.text


def fresh_folder(tmp_path: Path) -> list[str]:
    """The saved output made to pass today's checks; returns the log arguments."""
    log = write_log(tmp_path / "forecast_log.json", forecast_log("2026-12-01"))
    fresh = reference("data.json")
    today = dt.datetime.now(PACIFIC).date().isoformat()
    for key in ("marble", "lonebutte"):
        series = cast("list[object]", node(fresh, "parks", key)["series"])
        series.append([today, 1.0])
    _ = (tmp_path / "data.json").write_text(json.dumps(fresh), encoding="utf-8")
    _ = shutil.copy(REFERENCE / "forecast.json", tmp_path / "forecast.json")
    return ["--log", str(log), "--previous-log", str(log)]


def write_part(tmp_path: Path, part: PartId, body: object) -> Path:
    path = tmp_path / PART_FILE[part]
    path.parent.mkdir(parents=True, exist_ok=True)
    _ = path.write_text(json.dumps(body), encoding="utf-8")
    return path


# Plan 11, stage C: a part that does not fit the data contract is held, and
# the run goes on with the rest; with every part held, the run fails.
def test_main_holds_a_part_that_does_not_fit_and_passes(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    logs = fresh_folder(tmp_path)
    forecast = reference("forecast.json")
    bivouac = write_part(
        tmp_path,
        PartId.BIVOUAC,
        {"refreshed_utc": forecast["generated_utc"], "access": {"bivouac": None}},
    )
    notes = write_part(
        tmp_path,
        PartId.NOTES,
        {
            "refreshed_utc": forecast["generated_utc"],
            "reports": reference("data.json")["notes"],
            "forecasters": forecast["forecasters"],
        },
    )
    assert main([str(tmp_path), *logs]) == 0
    assert not bivouac.exists()
    assert notes.exists()
    assert "::warning::Held the bivouac part" in capsys.readouterr().out


def test_main_fails_when_every_part_is_held(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    logs = fresh_folder(tmp_path)
    _ = write_part(tmp_path, PartId.ESTIMATE, {"refreshed_utc": "2026-12-02T22:56:58+00:00"})
    assert main([str(tmp_path), *logs]) == 1
    assert "every part this run produced fails the data contract (estimate)" in caplog.text


# Plan 14: the stations part's lists are read by position, so msh-check holds a
# part whose lists do not line up, which its schema cannot say.
def stations_part() -> Json:
    return node(parse_json(gzip.decompress(STATIONS_PART.read_bytes()), str(STATIONS_PART)))


def test_main_holds_a_stations_part_whose_lists_do_not_line_up(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    logs = fresh_folder(tmp_path)
    stations = write_part(tmp_path, PartId.STATIONS, stations_part())
    assert main([str(tmp_path), *logs]) == 0
    assert stations.exists()
    assert "Held the stations part" not in capsys.readouterr().out

    short = stations_part()
    _ = cast("list[object]", node(short, "stations", "jl", "hourly")["depth"]).pop()
    _ = write_part(tmp_path, PartId.STATIONS, short)
    assert main([str(tmp_path), *logs]) == 1
    assert not stations.exists()
    line = capsys.readouterr().out
    assert "::warning::Held the stations part" in line
    assert "stations.jl.hourly.depth: expected 337 values" in line
    assert "(found 336 values)" in line
