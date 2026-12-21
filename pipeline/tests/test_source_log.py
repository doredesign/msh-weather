"""The source log step: one file per refresh, written once (plan 13, stage A)."""

import datetime as dt
import gzip
import json
from collections.abc import Callable
from pathlib import Path
from typing import cast

import pytest

from pipeline import source_log
from pipeline.json_shape import JsonObject, ShapeError, as_object, read_json
from pipeline.mountain import Mountain
from pipeline.mountain_read import config_path, read_mountain
from pipeline.source_log import RunFiles, SourceLogError, log_refresh, main
from pipeline.source_log_settings import (
    CandidateField,
    CandidateSet,
    EntryField,
    FlightField,
    RowsField,
)
from pipeline.web import SourceError

GOLDEN = Path(__file__).parent / "fixtures" / "golden"
ENTRY = Path("2026-12") / "2026-12-05T002036Z.json"
FLIGHT: JsonObject = {
    FlightField.STATION: "SLE",
    FlightField.TIME_UTC: "2026-12-05T00:00:00+00:00",
    FlightField.PRODUCT_ID: "abc",
    FlightField.FREEZING_LEVELS_FT: [4200],
}
SETS: JsonObject = {CandidateSet.RRFS: {CandidateField.RUN_UTC: "2026-12-04T18:00:00+00:00"}}


def no_flights() -> list[JsonObject]:
    return []


def one_flight() -> list[JsonObject]:
    return [FLIGHT]


def flights_never_asked(_fetch: Callable[[str], bytes], _now: dt.datetime) -> list[JsonObject]:
    raise AssertionError("no forecast to log, so the balloon is never asked")


def failing_with(error: Exception) -> Callable[[], list[JsonObject]]:
    def flights() -> list[JsonObject]:
        raise error

    return flights


@pytest.fixture
def st_helens() -> Mountain:
    return read_mountain(config_path("mt-st-helens"))


@pytest.fixture
def run(tmp_path: Path) -> RunFiles:
    """The golden refresh's forecast.json and rows.json, with a candidates.json beside them."""
    for name in ("forecast.json", "rows.json"):
        _ = (tmp_path / name).write_bytes(gzip.decompress((GOLDEN / f"{name}.gz").read_bytes()))
    candidates = {CandidateField.ERRORS: {}, CandidateField.SETS: SETS}
    _ = (tmp_path / "candidates.json").write_text(json.dumps(candidates), encoding="utf-8")
    return RunFiles(
        tmp_path / "forecast.json", tmp_path / "rows.json", tmp_path / "candidates.json"
    )


def files_under(folder: Path) -> list[Path]:
    return sorted(path.relative_to(folder) for path in folder.rglob("*") if path.is_file())


def test_a_refresh_is_written_once_under_its_month(
    run: RunFiles, tmp_path: Path, st_helens: Mountain
) -> None:
    out = tmp_path / "log"

    written = log_refresh(run, out, st_helens, one_flight)

    assert written == out / ENTRY
    assert files_under(out) == [ENTRY]
    entry = as_object(read_json(written), "entry")
    assert entry[EntryField.REFRESH_UTC] == "2026-12-05T00:20:36+00:00"
    assert len(as_object(entry[EntryField.PLACES], "places")) == 8
    assert entry[EntryField.CANDIDATES] == SETS
    assert entry[EntryField.FLIGHTS] == [FLIGHT]


def test_a_rerun_of_the_same_refresh_writes_the_same_file(
    run: RunFiles, tmp_path: Path, st_helens: Mountain
) -> None:
    out = tmp_path / "log"
    _ = log_refresh(run, out, st_helens, no_flights)
    first = (out / ENTRY).read_bytes()

    _ = log_refresh(run, out, st_helens, no_flights)

    assert files_under(out) == [ENTRY]
    assert (out / ENTRY).read_bytes() == first


def test_a_run_with_no_rows_is_not_logged(
    run: RunFiles, tmp_path: Path, st_helens: Mountain
) -> None:
    run.rows.unlink()

    with pytest.raises(SourceLogError, match=r"Reading this run's forecast and rows: .*rows\.json"):
        _ = log_refresh(run, tmp_path / "log", st_helens, no_flights)

    assert not (tmp_path / "log").exists()


