"""msh-parts on the golden refresh (tests/fixtures/golden/) and the old page's saved files."""

import datetime as dt
import gzip
import json
import re
from pathlib import Path
from typing import cast

import pytest

from pipeline.json_shape import JsonObject, read_json
from pipeline.parts import (
    DATA_LAYOUT,
    FORECAST_LAYOUT,
    FileLayout,
    NoEstimate,
    PartsError,
    RefreshFiles,
    Split,
    main,
    split_refresh,
    stamp,
)
from pipeline.parts_settings import (
    PART_FILE,
    PART_STALE_AFTER,
    SPLIT_PARTS,
    PartField,
    PartId,
    RefreshField,
)
from pipeline.settings import CHECKED_UTC, DATA_FILE, FORECAST_FILE, FORECASTERS_FILE, NOTES_FILE

GOLDEN = Path(__file__).parent / "fixtures" / "golden"
STATE = Path(__file__).parent / "fixtures" / "state"
REFERENCE = Path(__file__).parents[2] / "reference" / "artifact-2026-12-02"
# The golden data.json's generated_utc: the estimate's time, and the refresh's.
ESTIMATE_UTC = "2026-12-05T00:20:41+00:00"
FORECAST_UTC = "2026-12-05T00:20:36+00:00"
# The notes job ran a few minutes before the data job.
NOTES_CHECKED_UTC = "2026-12-05T00:02:10Z"
ESTIMATE_TIME = dt.datetime.fromisoformat(ESTIMATE_UTC)
# A field not in a part, never equal to any JSON value.
MISSING = object()


def golden(name: str) -> JsonObject:
    with gzip.open(GOLDEN / f"{name}.gz", "rt", encoding="utf-8") as file:
        return cast("JsonObject", json.load(file))


def state(name: str, checked_utc: str | None = NOTES_CHECKED_UTC) -> JsonObject:
    notes = cast("JsonObject", read_json(STATE / name))
    del notes[CHECKED_UTC]
    return notes if checked_utc is None else {CHECKED_UTC: checked_utc, **notes}


def golden_files(
    data: JsonObject | NoEstimate | None = None,
    forecast: JsonObject | None = None,
    reports_checked: str | None = NOTES_CHECKED_UTC,
    forecasters_checked: str | None = NOTES_CHECKED_UTC,
) -> RefreshFiles:
    return RefreshFiles(
        data=golden(DATA_FILE) if data is None else data,
        forecast=golden(FORECAST_FILE) if forecast is None else forecast,
        reports=state(NOTES_FILE, reports_checked),
        forecasters=state(FORECASTERS_FILE, forecasters_checked),
    )


def forecast_made(before_estimate: dt.timedelta) -> JsonObject:
    forecast = golden(FORECAST_FILE)
    forecast[RefreshField.GENERATED_UTC] = stamp(ESTIMATE_TIME - before_estimate)
    return forecast


def test_a_whole_refresh_writes_every_part() -> None:
    split = split_refresh(golden_files())
    assert sorted(split.parts) == sorted(SPLIT_PARTS)
    assert split.held == {}
    assert split.notices == ()


def test_each_part_says_when_this_refresh_produced_it() -> None:
    parts = split_refresh(golden_files()).parts
    refreshed = {part_id: part[PartField.REFRESHED_UTC] for part_id, part in parts.items()}
    assert refreshed == {
        PartId.ESTIMATE: ESTIMATE_UTC,
        PartId.FORECAST: FORECAST_UTC,
        PartId.BIVOUAC: FORECAST_UTC,
        PartId.NOTES: "2026-12-05T00:02:10+00:00",
    }
    assert parts[PartId.ESTIMATE][PartField.FORECAST_REFRESHED_UTC] == FORECAST_UTC


def lost_fields(source: JsonObject | NoEstimate, layout: FileLayout, split: Split) -> list[str]:
    """Fields of the source neither in their part unchanged nor named as dropped."""
    assert not isinstance(source, NoEstimate)
    return [
        name
        for name, value in source.items()
        if name not in layout.dropped
        and split.parts[layout.parts[RefreshField(name)]].get(name, MISSING) != value
    ]


