"""msh-score: reading the state, writing the scorecard, and keeping the old one on failure."""

import datetime as dt
import gzip
import json
import logging
import re
import shutil
from pathlib import Path
from typing import cast

import pytest

from pipeline.estimate_log import log_entry
from pipeline.mountain_read import MOUNTAINS_DIR, config_path, read_mountain
from pipeline.score import main

GOLDEN = Path(__file__).parent / "fixtures" / "golden"
ST_HELENS = read_mountain(config_path("mt-st-helens"))
# The golden refresh ran on Dec 4, Pacific. Its log entry and forecast are
# moved a week earlier, so the golden data.json's readings can score them.
WEEK_EARLIER = -7
DATE = re.compile(r"\d{4}-\d{2}-\d{2}")
FS_URL = "https://www.fs.usda.gov/r06/giffordpinchot/recreation/sno-park-marble-mountain"

type Json = dict[str, object]


def golden(name: str) -> object:
    with gzip.open(GOLDEN / name, "rt", encoding="utf-8") as file:
        return cast("object", json.load(file))


def shifted(value: object, days: int) -> object:
    """The same JSON with every date in it moved by `days`."""

    def move(found: re.Match[str]) -> str:
        return str(dt.date.fromisoformat(found.group(0)) + dt.timedelta(days=days))

    return cast("object", json.loads(DATE.sub(move, json.dumps(value))))


def write_json(path: Path, value: object) -> Path:
    _ = path.write_text(json.dumps(value), encoding="utf-8")
    return path


def state(tmp_path: Path, reports: list[Json] | None = None) -> list[str]:
    """The arguments for a run over the golden refresh, its files written to tmp_path."""
    data = golden("data.json.gz")
    entry = shifted(log_entry(data, ST_HELENS), WEEK_EARLIER)
    return [
        "--data",
        str(write_json(tmp_path / "data.json", data)),
        "--estimate-log",
        str(write_json(tmp_path / "estimate_log.json", {"entries": [entry]})),
        "--reports",
        str(write_json(tmp_path / "reported_depths.json", {"reports": reports or []})),
        "--forecast-log",
        str(
            write_json(
                tmp_path / "forecast_log.json",
                shifted(golden("forecast_log.json.gz"), WEEK_EARLIER),
            )
        ),
        "--out",
        str(tmp_path / "scorecard.json"),
    ]


def read_card(tmp_path: Path) -> Json:
    return cast("Json", json.loads((tmp_path / "scorecard.json").read_text(encoding="utf-8")))


def question(card: Json, name: str) -> Json:
    return cast("Json", cast("Json", card["questions"])[name])


def all_of(card: Json, name: str) -> Json:
    return cast("Json", question(card, name)["all"])


REPORT: Json = {
    "source": "forest_service",
    "park": "marble",
    "date": "2026-12-03",
    "depth_in": 2,
    "phrase": 'about 2" of snow',
    "url": FS_URL,
    "seen_utc": "2026-12-03T22:52:00Z",
}


def test_the_golden_refresh_scores_on_real_shapes(tmp_path: Path) -> None:
    assert main(state(tmp_path, [REPORT])) == 0
    card = read_card(tmp_path)
    assert card["generated_utc"] == "2026-12-05T00:20:41+00:00"
    stations = question(card, "projection_stations")
    # Six stations, each with its rows for Nov 27 to Dec 3 scored against
    # the readings ending those days; Dec 4's reading is today's hourly one,
    # not in yet.
    assert all_of(card, "projection_stations")["pairs"] == 42
    by = cast("Json", stations["by"])
    assert list(cast("Json", by["lead_day"])) == ["1", "2", "3", "4", "5", "6", "7"]
    assert list(cast("Json", by["station"])) == ["jl", "pc", "sc", "sl", "sm", "sw"]
    # Two sno-parks, three days, the models each day had.
    assert all_of(card, "projection_models")["pairs"] == 28
    formula = cast("list[Json]", question(card, "formula")["listed"])
    assert [(row["date"], row["ours_in"], row["actual_in"]) for row in formula] == [
        ("2026-12-03", 1.7, 2.0)
    ]
    assert card["missing_refreshes"] == 0


