from pathlib import Path

import pytest

from pipeline.json_shape import ShapeError, as_list, as_object, read_json
from pipeline.note_store import (
    NotesFile,
    WrittenNote,
    read_notes_file,
    read_source_hashes,
    write_notes_file,
    write_source_hashes,
)
from pipeline.settings import FORECASTERS_LIST, NoteFile

PARK_KEYS = ("marble", "lonebutte")
FORECASTERS_KEYS = (FORECASTERS_LIST,)
REFERENCE = Path(__file__).parents[2] / "reference" / "artifact-2026-12-02"
BLOG_NOTE = WrittenNote(
    source="Cliff Mass Weather Blog",
    url="https://cliffmass.blogspot.com/2026/12/post.html",
    date="2026-12-01",
    text="Latest post: “A post.” Broader context, not a Mt St Helens forecast: wind.",
    who="Cliff Mass, UW atmospheric sciences",
)


def test_the_reference_forecasters_file_reads_in_full() -> None:
    notes = read_notes_file(REFERENCE, NoteFile.FORECASTERS, FORECASTERS_KEYS)
    assert notes.checked_utc == "2026-12-02T22:54:22Z"
    assert [note.source for note in notes.lists[FORECASTERS_LIST]] == ["Cliff Mass Weather Blog"]


def test_a_missing_file_reads_as_empty_lists(tmp_path: Path) -> None:
    notes = read_notes_file(tmp_path, NoteFile.NOTES, PARK_KEYS)
    assert notes == NotesFile(None, {"marble": (), "lonebutte": ()})


def test_write_then_read_keeps_every_field_and_the_old_shape(tmp_path: Path) -> None:
    written = NotesFile("2026-12-03T12:00:00Z", {FORECASTERS_LIST: (BLOG_NOTE,)})
    write_notes_file(tmp_path, NoteFile.FORECASTERS, written)
    assert read_notes_file(tmp_path, NoteFile.FORECASTERS, FORECASTERS_KEYS) == written
    raw = as_object(read_json(tmp_path / "forecasters.json"), "forecasters")
    assert list(raw) == ["checked_utc", "items"]
    first = as_object(as_list(raw["items"], "items")[0], "note")
    assert list(first) == ["source", "who", "date", "url", "text"]


def test_a_note_without_who_is_written_without_it(tmp_path: Path) -> None:
    note = WrittenNote("WA State Parks grooming log", "https://parks.wa.gov/x", "2026-03-16", "t")
    write_notes_file(
        tmp_path,
        NoteFile.NOTES,
        NotesFile(None, {"marble": (note,), "lonebutte": ()}),
    )
    raw = read_json(tmp_path / "notes.json")
    assert raw == {
        "marble": [{"source": note.source, "date": note.date, "url": note.url, "text": "t"}],
        "lonebutte": [],
    }


def test_a_note_missing_a_field_fails_naming_the_file(tmp_path: Path) -> None:
    _ = (tmp_path / "notes.json").write_text('{"marble": [{"source": "x"}]}', encoding="utf-8")
    with pytest.raises(ShapeError, match=r"notes\.json\.marble\[0\]: missing url"):
        _ = read_notes_file(tmp_path, NoteFile.NOTES, PARK_KEYS)


def test_source_hashes_round_trip_sorted(tmp_path: Path) -> None:
    assert read_source_hashes(tmp_path) == {}
    write_source_hashes(tmp_path, {"b": "2", "a": "1"})
    assert read_source_hashes(tmp_path) == {"a": "1", "b": "2"}
    assert (tmp_path / "source_hashes.json").read_text(encoding="utf-8").index('"a"') < 10
