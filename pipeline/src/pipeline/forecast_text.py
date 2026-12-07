"""The forecast's written parts: the NWS Area Forecast Discussion and whether a base is open.

Moved from the artifact's forecast.py without changing a request or a rule.
"""

import datetime as dt
import html
import json
import re
from collections.abc import Callable
from typing import TypedDict, cast

from pipeline import forecast_fetch
from pipeline.forecast_settings import AFD_LIST, AFD_PAGE, AFD_PRODUCT, PAGE_TIMEOUT_S, PT, UTC

type JsonObject = dict[str, object]

# api.weather.gov's product fields, and the discussion's section marks.
GRAPH = "@graph"
PRODUCT_ID = "id"
PRODUCT_TEXT = "productText"
ISSUANCE_TIME = "issuanceTime"
DISCUSSION_MARK = ".DISCUSSION..."
SYNOPSIS_MARK = ".SYNOPSIS..."
# Some offices (Pendleton) write key messages instead of a synopsis.
KEY_MESSAGES_MARK = ".KEY MESSAGES..."
KEY_MESSAGE_START = re.compile(r"^\s*-\s+", re.MULTILINE)
SECTION_END = "&&"
PARAGRAPH_BREAK = re.compile(r"\n\s*\n")
MOUNTAIN_WORDS = re.compile(r"Cascade|snow level|mountain|pass level|freezing level", re.IGNORECASE)
AFD_PARAGRAPHS = 3

# The Forest Service site page: its status badge and its current-conditions note.
PAGE_ENCODING = "utf-8"
PAGE_ERRORS = "ignore"
TAG = re.compile(r"<[^>]+>")
SPACES = re.compile(r"\s+")
BADGE = re.compile(r"status__heading[^>]*>(.*?)</", re.DOTALL)
CONDITIONS = re.compile(r"quick-snapshot.*?Current Conditions</span>\s*<div>(.*?)</div>", re.DOTALL)
GATE_CLOSES = re.compile(
    r"(?:gate|road)[^.]*?clos\w*\s+(?:on\s+)?(\d{1,2})/(\d{1,2})/(\d{4})", re.IGNORECASE
)
CONDITIONS_MAX_CHARS = 600
CLOSED_WORD = "closed"
STALE_NOTE_DAYS = 180  # ignore a gate-closing note from last winter


class Discussion(TypedDict):
    issued: str
    synopsis: str
    cascades: list[str]
    url: str


class Access(TypedDict):
    open: bool | None
    badge: str | None
    conditions: str | None
    closes: str | None
    url: str
    checked_utc: str


def _section(text: str, mark: str) -> str:
    """The section after mark, up to its end; empty when the product has none."""
    if mark not in text:
        return ""
    return text.split(mark, 1)[1].split(SECTION_END, 1)[0]


def _synopsis(text: str) -> str:
    """The synopsis, or the key messages as plain sentences when there is none."""
    synopsis = _section(text, SYNOPSIS_MARK)
    if synopsis.strip():
        return " ".join(synopsis.split())
    messages = KEY_MESSAGE_START.sub("", _section(text, KEY_MESSAGES_MARK))
    return " ".join(messages.split())


def fetch_afd(office: str) -> Discussion:
    listing = cast("JsonObject", json.loads(forecast_fetch.get(AFD_LIST.format(office=office))))
    lst = cast("list[JsonObject]", listing[GRAPH])
    prod = cast(
        "JsonObject", json.loads(forecast_fetch.get(AFD_PRODUCT.format(id=lst[0][PRODUCT_ID])))
    )
    text = cast("str", prod[PRODUCT_TEXT])
    disc = _section(text, DISCUSSION_MARK)
    paras = [" ".join(p.split()) for p in PARAGRAPH_BREAK.split(disc) if p.strip()]
    keep = [p for p in paras if MOUNTAIN_WORDS.search(p)]
    return {
        "issued": cast("str", prod[ISSUANCE_TIME]),
        "synopsis": _synopsis(text),
        "cascades": keep[:AFD_PARAGRAPHS],
        "url": AFD_PAGE.format(office=office),
    }


def _text(fragment: str) -> str:
    return html.unescape(SPACES.sub(" ", TAG.sub(" ", fragment))).strip()


def _closes(cond: str | None) -> dt.date | None:
    if not cond:
        return None
    g = GATE_CLOSES.search(cond)
    if not g:
        return None
    return dt.date(int(g.group(3)), int(g.group(1)), int(g.group(2)))


def fetch_access(url: str, clock: Callable[[], dt.datetime]) -> Access:
    """Is the base open (Climbers Bivouac)? Read the Forest Service site status and note.

    Open = the status badge doesn't say closed AND any gate-closing date in the
    conditions note hasn't passed (the page isn't always updated promptly).
    """
    page = forecast_fetch.get(url, timeout=PAGE_TIMEOUT_S).decode(PAGE_ENCODING, PAGE_ERRORS)
    m = BADGE.search(page)
    badge = _text(m.group(1)) if m else None
    c = CONDITIONS.search(page)
    cond = (_text(c.group(1))[:CONDITIONS_MAX_CHARS] or None) if c else None
    today = clock().astimezone(PT).date()
    closes = _closes(cond)
    if badge is None:
        is_open = None
    else:
        gate_shut = bool(closes and 0 <= (today - closes).days < STALE_NOTE_DAYS)
        is_open = CLOSED_WORD not in badge.lower() and not gate_shut
    return {
        "open": is_open,
        "badge": badge,
        "conditions": cond,
        "closes": closes.isoformat() if closes else None,
        "url": url,
        "checked_utc": clock().astimezone(UTC).replace(microsecond=0).isoformat(),
    }
