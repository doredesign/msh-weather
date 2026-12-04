"""Refresh the written notes: one Claude summary per changed source.

For each of the four sources in settings.NOTE_SOURCES: fetch it, take the
text, and compare its hash with state/source_hashes.json. Only a changed
source is sent to Claude, and only a reply that passes note_check replaces
the stored note. Anything that fails keeps the old note and the run goes on;
the exit status is nonzero so the run's log shows which source failed.

    msh-notes --state state            refresh state/notes.json and forecasters.json
    msh-notes --state state --dry-run  fetch and hash only: no Claude, nothing written
"""

import argparse
import datetime as dt
import logging
import os
import time
from collections.abc import Callable
from dataclasses import dataclass, replace
from enum import StrEnum
from functools import partial
from pathlib import Path

from pipeline import llm
from pipeline.json_shape import ShapeError
from pipeline.note_check import NoteRejectedError, check_reply
from pipeline.note_store import (
    NotesFile,
    WrittenNote,
    read_notes_file,
    read_source_hashes,
    write_notes_file,
    write_source_hashes,
)
from pipeline.settings import (
    API_KEY_ENV,
    CLAUDE_MODEL_ENV,
    DEFAULT_CLAUDE_MODEL,
    LENGTH_RULE,
    NOTE_LISTS,
    NOTE_SOURCES,
    PACIFIC,
    SUMMARY_RULES,
    NoteFile,
    NoteList,
    NoteSource,
    SourceKind,
)
from pipeline.sources import SourceText, content_hash, read_source
from pipeline.web import SourceError, fetch_bytes

log = logging.getLogger("notes")

type Fetch = Callable[[str], bytes]
type Summarize = Callable[[str, str], str]
type Reading = SourceText | str
"""A source's text this run, or why it could not be read."""

SENTENCE_ENDS = (".", "?", "!")
PAGE_CLOSE = "</page>"


class Outcome(StrEnum):
    UNCHANGED = "unchanged"
    CHANGED = "changed"
    UPDATED = "updated"
    KEPT_NEWER = "kept the stored note, which is newer"
    FAILED = "failed"


@dataclass(frozen=True)
class NotesState:
    files: dict[NoteFile, NotesFile]
    hashes: dict[str, str]


@dataclass(frozen=True)
class SourceResult:
    spec: NoteSource
    outcome: Outcome
    detail: str = ""
    note: WrittenNote | None = None
    text_hash: str | None = None


def read_all_sources(fetch: Fetch, specs: tuple[NoteSource, ...]) -> dict[str, Reading]:
    readings: dict[str, Reading] = {}
    for spec in specs:
        started = time.monotonic()
        try:
            readings[spec.key] = read_source(spec, fetch(spec.fetch_url))
        except (SourceError, ShapeError) as error:
            readings[spec.key] = str(error)
        log.info("Read %s in %.1f s", spec.key, time.monotonic() - started)
    return readings


def summarize_source(
    spec: NoteSource,
    reading: SourceText,
    summarize: Summarize,
    today: dt.date,
) -> WrittenNote:
    """One Claude request for one source, checked; raises on any failure."""
    page = reading.text.replace(PAGE_CLOSE, "")
    user = f'Today is {today.isoformat()}.\n\n<page url="{reading.link}">\n{page}\n{PAGE_CLOSE}'
    length = LENGTH_RULE.format(max_chars=spec.max_chars)
    system = f"{SUMMARY_RULES}\n\n{spec.brief}\n\n{length}"
    reply = check_reply(summarize(system, user), spec, today)
    if spec.kind is SourceKind.BLOG_FEED and reading.title is not None:
        end = "" if reading.title.endswith(SENTENCE_ENDS) else "."
        text = f"Latest post: \u201c{reading.title}{end}\u201d {reply.text}"
        return WrittenNote(spec.source, reading.link, reading.posted or reply.date, text, spec.who)
    return WrittenNote(spec.source, reading.link, reply.date, reply.text, spec.who)


def refresh_source(
    spec: NoteSource,
    reading: Reading,
    stored: WrittenNote | None,
    context: tuple[dict[str, str], Summarize | None, dt.date],
) -> SourceResult:
    hashes, summarize, today = context
    if isinstance(reading, str):
        return SourceResult(spec, Outcome.FAILED, reading)
    text_hash = content_hash(reading.text)
    if hashes.get(spec.key) == text_hash:
        return SourceResult(spec, Outcome.UNCHANGED)
    if summarize is None:
        return SourceResult(spec, Outcome.CHANGED, f"{len(reading.text)} characters")
    try:
        note = summarize_source(spec, reading, summarize, today)
    except (llm.SummaryError, NoteRejectedError) as error:
        return SourceResult(spec, Outcome.FAILED, str(error))
    if stored is not None and note.date < stored.date:
        return SourceResult(spec, Outcome.KEPT_NEWER, note.date, text_hash=text_hash)
    return SourceResult(spec, Outcome.UPDATED, note.date, note=note, text_hash=text_hash)


