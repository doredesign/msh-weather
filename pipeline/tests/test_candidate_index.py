"""The index fixtures are lines cut from real indexes fetched on 2026-12-20."""

from pathlib import Path

import pytest

from pipeline.candidate_index import ByteRange, find_field, parse_index
from pipeline.candidate_settings import (
    ECMWF_GROUND,
    ECMWF_HUMIDITY,
    GRIB_SOURCES,
    NOAA_HUMIDITY,
    NOAA_SURFACE,
    FieldKey,
    IdxLevel,
    IdxVariable,
    IndexFormat,
)
from pipeline.json_shape import ShapeError
from pipeline.source_log_settings import CandidateField, CandidateSet
from pipeline.web import SourceError

FIXTURES = Path(__file__).parent / "fixtures" / "candidates"
RRFS = next(source for source in GRIB_SOURCES if source.candidate_set == CandidateSet.RRFS)
IFS_01 = next(source for source in GRIB_SOURCES if source.candidate_set == CandidateSet.IFS_01)


def idx(name: str) -> str:
    return (FIXTURES / name).read_text(encoding="utf-8")


def test_a_noaa_message_runs_from_its_line_to_the_next_lines_start() -> None:
    entries = parse_index(idx("gfs-f144.idx.txt"), IndexFormat.WGRIB2, "gfs.idx")
    assert find_field(entries, NOAA_SURFACE) == ByteRange(405770341, 406262784 - 405770341)
    assert find_field(entries, NOAA_HUMIDITY[CandidateField.T2_C]) == ByteRange(414046279, 877292)
    assert find_field(entries, NOAA_HUMIDITY[CandidateField.TD2_C]) == ByteRange(416115898, 910577)


def test_the_last_noaa_message_runs_to_the_end_of_the_file() -> None:
    entries = parse_index(idx("gfs-f144.idx.txt"), IndexFormat.WGRIB2, "gfs.idx")
    assert entries[-1].span == ByteRange(537577281, None)


def test_the_precipitation_since_the_runs_start_is_told_from_the_last_hours() -> None:
    entries = parse_index(idx("rrfs-f084.idx.txt"), IndexFormat.WGRIB2, "rrfs.idx")
    total = find_field(entries, RRFS.fields[CandidateField.PRECIP_TOTAL_MM])
    last_hour = find_field(entries, FieldKey(IdxVariable.PRECIPITATION, IdxLevel.SURFACE))
    assert total == ByteRange(102397032, 103554167 - 102397032)
    assert last_hour == ByteRange(102140353, 102397032 - 102140353)


def test_the_freezing_height_is_the_0_c_isotherm_not_the_ground() -> None:
    entries = parse_index(idx("rrfs-f084.idx.txt"), IndexFormat.WGRIB2, "rrfs.idx")
    assert find_field(entries, RRFS.fields[CandidateField.FRZ_M]) == ByteRange(275322616, 1317003)
    assert find_field(entries, RRFS.surface) == ByteRange(29843430, 1706463)


def test_a_field_the_index_does_not_list_is_none() -> None:
    first_hour = parse_index(idx("rrfs-f000.idx.txt"), IndexFormat.WGRIB2, "rrfs.idx")
    assert find_field(first_hour, RRFS.fields[CandidateField.PRECIP_TOTAL_MM]) is None
    assert find_field(first_hour, RRFS.fields[CandidateField.T2_C]) == ByteRange(67461952, 1785143)


def test_lines_of_one_message_share_its_bytes() -> None:
    lines = [
        "1:0:d=2026122012:UGRD:10 m above ground:anl:",
        "1.2:0:d=2026122012:VGRD:10 m above ground:anl:",
        "2:500:d=2026122012:TMP:surface:anl:",
    ]
    entries = parse_index("\n".join(lines), IndexFormat.WGRIB2, "winds.idx")
    assert [entry.span for entry in entries] == [
        ByteRange(0, 500),
        ByteRange(0, 500),
        ByteRange(500, None),
    ]


def test_an_ecmwf_line_gives_its_own_offset_and_length() -> None:
    entries = parse_index(idx("ifs-0h.index"), IndexFormat.ECMWF, "ifs.index")
    assert find_field(entries, ECMWF_HUMIDITY[CandidateField.T2_C]) == ByteRange(896851, 316746)
    assert find_field(entries, ECMWF_HUMIDITY[CandidateField.TD2_C]) == ByteRange(9401841, 336428)


def test_the_ecmwf_ground_is_the_geopotential_at_the_surface_not_on_a_pressure_level() -> None:
    entries = parse_index(idx("ifs-0h.index"), IndexFormat.ECMWF, "ifs.index")
    assert find_field(entries, ECMWF_GROUND) == ByteRange(0, 896851)


def test_the_tenth_degree_file_lists_its_precipitation_and_no_ground_after_the_first_hour() -> None:
    entries = parse_index(idx("ifs01-144h-sfc.index"), IndexFormat.ECMWF, "ifs01.index")
    precipitation = find_field(entries, IFS_01.fields[CandidateField.PRECIP_TOTAL_MM])
    assert precipitation == ByteRange(45544479, 2595065)
    assert find_field(entries, IFS_01.surface) is None


def test_blank_lines_are_passed_over() -> None:
    text = "\n" + idx("rrfs-f000.idx.txt") + "\n\n"
    assert len(parse_index(text, IndexFormat.WGRIB2, "rrfs.idx")) == 8


@pytest.mark.parametrize("index_format", list(IndexFormat))
def test_an_empty_index_is_refused(index_format: IndexFormat) -> None:
    with pytest.raises(SourceError, match=r"Reading empty\.idx: the index is empty"):
        _ = parse_index(" \n", index_format, "empty.idx")


def test_a_noaa_line_with_too_few_columns_names_its_line() -> None:
    text = idx("rrfs-f000.idx.txt") + "<Error><Code>SlowDown</Code></Error>\n"
    with pytest.raises(SourceError, match=r"rrfs\.idx line 9: expected 6 columns"):
        _ = parse_index(text, IndexFormat.WGRIB2, "rrfs.idx")


def test_a_noaa_line_without_a_byte_offset_is_refused() -> None:
    text = "1:start:d=2026122012:TMP:surface:anl:\n"
    with pytest.raises(SourceError, match=r"bad\.idx line 1: expected a byte offset, got 'start'"):
        _ = parse_index(text, IndexFormat.WGRIB2, "bad.idx")


def test_an_ecmwf_line_that_is_not_json_names_its_line() -> None:
    text = idx("ifs-0h.index") + "<html>Service unavailable</html>\n"
    with pytest.raises(ShapeError, match=r"ifs\.index line 10: not valid JSON"):
        _ = parse_index(text, IndexFormat.ECMWF, "ifs.index")


def test_an_ecmwf_line_without_a_length_is_refused() -> None:
    text = '{"param": "2t", "levtype": "sfc", "_offset": 12}\n'
    with pytest.raises(ShapeError, match=r"ifs\.index line 1: missing _length"):
        _ = parse_index(text, IndexFormat.ECMWF, "ifs.index")
