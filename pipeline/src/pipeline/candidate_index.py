"""Where each field sits in a GRIB file, read from the index beside the file.

Two index formats, both one line per message (candidate_settings.py):

    NOAA's .idx:     74:80095900:d=2026122012:TMP:2 m above ground:84 hour fcst:
    ECMWF's .index:  {"param": "2t", "levtype": "sfc", "_offset": 896851, "_length": 316746, ...}

A .idx line gives only where its message starts, so the message runs to the
next line's start, and the last message to the end of the file.
"""

from dataclasses import dataclass
from itertools import pairwise

from pipeline.candidate_settings import (
    IDX_COLUMNS,
    IDX_RUN_TOTAL_PREFIX,
    IDX_SEPARATOR,
    EcmwfIndexField,
    FieldKey,
    IndexFormat,
)
from pipeline.json_shape import as_int, as_object, as_str, field, parse_json
from pipeline.web import SourceError


@dataclass(frozen=True)
class ByteRange:
    """A message's bytes in its file. `length` None means from `offset` to the end."""

    offset: int
    length: int | None


@dataclass(frozen=True)
class IndexEntry:
    key: FieldKey
    span: ByteRange


def parse_index(text: str, index_format: IndexFormat, where: str) -> list[IndexEntry]:
    """Every message an index lists; `where` names the index in an error."""
    lines = [
        (number, line) for number, line in enumerate(text.splitlines(), start=1) if line.strip()
    ]
    if not lines:
        raise SourceError(f"Reading {where}: the index is empty")
    if index_format is IndexFormat.ECMWF:
        return [_ecmwf_entry(line, f"{where} line {number}") for number, line in lines]
    return _idx_entries(lines, where)


def find_field(entries: list[IndexEntry], key: FieldKey) -> ByteRange | None:
    """The bytes of the first message with this name and level, or None when the index has none."""
    return next((entry.span for entry in entries if entry.key == key), None)


def _ecmwf_entry(line: str, where: str) -> IndexEntry:
    entry = as_object(parse_json(line, where), where)
    return IndexEntry(
        FieldKey(
            name=as_str(field(entry, EcmwfIndexField.PARAM, where), where),
            level=as_str(field(entry, EcmwfIndexField.LEVTYPE, where), where),
        ),
        ByteRange(
            offset=as_int(field(entry, EcmwfIndexField.OFFSET, where), where),
            length=as_int(field(entry, EcmwfIndexField.LENGTH, where), where),
        ),
    )


def _idx_entries(lines: list[tuple[int, str]], where: str) -> list[IndexEntry]:
    starts = [_idx_line(line, f"{where} line {number}") for number, line in lines]
    # Lines of one message (a wind's two parts) share a start, so a message
    # ends at the next start that is further on.
    offsets = sorted({offset for _key, offset in starts})
    lengths: dict[int, int | None] = {start: end - start for start, end in pairwise(offsets)}
    lengths[offsets[-1]] = None
    return [IndexEntry(key, ByteRange(offset, lengths[offset])) for key, offset in starts]


def _idx_line(line: str, where: str) -> tuple[FieldKey, int]:
    columns = line.split(IDX_SEPARATOR)
    if len(columns) < IDX_COLUMNS:
        raise SourceError(f"Reading {where}: expected {IDX_COLUMNS} columns, got {line!r}")
    _number, offset, _run, variable, level, step = columns[:IDX_COLUMNS]
    if not offset.isdecimal():
        raise SourceError(f"Reading {where}: expected a byte offset, got {offset!r}")
    run_total = step.startswith(IDX_RUN_TOTAL_PREFIX)
    return FieldKey(variable, level, run_total=run_total), int(offset)
