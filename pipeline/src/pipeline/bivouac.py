"""The Climbers Bivouac's status, read off the Forest Service's page (plan 11, stage D).

Moved out of forecast.py's fetch_access, which now only fetches the page, so
the reading is pure, checked in full and tested on saved pages. The patterns
are the artifact's, so a page both read alike gives the same bytes in
forecast.json (tests/test_golden.py).

Every field is a value read off the page or a null whose one meaning is
written where the field is set, for the data contract (plan 11, decision 5).
"""

import datetime as dt
import html
import re
from dataclasses import dataclass
from enum import StrEnum

# The status the page shows at the top, such as "Site Temporarily Closed".
STATUS_HEADING = re.compile(r"status__heading[^>]*>(.*?)</", re.DOTALL)
# The dated line in the page's Current Conditions box.
CONDITIONS_BOX = re.compile(
    r"quick-snapshot.*?Current Conditions</span>\s*<div>(.*?)</div>", re.DOTALL
)
# The line under the status. Since about 2026-12-17 the page has no Current
# Conditions box, and the dated line sits here instead (Q-0023). Before then
# it held a short note such as "Closed for Winter", and the box held the line.
STATUS_DETAILS = re.compile(r"status__details[^>]*>(.*?)</div>", re.DOTALL)
# "Forest Road 830 gate closes on 11/15/2026": a gate or road closing date.
CLOSING_DATE = re.compile(
    r"(?:gate|road)[^.]*?clos\w*\s+(?:on\s+)?(\d{1,2})/(\d{1,2})/(\d{4})", re.IGNORECASE
)
TAG = re.compile(r"<[^>]+>")
WHITESPACE = re.compile(r"\s+")

# Fetched text is untrusted (CLAUDE.md): a status or line holding an angle
# bracket or a control character is not plain text, so it counts as not read.
NOT_PLAIN_TEXT = re.compile(r"[<>\x00-\x1f\x7f]")
STATUS_MAX_CHARS = 80
CONDITIONS_MAX_CHARS = 600
# A status containing this word means closed, whatever else it says.
CLOSED_WORD = "closed"
# A closing date further back than this is a stale note from last winter.
GATE_NOTE_MAX_AGE_DAYS = 180


class AccessField(StrEnum):
    """forecast.json's access.<key> fields, in the order they are written."""

    OPEN = "open"
    BADGE = "badge"
    CONDITIONS = "conditions"
    CLOSES = "closes"
    URL = "url"
    CHECKED_UTC = "checked_utc"


@dataclass(frozen=True)
class BivouacReading:
    # Null when there is no status (badge is null), so whether the Bivouac is
    # open is unknown.
    is_open: bool | None
    # The page's status, such as "Site Temporarily Closed". Null when the page
    # shows no status that could be read: none, empty, over STATUS_MAX_CHARS,
    # or not plain text.
    badge: str | None
    # The Current Conditions line, cut to CONDITIONS_MAX_CHARS: the box's line,
    # or with no box (as since 2026-12-17) the line under the status. Null
    # when the page has no such line that could be read: none, empty, or not
    # plain text.
    conditions: str | None
    # Null when the conditions line names no gate or road closing date that is
    # a real day, or there is no conditions line.
    closes: dt.date | None


def page_text(fragment: str) -> str:
    """An HTML fragment as plain words: tags dropped, entities read, spaces collapsed."""
    return html.unescape(WHITESPACE.sub(" ", TAG.sub(" ", fragment))).strip()


def read_bivouac(page: str, today: dt.date) -> BivouacReading:
    """Read the status and the conditions line; today is the date in Pacific time.

    Open means the status doesn't say closed and no gate closing date in the
    conditions line has passed (the page isn't always updated promptly).
    """
    heading = STATUS_HEADING.search(page)
    badge = plain_status(page_text(heading.group(1))) if heading else None
    line = CONDITIONS_BOX.search(page) or STATUS_DETAILS.search(page)
    conditions = plain_line(page_text(line.group(1))[:CONDITIONS_MAX_CHARS]) if line else None
    closes = closing_date(conditions) if conditions else None
    if badge is None:
        is_open = None
    else:
        gate_shut = closes is not None and 0 <= (today - closes).days < GATE_NOTE_MAX_AGE_DAYS
        is_open = CLOSED_WORD not in badge.lower() and not gate_shut
    return BivouacReading(is_open=is_open, badge=badge, conditions=conditions, closes=closes)


def closing_date(conditions: str) -> dt.date | None:
    found = CLOSING_DATE.search(conditions)
    if found is None:
        return None
    month, day, year = (int(part) for part in found.groups())
    try:
        return dt.date(year, month, day)
    except ValueError:
        # A typo on the page, such as 13/45/2026: no date that can be read.
        return None


def plain_status(status: str) -> str | None:
    if len(status) > STATUS_MAX_CHARS:
        return None
    return plain_line(status)


def plain_line(line: str) -> str | None:
    if not line or NOT_PLAIN_TEXT.search(line):
        return None
    return line


def access_json(reading: BivouacReading, url: str, checked: dt.datetime) -> dict[str, object]:
    """The reading as forecast.json's access.<key>; checked is when the page was fetched."""
    return {
        AccessField.OPEN: reading.is_open,
        AccessField.BADGE: reading.badge,
        AccessField.CONDITIONS: reading.conditions,
        AccessField.CLOSES: reading.closes.isoformat() if reading.closes else None,
        AccessField.URL: url,
        AccessField.CHECKED_UTC: checked.astimezone(dt.UTC).replace(microsecond=0).isoformat(),
    }