def test_splitting_the_golden_refresh_loses_no_field() -> None:
    files = golden_files()
    split = split_refresh(files)
    assert lost_fields(files.data, DATA_LAYOUT, split) == []
    assert lost_fields(files.forecast, FORECAST_LAYOUT, split) == []
    notes = split.parts[PartId.NOTES]
    assert notes[PartField.REPORTS] == files.reports
    assert notes[PartField.FORECASTERS] == files.forecasters


# Every top-level field the page reads today (src/lib/dataShapes.ts, toPageData),
# and where it is in the parts.
PAGE_READS: list[tuple[str, RefreshField, PartId, str]] = [
    (DATA_FILE, RefreshField.STATIONS, PartId.ESTIMATE, RefreshField.STATIONS),
    (DATA_FILE, RefreshField.PARKS, PartId.ESTIMATE, RefreshField.PARKS),
    (DATA_FILE, RefreshField.NOTES, PartId.NOTES, PartField.REPORTS),
    (FORECAST_FILE, RefreshField.RUNS, PartId.FORECAST, RefreshField.RUNS),
    (FORECAST_FILE, RefreshField.LABELS, PartId.FORECAST, RefreshField.LABELS),
    (FORECAST_FILE, RefreshField.MOUNTAIN, PartId.FORECAST, RefreshField.MOUNTAIN),
    (FORECAST_FILE, RefreshField.PARKS, PartId.FORECAST, RefreshField.PARKS),
    (FORECAST_FILE, RefreshField.AFD, PartId.FORECAST, RefreshField.AFD),
    (FORECAST_FILE, RefreshField.ACCESS, PartId.BIVOUAC, RefreshField.ACCESS),
    (FORECAST_FILE, RefreshField.FORECASTERS, PartId.NOTES, PartField.FORECASTERS),
]


@pytest.mark.parametrize(("file", "name", "part_id", "part_field"), PAGE_READS)
def test_the_parts_hold_everything_the_page_reads(
    file: str, name: RefreshField, part_id: PartId, part_field: str
) -> None:
    copied = cast("JsonObject", golden(file)[name])
    if part_id is PartId.NOTES:
        # The golden run's copies of the notes files, checked this run.
        copied = copied | {CHECKED_UTC: NOTES_CHECKED_UTC}
    assert split_refresh(golden_files()).parts[part_id][part_field] == copied


def test_the_page_reads_each_files_time_from_the_parts() -> None:
    parts = split_refresh(golden_files()).parts
    data_time = golden(DATA_FILE)[RefreshField.GENERATED_UTC]
    forecast_time = golden(FORECAST_FILE)[RefreshField.GENERATED_UTC]
    assert parts[PartId.ESTIMATE][PartField.REFRESHED_UTC] == data_time
    assert parts[PartId.FORECAST][PartField.REFRESHED_UTC] == forecast_time


def test_the_old_pages_saved_files_split_with_nothing_lost() -> None:
    data = cast("JsonObject", read_json(REFERENCE / DATA_FILE))
    forecast = cast("JsonObject", read_json(REFERENCE / FORECAST_FILE))
    reports = cast("JsonObject", data[RefreshField.NOTES])
    forecasters = cast("JsonObject", read_json(REFERENCE / FORECASTERS_FILE))
    split = split_refresh(RefreshFiles(data, forecast, reports, forecasters))
    assert split.held == {}
    assert lost_fields(data, DATA_LAYOUT, split) == []
    assert lost_fields(forecast, FORECAST_LAYOUT, split) == []


def test_a_forecast_from_the_live_site_writes_no_forecast_or_bivouac_part() -> None:
    old = dt.timedelta(hours=10)
    split = split_refresh(golden_files(forecast=forecast_made(old)))
    assert sorted(split.parts) == [PartId.ESTIMATE, PartId.NOTES]
    reason = (
        "forecast.json is from 2026-12-04T14:20:41+00:00, 10.0 h before the estimate: "
        "forecast.py failed twice and the live forecast was used"
    )
    assert split.held == {PartId.FORECAST: reason, PartId.BIVOUAC: reason}


def test_the_estimate_records_the_older_forecast_its_ranges_used() -> None:
    old = dt.timedelta(hours=10)
    estimate = split_refresh(golden_files(forecast=forecast_made(old))).parts[PartId.ESTIMATE]
    assert estimate[PartField.FORECAST_REFRESHED_UTC] == "2026-12-04T14:20:41+00:00"
    assert estimate[PartField.REFRESHED_UTC] == ESTIMATE_UTC