def test_rows_from_another_forecast_are_not_logged(
    run: RunFiles, tmp_path: Path, st_helens: Mountain
) -> None:
    rows = cast("JsonObject", json.loads(run.rows.read_text(encoding="utf-8")))
    rows[RowsField.GENERATED_UTC] = "2026-12-04T12:52:10+00:00"
    _ = run.rows.write_text(json.dumps(rows), encoding="utf-8")

    with pytest.raises(SourceLogError, match=r"Building the entry from .*forecast\.json: rows"):
        _ = log_refresh(run, tmp_path / "log", st_helens, no_flights)

    assert not (tmp_path / "log").exists()


def log_folder(run: RunFiles) -> Path:
    return run.forecast.parent / "log"


def test_with_no_candidates_file_the_entry_is_written_without_them(
    run: RunFiles, st_helens: Mountain, caplog: pytest.LogCaptureFixture
) -> None:
    files = RunFiles(run.forecast, run.rows, run.forecast.parent / "nowhere.json")

    written = log_refresh(files, log_folder(run), st_helens, no_flights)

    assert EntryField.CANDIDATES not in as_object(read_json(written), "entry")
    assert "No candidate inputs this run" in caplog.text


def test_with_no_candidates_named_the_entry_is_written_without_them(
    run: RunFiles, st_helens: Mountain, caplog: pytest.LogCaptureFixture
) -> None:
    files = RunFiles(run.forecast, run.rows, None)

    written = log_refresh(files, log_folder(run), st_helens, no_flights)

    assert EntryField.CANDIDATES not in as_object(read_json(written), "entry")
    assert "No candidate inputs this run" in caplog.text


def test_with_unreadable_candidates_the_entry_is_written_without_them(
    run: RunFiles, st_helens: Mountain, caplog: pytest.LogCaptureFixture
) -> None:
    _ = cast("Path", run.candidates).write_text("{", encoding="utf-8")

    written = log_refresh(run, log_folder(run), st_helens, no_flights)

    assert EntryField.CANDIDATES not in as_object(read_json(written), "entry")
    assert "Candidate inputs unreadable, the entry goes without them" in caplog.text


@pytest.mark.parametrize(
    "error", [SourceError("Fetching the balloon: timed out"), ShapeError("RADAT: no group")]
)
def test_when_the_balloon_cannot_be_read_the_entry_is_written_without_flights(
    run: RunFiles, st_helens: Mountain, caplog: pytest.LogCaptureFixture, error: Exception
) -> None:
    written = log_refresh(run, log_folder(run), st_helens, failing_with(error))

    assert as_object(read_json(written), "entry")[EntryField.FLIGHTS] == []
    assert f"Balloon flights not read, the entry goes without them: {error}" in caplog.text


def test_the_command_logs_this_run_with_the_balloons_flights(
    run: RunFiles, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    asked: list[dt.datetime] = []

    def flights(_fetch: Callable[[str], bytes], now: dt.datetime) -> list[JsonObject]:
        asked.append(now)
        return [FLIGHT]

    monkeypatch.setattr(source_log, "recent_flights", flights)
    out = tmp_path / "log"

    status = main(
        [
            str(run.forecast),
            "--rows",
            str(run.rows),
            "--candidates",
            str(run.candidates),
            "--out-dir",
            str(out),
        ]
    )

    assert status == 0
    assert as_object(read_json(out / ENTRY), "entry")[EntryField.FLIGHTS] == [FLIGHT]
    assert [now.tzinfo for now in asked] == [dt.UTC]


def test_the_command_fails_and_writes_nothing_without_a_forecast(
    run: RunFiles,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
) -> None:
    monkeypatch.setattr(source_log, "recent_flights", flights_never_asked)
    run.forecast.unlink()
    out = tmp_path / "log"

    status = main([str(run.forecast), "--rows", str(run.rows), "--out-dir", str(out)])

    assert status == 1
    assert not out.exists()
    assert "Source log not written: Reading this run's forecast and rows" in caplog.text


def test_the_command_fails_for_a_mountain_it_has_no_config_for(
    run: RunFiles, tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    out = tmp_path / "log"

    status = main(
        [str(run.forecast), "--rows", str(run.rows), "--out-dir", str(out), "--mountain", "nowhere"]
    )

    assert status == 1
    assert not out.exists()
    assert "Source log not written" in caplog.text