def stored_note(state: NotesState, spec: NoteSource) -> WrittenNote | None:
    notes = state.files[spec.note_file].lists[spec.note_list]
    return next((note for note in notes if note.source == spec.source), None)


def apply_results(state: NotesState, results: list[SourceResult], checked_utc: str) -> NotesState:
    hashes = dict(state.hashes)
    for result in results:
        if result.text_hash is not None:
            hashes[result.spec.key] = result.text_hash
    files = {
        note_file: _rebuild_file(state, note_file, results, checked_utc) for note_file in NOTE_LISTS
    }
    return NotesState(files=files, hashes=hashes)


def _rebuild_file(
    state: NotesState,
    note_file: NoteFile,
    results: list[SourceResult],
    checked_utc: str,
) -> NotesFile:
    """Each list holds its sources' notes in settings order; anything else is dropped."""
    lists: dict[NoteList, tuple[WrittenNote, ...]] = {}
    for note_list in NOTE_LISTS[note_file]:
        notes = (
            result.note or stored_note(state, result.spec)
            for result in results
            if result.spec.note_file is note_file and result.spec.note_list is note_list
        )
        lists[note_list] = tuple(note for note in notes if note is not None)
    read_any = any(
        result.spec.note_file is note_file and result.outcome is not Outcome.FAILED
        for result in results
    )
    old = state.files[note_file]
    return replace(old, lists=lists, checked_utc=checked_utc if read_any else old.checked_utc)


def refresh(
    state: NotesState,
    readings: dict[str, Reading],
    summarize: Summarize | None,
    now: dt.datetime,
) -> tuple[NotesState, list[SourceResult]]:
    """Pure: the new state and what happened to each source. No Claude when summarize is None."""
    today = now.astimezone(PACIFIC).date()
    context = (state.hashes, summarize, today)
    results = [
        refresh_source(spec, readings[spec.key], stored_note(state, spec), context)
        for spec in NOTE_SOURCES
    ]
    checked_utc = now.astimezone(dt.UTC).strftime("%Y-%m-%dT%H:%M:%SZ")
    return apply_results(state, results, checked_utc), results


def read_state(state_dir: Path) -> NotesState:
    return NotesState(
        files={note_file: read_notes_file(state_dir, note_file) for note_file in NOTE_LISTS},
        hashes=read_source_hashes(state_dir),
    )


def write_state(state_dir: Path, state: NotesState) -> None:
    for note_file, notes in state.files.items():
        write_notes_file(state_dir, note_file, notes)
    write_source_hashes(state_dir, state.hashes)


def make_summarizer(environ: dict[str, str]) -> Summarize:
    api_key = environ.get(API_KEY_ENV, "")
    if not api_key:
        raise SystemExit(f"notes: {API_KEY_ENV} is not set; use --dry-run to fetch only")
    model = environ.get(CLAUDE_MODEL_ENV) or DEFAULT_CLAUDE_MODEL
    log.info("Summarizing changed sources with %s", model)
    return partial(llm.request_summary, llm.make_client(api_key), model)


def report(results: list[SourceResult]) -> int:
    for result in results:
        level = logging.WARNING if result.outcome is Outcome.FAILED else logging.INFO
        log.log(level, "%s: %s %s", result.spec.key, result.outcome.value, result.detail)
    return 1 if any(result.outcome is Outcome.FAILED for result in results) else 0


def main(argv: list[str] | None = None) -> int:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    parser = argparse.ArgumentParser(prog="msh-notes", description=__doc__)
    _ = parser.add_argument("--state", type=Path, required=True, help="the state/ folder")
    _ = parser.add_argument("--dry-run", action="store_true", help="fetch and hash only")
    args = parser.parse_args(argv)
    state_dir = Path(str(args.state))  # pyright: ignore[reportAny]
    dry_run = bool(args.dry_run)  # pyright: ignore[reportAny]
    summarize = None if dry_run else make_summarizer(dict(os.environ))
    state = read_state(state_dir)
    readings = read_all_sources(fetch_bytes, NOTE_SOURCES)
    new_state, results = refresh(state, readings, summarize, dt.datetime.now(dt.UTC))
    if not dry_run:
        write_state(state_dir, new_state)
    return report(results)