def test_a_forecast_made_on_the_retry_is_this_runs() -> None:
    split = split_refresh(golden_files(forecast=forecast_made(dt.timedelta(minutes=35))))
    assert PartId.FORECAST in split.parts
    assert PartId.BIVOUAC in split.parts


def test_a_forecast_exactly_the_stale_limit_old_is_this_runs() -> None:
    at_limit = split_refresh(golden_files(forecast=forecast_made(PART_STALE_AFTER)))
    past_limit = split_refresh(
        golden_files(forecast=forecast_made(PART_STALE_AFTER + dt.timedelta(seconds=1)))
    )
    assert PartId.FORECAST in at_limit.parts
    assert PartId.FORECAST in past_limit.held


def test_a_forecast_newer_than_the_estimate_fails_the_split(
    caplog: pytest.LogCaptureFixture, tmp_path: Path
) -> None:
    out, state_dir = write_run(
        tmp_path, golden_files(forecast=forecast_made(-dt.timedelta(minutes=1)))
    )
    assert main([str(out), "--state", str(state_dir)]) == 1
    assert (
        "forecast.json at 2026-12-05T00:21:41+00:00 is newer than the estimate at "
        "2026-12-05T00:20:41+00:00"
    ) in caplog.text
    assert not (out / "parts").exists()


BIVOUAC_HELD = (
    "forecast.json has no Bivouac status; forecast.py's errors: "
    '{"bivouac_access": "HTTP Error 503"}'
)


def test_no_bivouac_status_holds_only_the_bivouac_part() -> None:
    forecast = golden(FORECAST_FILE)
    del forecast[RefreshField.ACCESS]
    forecast[RefreshField.ERRORS] = {"bivouac_access": "HTTP Error 503"}
    split = split_refresh(golden_files(forecast=forecast))
    assert sorted(split.parts) == [PartId.ESTIMATE, PartId.FORECAST, PartId.NOTES]
    assert split.held == {PartId.BIVOUAC: BIVOUAC_HELD}


def test_an_empty_access_holds_only_the_bivouac_part() -> None:
    """forecast.py writes access as {} when the Bivouac's page could not be fetched."""
    forecast = golden(FORECAST_FILE)
    forecast[RefreshField.ACCESS] = {}
    forecast[RefreshField.ERRORS] = {"bivouac_access": "HTTP Error 503"}
    split = split_refresh(golden_files(forecast=forecast))
    assert sorted(split.parts) == [PartId.ESTIMATE, PartId.FORECAST, PartId.NOTES]
    assert split.held == {PartId.BIVOUAC: BIVOUAC_HELD}


def test_no_forecast_discussion_is_a_null_in_the_forecast_part() -> None:
    forecast = golden(FORECAST_FILE)
    del forecast[RefreshField.AFD]
    split = split_refresh(golden_files(forecast=forecast))
    assert split.parts[PartId.FORECAST][RefreshField.AFD] is None
    assert split.notices == (
        "the forecast part's afd is null: forecast.py could not fetch it this run",
    )


def test_notes_the_notes_job_did_not_refresh_write_no_notes_part() -> None:
    split = split_refresh(
        golden_files(reports_checked="2026-12-04T12:01:00Z", forecasters_checked=None)
    )
    assert PartId.NOTES not in split.parts
    assert split.held == {
        PartId.NOTES: (
            "the notes were last checked 2026-12-04T12:01:00+00:00, 12.3 h before the "
            "estimate: the notes job failed or read nothing, and the old notes were used"
        )
    }


def test_notes_with_one_file_checked_this_run_are_this_runs() -> None:
    split = split_refresh(golden_files(reports_checked="2026-12-04T12:01:00Z"))
    assert split.parts[PartId.NOTES][PartField.REFRESHED_UTC] == "2026-12-05T00:02:10+00:00"


def test_notes_never_checked_write_no_notes_part() -> None:
    split = split_refresh(golden_files(reports_checked=None, forecasters_checked=None))
    assert split.held == {PartId.NOTES: "neither notes.json nor forecasters.json has a checked_utc"}


def test_a_field_in_no_part_fails_the_split() -> None:
    data = golden(DATA_FILE)
    data["snow_report"] = {}
    with pytest.raises(PartsError, match=re.escape("Splitting data.json: snow_report in no part")):
        _ = split_refresh(golden_files(data=data))


