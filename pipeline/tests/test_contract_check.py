"""The data contract's check on each part (plan 11, stage C), on the golden refresh's parts."""

import gzip
import json
import logging
from pathlib import Path
from typing import cast

import pytest
from jsonschema import Draft202012Validator

from pipeline.contract_check import (
    MAX_LISTED,
    MISSING,
    WARNING_ANNOTATION,
    WHOLE_PART,
    Mismatch,
    PartsChecked,
    all_held_problems,
    annotate_stdout,
    check_and_hold_parts,
    check_part,
    check_parts,
    field_path,
    hold_parts,
    read_schema,
    schema_path,
)
from pipeline.json_shape import JsonObject, ShapeError, as_object, parse_json, read_json
from pipeline.parts import RefreshFiles, split_refresh, write_parts
from pipeline.parts_settings import CHECKED_PARTS, PART_FILE, SPLIT_PARTS, PartId
from pipeline.settings import DATA_FILE, FORECAST_FILE, FORECASTERS_FILE, NOTES_FILE

GOLDEN = Path(__file__).parent / "fixtures" / "golden"
STATE = Path(__file__).parent / "fixtures" / "state"
REFERENCE = Path(__file__).parents[2] / "reference" / "artifact-2026-12-02"
# A real stations part, kept with the page's test data (src/lib/testing/refreshParts.ts).
STATIONS_PART = (
    Path(__file__).parents[2] / "src" / "lib" / "testing" / "stations-2026-12-20.json.gz"
)
# The golden refresh's notes, checked by the notes job a few minutes before it.
NOTES_CHECKED_UTC = "2026-12-05T00:02:10Z"

type Json = dict[str, object]


def golden(name: str) -> JsonObject:
    with gzip.open(GOLDEN / f"{name}.gz", "rt", encoding="utf-8") as file:
        return cast("JsonObject", json.load(file))


def state(name: str) -> JsonObject:
    notes = cast("JsonObject", read_json(STATE / name))
    return notes | {"checked_utc": NOTES_CHECKED_UTC}


def golden_parts() -> dict[PartId, JsonObject]:
    """The golden refresh split by msh-parts' own rules."""
    files = RefreshFiles(
        data=golden(DATA_FILE),
        forecast=golden(FORECAST_FILE),
        reports=state(NOTES_FILE),
        forecasters=state(FORECASTERS_FILE),
    )
    return split_refresh(files).parts


def node(value: object, *path: str) -> Json:
    """The object at path, the same object, so a test can change it."""
    current = value
    for step in path:
        current = cast("Json", current)[step]
    return cast("Json", current)


def estimate_with(change: str, value: object) -> JsonObject:
    estimate = golden_parts()[PartId.ESTIMATE]
    node(estimate, "parks", "marble")[change] = value
    return estimate


ESTIMATE_SCHEMA = read_schema(PartId.ESTIMATE)


@pytest.mark.parametrize("part", SPLIT_PARTS)
def test_each_golden_part_fits_the_contract(part: PartId) -> None:
    assert check_part(golden_parts()[part], read_schema(part)) == ()


def test_the_old_pages_saved_files_fit_once_split() -> None:
    data = cast("JsonObject", read_json(REFERENCE / DATA_FILE))
    forecast = cast("JsonObject", read_json(REFERENCE / FORECAST_FILE))
    files = RefreshFiles(
        data=data,
        forecast=forecast,
        reports=cast("JsonObject", data["notes"]),
        forecasters=cast("JsonObject", forecast["forecasters"]),
    )
    parts = split_refresh(files).parts
    assert sorted(parts) == sorted(SPLIT_PARTS)
    mismatches = {part: check_part(body, read_schema(part)) for part, body in parts.items()}
    assert mismatches == dict.fromkeys(parts, ())


@pytest.mark.parametrize("part", CHECKED_PARTS)
def test_each_schema_is_a_json_schema(part: PartId) -> None:
    Draft202012Validator.check_schema(read_schema(part))
    assert schema_path(part).name == f"{part}.schema.json"


def test_a_null_where_none_is_allowed_is_named() -> None:
    assert check_part(estimate_with("name", None), ESTIMATE_SCHEMA) == (
        Mismatch("parks.marble.name", "null", "None is not of type 'string'"),
    )


def test_a_missing_field_is_named_by_its_own_path() -> None:
    estimate = golden_parts()[PartId.ESTIMATE]
    del node(estimate, "parks", "lonebutte")["series"]
    del node(estimate, "parks", "lonebutte")["now"]
    assert [str(mismatch) for mismatch in check_part(estimate, ESTIMATE_SCHEMA)] == [
        "parks.lonebutte.now: a field the contract requires (found missing)",
        "parks.lonebutte.series: a field the contract requires (found missing)",
    ]


def test_a_wrong_type_is_named_with_its_value() -> None:
    assert check_part(estimate_with("now", "12"), ESTIMATE_SCHEMA) == (
        Mismatch("parks.marble.now", '"12"', "'12' is not valid under any of the given schemas"),
    )


