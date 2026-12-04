"""The notes state files: notes.json, forecasters.json and source_hashes.json.

Their shapes are the old page's, so forecast.py, update.py and the page read
them unchanged:

    notes.json        {"checked_utc": ..., "marble": [note], "lonebutte": [note]}
    forecasters.json  {"checked_utc": ..., "items": [note]}
    note              {"source", "url", "date", "text"} plus "who" for forecasters
"""

import json
from dataclasses import dataclass
from pathlib import Path

from pipeline.json_shape import JsonObject, as_list, as_object, as_str, field, read_json
from pipeline.settings import (
    CHECKED_UTC,
    NOTE_LISTS,
    SOURCE_HASHES_FILE,
    NoteField,
    NoteFile,
    NoteList,
)


@dataclass(frozen=True)
class WrittenNote:
    source: str
    url: str
    date: str
    text: str
    who: str | None = None


@dataclass(frozen=True)
class NotesFile:
    checked_utc: str | None
    lists: dict[NoteList, tuple[WrittenNote, ...]]


def note_from_json(value: object, where: str) -> WrittenNote:
    raw = as_object(value, where)
    who = raw.get(NoteField.WHO)
    return WrittenNote(
        source=as_str(field(raw, NoteField.SOURCE, where), f"{where}.source"),
        url=as_str(field(raw, NoteField.URL, where), f"{where}.url"),
        date=as_str(field(raw, NoteField.DATE, where), f"{where}.date"),
        text=as_str(field(raw, NoteField.TEXT, where), f"{where}.text"),
        who=None if who is None else as_str(who, f"{where}.who"),
    )


def note_to_json(note: WrittenNote) -> JsonObject:
    out: JsonObject = {NoteField.SOURCE: note.source}
    if note.who is not None:
        out[NoteField.WHO] = note.who
    out[NoteField.DATE] = note.date
    out[NoteField.URL] = note.url
    out[NoteField.TEXT] = note.text
    return out


def read_notes_file(state_dir: Path, note_file: NoteFile) -> NotesFile:
    path = state_dir / note_file
    if not path.exists():
        return NotesFile(checked_utc=None, lists=dict.fromkeys(NOTE_LISTS[note_file], ()))
    raw = as_object(read_json(path), str(path))
    checked = raw.get(CHECKED_UTC)
    lists: dict[NoteList, tuple[WrittenNote, ...]] = {}
    for key in NOTE_LISTS[note_file]:
        items = as_list(raw.get(key, []), f"{path}.{key}")
        lists[key] = tuple(
            note_from_json(item, f"{path}.{key}[{index}]") for index, item in enumerate(items)
        )
    return NotesFile(
        checked_utc=None if checked is None else as_str(checked, f"{path}.{CHECKED_UTC}"),
        lists=lists,
    )


def write_notes_file(state_dir: Path, note_file: NoteFile, notes: NotesFile) -> None:
    out: JsonObject = {}
    if notes.checked_utc is not None:
        out[CHECKED_UTC] = notes.checked_utc
    for key in NOTE_LISTS[note_file]:
        out[key] = [note_to_json(note) for note in notes.lists[key]]
    write_json(state_dir / note_file, out)


def read_source_hashes(state_dir: Path) -> dict[str, str]:
    path = state_dir / SOURCE_HASHES_FILE
    if not path.exists():
        return {}
    raw = as_object(read_json(path), str(path))
    return {key: as_str(value, f"{path}.{key}") for key, value in raw.items()}


def write_source_hashes(state_dir: Path, hashes: dict[str, str]) -> None:
    write_json(state_dir / SOURCE_HASHES_FILE, dict(sorted(hashes.items())))


def write_json(path: Path, value: object) -> None:
    text = json.dumps(value, ensure_ascii=False, indent=1) + "\n"
    temporary = path.with_suffix(path.suffix + ".tmp")
    _ = temporary.write_text(text, encoding="utf-8")
    _ = temporary.replace(path)