def test_a_missing_field_fails_the_split() -> None:
    forecast = golden(FORECAST_FILE)
    del forecast[RefreshField.MOUNTAIN]
    with pytest.raises(PartsError, match=re.escape("Splitting forecast.json: missing mountain")):
        _ = split_refresh(golden_files(forecast=forecast))


@pytest.mark.parametrize(
    ("value", "message"),
    [
        ("yesterday", "data.json generated_utc is not a time: 'yesterday'"),
        ("2026-12-05T00:20:41", "data.json generated_utc has no time zone"),
    ],
)
def test_a_time_that_is_not_one_fails_the_split(value: str, message: str) -> None:
    data = golden(DATA_FILE)
    data[RefreshField.GENERATED_UTC] = value
    with pytest.raises(PartsError, match=re.escape(message)):
        _ = split_refresh(golden_files(data=data))


def write_run(folder: Path, files: RefreshFiles) -> tuple[Path, Path]:
    out, state_dir = folder / "out", folder / "state"
    out.mkdir()
    state_dir.mkdir()
    for path, value in (
        (out / DATA_FILE, files.data),
        (out / FORECAST_FILE, files.forecast),
        (state_dir / NOTES_FILE, files.reports),
        (state_dir / FORECASTERS_FILE, files.forecasters),
    ):
        _ = path.write_text(json.dumps(value), encoding="utf-8")
    return out, state_dir


def test_main_writes_each_part_under_parts(tmp_path: Path) -> None:
    out, state_dir = write_run(tmp_path, golden_files())
    assert main([str(out), "--state", str(state_dir)]) == 0
    written = {part_id: read_json(out / PART_FILE[part_id]) for part_id in SPLIT_PARTS}
    assert written == split_refresh(golden_files()).parts
    assert sorted(path.name for path in (out / "parts").iterdir()) == [
        "bivouac.json",
        "estimate.json",
        "forecast.json",
        "notes.json",
    ]


def test_main_removes_a_held_parts_older_copy(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    out, state_dir = write_run(
        tmp_path, golden_files(forecast=forecast_made(dt.timedelta(hours=10)))
    )
    (out / "parts").mkdir()
    _ = (out / PART_FILE[PartId.FORECAST]).write_text("{}", encoding="utf-8")
    assert main([str(out), "--state", str(state_dir)]) == 0
    assert not (out / PART_FILE[PartId.FORECAST]).exists()
    assert not (out / PART_FILE[PartId.BIVOUAC]).exists()
    assert "Held the forecast part: forecast.json is from" in caplog.text


def test_main_fails_on_a_missing_file(tmp_path: Path, caplog: pytest.LogCaptureFixture) -> None:
    out, state_dir = write_run(tmp_path, golden_files())
    (state_dir / NOTES_FILE).unlink()
    assert main([str(out), "--state", str(state_dir)]) == 1
    assert f"Splitting the refresh in {out}" in caplog.text


def test_main_says_in_the_log_when_the_forecast_discussion_is_null(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    forecast = golden(FORECAST_FILE)
    del forecast[RefreshField.AFD]
    out, state_dir = write_run(tmp_path, golden_files(forecast=forecast))
    assert main([str(out), "--state", str(state_dir)]) == 0
    assert "the forecast part's afd is null" in caplog.text


# ADR-0033: with NRCS down msh-update writes no data.json. Only the estimate is
# held; the page keeps the last good one, and the rest of the refresh goes out.
def test_no_estimate_this_run_holds_only_the_estimate_part(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    out, state_dir = write_run(tmp_path, golden_files())
    (out / DATA_FILE).unlink()
    (out / "parts").mkdir()
    _ = (out / PART_FILE[PartId.ESTIMATE]).write_text("{}", encoding="utf-8")
    assert main([str(out), "--state", str(state_dir)], clock=lambda: ESTIMATE_TIME) == 0
    assert sorted(path.name for path in (out / "parts").iterdir()) == [
        "bivouac.json",
        "forecast.json",
        "notes.json",
    ]
    assert "Held the estimate part: no data.json: msh-update made no estimate" in caplog.text


def test_with_no_estimate_an_old_forecast_is_still_held() -> None:
    files = golden_files(
        data=NoEstimate(ESTIMATE_TIME), forecast=forecast_made(dt.timedelta(hours=10))
    )
    assert sorted(split_refresh(files).parts) == [PartId.NOTES]