def test_an_unknown_verdict_is_named_with_its_value() -> None:
    (mismatch,) = check_part(estimate_with("verdict", "epic"), ESTIMATE_SCHEMA)
    assert mismatch.path == "parks.marble.verdict"
    assert mismatch.found == '"epic"'
    assert mismatch.problem.startswith("'epic' is not one of ['good', 'fair', 'thin', 'bare'")


def test_a_field_the_contract_does_not_name_is_refused() -> None:
    (mismatch,) = check_part(estimate_with("depth_ft", 3), ESTIMATE_SCHEMA)
    assert mismatch.path == "parks.marble"
    assert "'depth_ft' was unexpected" in mismatch.problem


def test_a_long_value_is_cut_short() -> None:
    (mismatch,) = check_part(estimate_with("name", ["x" * 200]), ESTIMATE_SCHEMA)
    assert mismatch.found.endswith("...")
    assert len(mismatch.found) < 100


def test_the_whole_part_is_named_when_it_is_not_an_object() -> None:
    (mismatch,) = check_part([], ESTIMATE_SCHEMA)
    assert mismatch.path == WHOLE_PART
    assert field_path("$") == WHOLE_PART
    assert field_path("$.parks.marble.series[3][1]") == "parks.marble.series[3][1]"


def write_golden_parts(out_dir: Path) -> None:
    split = split_refresh(
        RefreshFiles(
            data=golden(DATA_FILE),
            forecast=golden(FORECAST_FILE),
            reports=state(NOTES_FILE),
            forecasters=state(FORECASTERS_FILE),
        )
    )
    write_parts(out_dir, split)


def spoil(out_dir: Path, part: PartId, text: str) -> None:
    _ = (out_dir / PART_FILE[part]).write_text(text, encoding="utf-8")


def spoil_new(out_dir: Path, part: PartId, text: str) -> None:
    """The same, for a part whose folder may not be there yet."""
    (out_dir / PART_FILE[part]).parent.mkdir(parents=True, exist_ok=True)
    spoil(out_dir, part, text)


def test_a_part_that_does_not_fit_is_held_and_named(tmp_path: Path) -> None:
    write_golden_parts(tmp_path)
    bivouac = golden_parts()[PartId.BIVOUAC]
    node(bivouac, "access", "bivouac")["open"] = "maybe"
    spoil(tmp_path, PartId.BIVOUAC, json.dumps(bivouac))
    lines: list[str] = []
    assert check_and_hold_parts(tmp_path, annotate=lines.append) == []
    assert not (tmp_path / PART_FILE[PartId.BIVOUAC]).exists()
    assert all((tmp_path / PART_FILE[part]).exists() for part in SPLIT_PARTS[:3])
    (line,) = lines
    assert line.startswith(f"{WARNING_ANNOTATION}Held the bivouac part: it does not fit")
    assert "its last good copy stays live" in line
    assert "access.bivouac.open: 'maybe' is not valid under any of the given schemas" in line
    assert '(found "maybe")' in line


def test_a_part_that_is_not_json_the_page_can_read_is_held(tmp_path: Path) -> None:
    write_golden_parts(tmp_path)
    estimate = (tmp_path / PART_FILE[PartId.ESTIMATE]).read_text(encoding="utf-8")
    spoil(tmp_path, PartId.ESTIMATE, estimate.replace('"now":', '"now":NaN,"was":', 1))
    spoil(tmp_path, PartId.NOTES, "{")
    checked = check_parts(tmp_path)
    assert sorted(checked.held) == [PartId.ESTIMATE, PartId.NOTES]
    assert "NaN is not a number the page can read" in str(checked.held[PartId.ESTIMATE][0])
    assert "not valid JSON" in str(checked.held[PartId.NOTES][0])


def test_the_run_fails_when_every_part_is_held(tmp_path: Path) -> None:
    write_golden_parts(tmp_path)
    for part in SPLIT_PARTS:
        spoil(tmp_path, part, "[]")
    lines: list[str] = []
    problems = check_and_hold_parts(tmp_path, annotate=lines.append)
    named = "(bivouac, estimate, forecast, notes)"
    assert problems == [
        f"every part this run produced fails the data contract {named}; nothing to publish"
    ]
    assert len(lines) == len(SPLIT_PARTS)
    assert not (tmp_path / "parts").exists() or not any((tmp_path / "parts").iterdir())


def test_a_part_msh_parts_held_is_neither_passed_nor_held(tmp_path: Path) -> None:
    write_golden_parts(tmp_path)
    (tmp_path / PART_FILE[PartId.NOTES]).unlink()
    checked = check_parts(tmp_path)
    assert checked == PartsChecked(
        passed=(PartId.ESTIMATE, PartId.FORECAST, PartId.BIVOUAC), held={}
    )
    assert all_held_problems(checked) == []


