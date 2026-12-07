"""Check a Claude reply before it can become a note on the page.

The source pages are written by other people, so the reply is untrusted data
(CLAUDE.md, plan 01): a fixed shape, length limits, no markup, no links, no
future dates. A reply that fails any check is rejected and the old note stays.
"""

import datetime as dt
import re
from dataclasses import dataclass

from pipeline.json_shape import ShapeError, as_object, as_str, parse_json
from pipeline.mountain import NoteSource
from pipeline.settings import NOTE_TEXT_MIN_CHARS, ReplyField

ISO_DATE = re.compile(r"\d{4}-\d{2}-\d{2}")
EARLIEST_NOTE_DATE = dt.date(2000, 1, 1)

# Markup, entities, links and control characters have no place in a note.
FORBIDDEN = (
    (re.compile(r"[<>]"), "an angle bracket"),
    (re.compile(r"&#?\w+;"), "an HTML entity"),
    (re.compile(r"(?i)https?:|www\.|\w\.(?:com|org|gov|net|us)\b"), "a link"),
    (re.compile(r"[\x00-\x08\x0b-\x1f\x7f]"), "a control character"),
)

# The page's style forbids em dashes and double dashes; a reply's dashes are
# turned into plain punctuation rather than thrown away.
DASH_REPLACEMENTS = (
    (re.compile("\\s*(?:\u2014|--)\\s*"), ", "),
    (re.compile("\u2013"), "-"),
)
WHITESPACE = re.compile(r"\s+")


class NoteRejectedError(ValueError):
    """A reply that must not reach the page."""


@dataclass(frozen=True)
class CheckedReply:
    text: str
    date: str


def check_reply(raw_reply: str, spec: NoteSource, today: dt.date) -> CheckedReply:
    where = f"Claude reply for {spec.key}"
    try:
        reply = as_object(parse_json(raw_reply, where), where)
        if set(reply) != {ReplyField.TEXT.value, ReplyField.DATE.value}:
            raise NoteRejectedError(f"{where}: fields {sorted(reply)}, expected text and date")
        text = as_str(reply[ReplyField.TEXT], f"{where}.text")
        date = as_str(reply[ReplyField.DATE], f"{where}.date")
    except ShapeError as error:
        raise NoteRejectedError(str(error)) from error
    return CheckedReply(text=check_text(text, spec, where), date=check_date(date, today, where))


def check_text(text: str, spec: NoteSource, where: str) -> str:
    cleaned = text
    for pattern, replacement in DASH_REPLACEMENTS:
        cleaned = pattern.sub(replacement, cleaned)
    cleaned = WHITESPACE.sub(" ", cleaned).strip()
    if not NOTE_TEXT_MIN_CHARS <= len(cleaned) <= spec.max_chars:
        raise NoteRejectedError(
            f"{where}: text length {len(cleaned)} outside {NOTE_TEXT_MIN_CHARS} to {spec.max_chars}"
        )
    for pattern, name in FORBIDDEN:
        if pattern.search(cleaned):
            raise NoteRejectedError(f"{where}: text contains {name}: {cleaned[:80]!r}")
    return cleaned


def check_date(date: str, today: dt.date, where: str) -> str:
    if not ISO_DATE.fullmatch(date):
        raise NoteRejectedError(f"{where}: date {date!r} is not YYYY-MM-DD")
    try:
        parsed = dt.date.fromisoformat(date)
    except ValueError as error:
        raise NoteRejectedError(f"{where}: date {date!r} is not a real date") from error
    if parsed > today:
        raise NoteRejectedError(f"{where}: date {date} is after today, {today}")
    if parsed < EARLIEST_NOTE_DATE:
        raise NoteRejectedError(f"{where}: date {date} is before {EARLIEST_NOTE_DATE}")
    return date
