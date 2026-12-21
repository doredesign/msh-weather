"""msh-source-score on a bad day: nothing is written, and the old scorecard stays."""

import datetime as dt
import gzip
import json
import logging
import shutil
from collections.abc import Callable
from pathlib import Path
from typing import cast

import pytest

from pipeline.mountain_read import MOUNTAINS_DIR, config_path, read_mountain
from pipeline.source_log_entry import Extras, entry_path, log_entry
from pipeline.source_score import Edges, run
from pipeline.web import SourceError

GOLDEN = Path(__file__).parent / "fixtures" / "golden"
ST_HELENS = read_mountain(config_path("mt-st-helens"))
REFRESH = "2026-12-05T00:20:36+00:00"
NOW = dt.datetime(2026, 12, 12, 13, 0, tzinfo=dt.UTC)
AWDB = "https://wcc.sc.egov.usda.gov/awdbRestApi/services/v1/data"


def golden(name: str) -> object:
    with gzip.open(GOLDEN / f"{name}.gz", "rt", encoding="utf-8") as file:
        return cast("object", json.load(file))


def write_entry(folder: Path) -> Path:
    """The golden refresh's entry, where the log keeps it."""
    entry = log_entry(golden("forecast.json"), golden("rows.json"), ST_HELENS, Extras(None, ()))
    path = entry_path(folder, REFRESH)
    path.parent.mkdir(parents=True)
    _ = path.write_text(json.dumps(entry), encoding="utf-8")
    return path


def no_readings(_url: str) -> bytes:
    """NRCS answering with no station at all: every reading is missing."""
    return b"[]"


def edges(fetch: Callable[[str], bytes] = no_readings) -> Edges:
    waited: list[float] = []
    return Edges(fetch, waited.append, lambda: NOW)


def arguments(tmp_path: Path, *log_dirs: Path) -> list[str]:
    named = [argument for folder in log_dirs for argument in ("--log-dir", str(folder))]
    return [*named, "--out", str(tmp_path / "source_scorecard.json")]


def old_card(tmp_path: Path) -> Path:
    path = tmp_path / "source_scorecard.json"
    _ = path.write_text("the old scorecard", encoding="utf-8")
    return path


def test_an_unreadable_entry_names_the_file_and_keeps_the_old_scorecard(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    entry = write_entry(tmp_path / "log")
    _ = entry.write_text("{not json", encoding="utf-8")
    old = old_card(tmp_path)
    with caplog.at_level(logging.ERROR):
        assert run(arguments(tmp_path, tmp_path / "log"), edges()) == 1
    assert old.read_text(encoding="utf-8") == "the old scorecard"
    assert f"Reading the source log entry {entry}" in caplog.text
    assert "not valid JSON" in caplog.text
    assert list(tmp_path.glob("*.tmp")) == []


def test_a_failed_fetch_names_the_url_and_keeps_the_old_scorecard(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    _ = write_entry(tmp_path / "log")
    old = old_card(tmp_path)

    def failing(url: str) -> bytes:
        raise SourceError(f"Fetching {url}: HTTP Error 502: Bad Gateway")

    with caplog.at_level(logging.ERROR):
        assert run(arguments(tmp_path, tmp_path / "log"), edges(failing)) == 1
    assert old.read_text(encoding="utf-8") == "the old scorecard"
    assert f"Source scorecard not written, the old one stays: Fetching {AWDB}?" in caplog.text
    assert "502" in caplog.text


def test_an_answer_of_the_wrong_shape_names_the_url_and_keeps_the_old_scorecard(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    _ = write_entry(tmp_path / "log")
    old = old_card(tmp_path)
    with caplog.at_level(logging.ERROR):
        assert run(arguments(tmp_path, tmp_path / "log"), edges(lambda _url: b'{"error": 1}')) == 1
    assert old.read_text(encoding="utf-8") == "the old scorecard"
    assert AWDB in caplog.text
    assert "expected a list" in caplog.text


@pytest.mark.parametrize(
    ("extra", "reason"),
    [
        (["--log-dir", "nowhere"], "nowhere is not a folder"),
        (["--mountain", "mt-nowhere"], "mt-nowhere"),
    ],
)
def test_a_folder_or_mountain_that_is_not_there_writes_nothing(
    extra: list[str], reason: str, tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    _ = write_entry(tmp_path / "log")
    with caplog.at_level(logging.ERROR):
        assert run([*arguments(tmp_path, tmp_path / "log"), *extra], edges()) == 1
    assert reason in caplog.text
    assert not (tmp_path / "source_scorecard.json").exists()


def test_unreadable_observations_name_the_file(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    _ = write_entry(tmp_path / "log")
    mountains = tmp_path / "mountains"
    (mountains / "mt-st-helens").mkdir(parents=True)
    _ = shutil.copy(MOUNTAINS_DIR / "mt-st-helens.json", mountains)
    observations = mountains / "mt-st-helens" / "observations.json"
    _ = observations.write_text('{"observations": [{"falling": "frogs"}]}', encoding="utf-8")
    args = [*arguments(tmp_path, tmp_path / "log"), "--mountains", str(mountains)]
    with caplog.at_level(logging.ERROR):
        assert run(args, edges()) == 1
    assert f"Reading the observations {observations}" in caplog.text
    assert "'frogs' is not one of" in caplog.text