# Plan 14: the stations part is written by its own step and checked with the
# rest; a part may have a rule its schema cannot say, applied once it fits.
def stations_part() -> JsonObject:
    """A real stations part, made by msh-stations' code from NRCS's answers of 2026-12-20."""
    return as_object(
        parse_json(gzip.decompress(STATIONS_PART.read_bytes()), str(STATIONS_PART)),
        str(STATIONS_PART),
    )


def never_asked(part: object) -> tuple[Mismatch, ...]:
    pytest.fail(f"the rule was asked about a part that does not fit its schema: {part!r}")


def refuse_everything(_: object) -> tuple[Mismatch, ...]:
    return (Mismatch("stations.jl.hourly.depth", "2 values", "expected 3 values"),)


def test_the_stations_part_is_checked_with_the_parts_msh_parts_wrote(tmp_path: Path) -> None:
    write_golden_parts(tmp_path)
    spoil_new(tmp_path, PartId.STATIONS, json.dumps(stations_part()))
    assert check_parts(tmp_path).passed == CHECKED_PARTS
    broken = stations_part()
    del node(broken, "stations")["sp"]
    spoil(tmp_path, PartId.STATIONS, json.dumps(broken))
    lines: list[str] = []
    assert check_and_hold_parts(tmp_path, annotate=lines.append) == []
    assert not (tmp_path / PART_FILE[PartId.STATIONS]).exists()
    (line,) = lines
    assert line.startswith(f"{WARNING_ANNOTATION}Held the stations part: it does not fit")
    assert "stations.sp: a field the contract requires (found missing)" in line


def test_a_part_that_fits_its_schema_and_breaks_its_rule_is_held(tmp_path: Path) -> None:
    write_golden_parts(tmp_path)
    spoil_new(tmp_path, PartId.STATIONS, json.dumps(stations_part()))
    lines: list[str] = []
    rules = {PartId.STATIONS: refuse_everything}
    assert check_and_hold_parts(tmp_path, annotate=lines.append, rules=rules) == []
    assert not (tmp_path / PART_FILE[PartId.STATIONS]).exists()
    assert all((tmp_path / PART_FILE[part]).exists() for part in SPLIT_PARTS)
    (line,) = lines
    assert "Held the stations part" in line
    assert "stations.jl.hourly.depth: expected 3 values (found 2 values)" in line


def test_a_rule_is_not_asked_about_a_part_that_does_not_fit_its_schema(tmp_path: Path) -> None:
    spoil_new(tmp_path, PartId.STATIONS, "{}")
    checked = check_parts(tmp_path, rules={PartId.STATIONS: never_asked})
    assert [mismatch.path for mismatch in checked.held[PartId.STATIONS]] == [
        "daily_from",
        "hourly_from_utc",
        "refreshed_utc",
        "stations",
    ]


def test_no_parts_at_all_is_a_warning_not_a_failure(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    with caplog.at_level(logging.WARNING):
        assert check_and_hold_parts(tmp_path, annotate=pytest.fail) == []
    assert "No parts in" in caplog.text


def test_a_missing_contract_fails_the_check(tmp_path: Path) -> None:
    write_golden_parts(tmp_path)
    problems = check_and_hold_parts(tmp_path, schemas_dir=tmp_path / "nowhere")
    assert len(problems) == 1
    assert problems[0].startswith(f"Reading the data contract in {tmp_path / 'nowhere'}")


def test_a_schema_that_is_not_a_json_schema_is_refused(tmp_path: Path) -> None:
    _ = (tmp_path / "estimate.schema.json").write_text('{"type": 12}', encoding="utf-8")
    with pytest.raises(ShapeError, match="not a JSON Schema"):
        _ = read_schema(PartId.ESTIMATE, tmp_path)


def test_a_held_part_lists_at_most_eight_mismatches(tmp_path: Path) -> None:
    write_golden_parts(tmp_path)
    estimate = golden_parts()[PartId.ESTIMATE]
    series = cast("list[list[object]]", node(estimate, "parks", "marble")["series"])
    node(estimate, "parks", "marble")["series"] = [[day, "deep"] for day, _ in series[:10]]
    spoil(tmp_path, PartId.ESTIMATE, json.dumps(estimate))
    lines: list[str] = []
    _ = check_and_hold_parts(tmp_path, annotate=lines.append)
    assert lines[0].count("is not of type 'number'") == MAX_LISTED
    assert lines[0].endswith("; and 2 more")


def test_hold_parts_logs_each_part_that_fits(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    with caplog.at_level(logging.INFO):
        hold_parts(tmp_path, PartsChecked(passed=(PartId.ESTIMATE,), held={}), pytest.fail)
    assert "The estimate part fits the data contract" in caplog.text


def test_annotations_start_their_own_line(capsys: pytest.CaptureFixture[str]) -> None:
    annotate_stdout(f"{WARNING_ANNOTATION}Held the notes part")
    assert capsys.readouterr().out == f"{WARNING_ANNOTATION}Held the notes part\n"
    assert MISSING == "missing"