def test_the_scorecard_is_the_same_bytes_each_run(tmp_path: Path) -> None:
    arguments = state(tmp_path, [REPORT])
    assert main(arguments) == 0
    first = (tmp_path / "scorecard.json").read_bytes()
    assert main(arguments) == 0
    assert (tmp_path / "scorecard.json").read_bytes() == first
    assert list(cast("Json", json.loads(first))) == [
        "generated_utc",
        "questions",
        "echo",
        "missing_refreshes",
        "retune",
    ]


OLD_SCORECARD = '{"generated_utc": "the old one"}\n'


def run_failing(tmp_path: Path, arguments: list[str]) -> int:
    _ = (tmp_path / "scorecard.json").write_text(OLD_SCORECARD, encoding="utf-8")
    return main(arguments)


def test_a_bad_estimate_log_keeps_the_old_scorecard(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    arguments = state(tmp_path)
    _ = write_json(tmp_path / "estimate_log.json", {"entries": [{"refresh_utc": "soon"}]})
    with caplog.at_level(logging.ERROR):
        assert run_failing(tmp_path, arguments) == 1
    assert (tmp_path / "scorecard.json").read_text(encoding="utf-8") == OLD_SCORECARD
    assert not (tmp_path / "scorecard.json.tmp").exists()
    assert "estimate_log.json" in caplog.text
    assert "missing parks" in caplog.text


def test_a_missing_data_json_keeps_the_old_scorecard(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    arguments = state(tmp_path)
    (tmp_path / "data.json").unlink()
    with caplog.at_level(logging.ERROR):
        assert run_failing(tmp_path, arguments) == 1
    assert (tmp_path / "scorecard.json").read_text(encoding="utf-8") == OLD_SCORECARD
    assert "Reading this run's data.json" in caplog.text


def test_a_report_with_no_amount_in_its_phrase_keeps_the_old_scorecard(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    arguments = state(tmp_path, [{**REPORT, "phrase": "deep snow"}])
    with caplog.at_level(logging.ERROR):
        assert run_failing(tmp_path, arguments) == 1
    assert "reported_depths.json" in caplog.text
    assert "no amount in the phrase" in caplog.text


def test_a_formula_value_its_stations_cannot_work_out_keeps_the_old_scorecard(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    arguments = state(tmp_path, [REPORT])
    data = cast("Json", golden("data.json.gz"))
    for key in ("jl", "pc"):
        station = cast("Json", cast("Json", data["stations"])[key])
        station["series"] = [
            row for row in cast("list[list[object]]", station["series"]) if row[0] != "2026-12-03"
        ]
    _ = write_json(tmp_path / "data.json", data)
    with caplog.at_level(logging.ERROR):
        assert run_failing(tmp_path, arguments) == 1
    assert "Building the scorecard" in caplog.text
    assert "a formula value on 2026-12-03 the stations do not work out" in caplog.text


def mountains(tmp_path: Path, observations: object | None) -> list[str]:
    folder = tmp_path / "mountains"
    (folder / "mt-st-helens").mkdir(parents=True)
    _ = shutil.copy(MOUNTAINS_DIR / "mt-st-helens.json", folder / "mt-st-helens.json")
    if observations is not None:
        _ = write_json(folder / "mt-st-helens" / "observations.json", observations)
    return ["--mountains", str(folder)]


def test_observations_are_scored_from_the_mountains_folder(tmp_path: Path) -> None:
    observed = {
        "observations": [
            {"date": "2026-12-02", "time": "12:00", "place": "marble", "snow_depth_in": 1}
        ]
    }
    assert main([*state(tmp_path), *mountains(tmp_path, observed)]) == 0
    formula = cast("list[Json]", question(read_card(tmp_path), "formula")["listed"])
    assert [(row["source"], row["rounding_in"], row["hit"]) for row in formula] == [
        ("observation", 1.0, True)
    ]


def test_a_mountain_with_no_observations_file_has_none(tmp_path: Path) -> None:
    assert main([*state(tmp_path), *mountains(tmp_path, None)]) == 0
    assert question(read_card(tmp_path), "formula")["listed"] == []


def test_a_bad_observations_file_keeps_the_old_scorecard(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    arguments = [*state(tmp_path), *mountains(tmp_path, {"observations": [{"date": "x"}]})]
    with caplog.at_level(logging.ERROR):
        assert run_failing(tmp_path, arguments) == 1
    assert "observations.json" in caplog.text
