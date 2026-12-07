"""Turn a fetched written source into the text Claude reads, and its hash."""

import datetime as dt
import hashlib
from dataclasses import dataclass

from pipeline.json_shape import as_list, as_object, as_str, field, parse_json
from pipeline.mountain import NoteSource, SourceKind, TextWindow
from pipeline.scrape import markup_text, page_text
from pipeline.settings import (
    BLOG_TITLE_MAX_CHARS,
    FEED_LINK_ALTERNATE,
    SOURCE_TEXT_MAX_CHARS,
    FeedField,
)
from pipeline.web import SourceError

ISO_DATE_LENGTH = 10


@dataclass(frozen=True)
class SourceText:
    """What one source says this run: the text sent to Claude, and the link."""

    text: str
    link: str
    title: str | None = None
    posted: str | None = None


def read_source(spec: NoteSource, body: bytes) -> SourceText:
    match spec.kind:
        case SourceKind.PAGE:
            return _read_page(spec, body)
        case SourceKind.BLOG_FEED:
            return _read_blog_feed(spec, body)


def content_hash(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def _read_page(spec: NoteSource, body: bytes) -> SourceText:
    text = page_text(body.decode("utf-8", "replace"))
    if spec.window is not None:
        text = _cut_to_window(text, spec.window, spec.fetch_url)
    if not text:
        raise SourceError(f"Reading {spec.fetch_url}: the page has no text")
    return SourceText(text=text[:SOURCE_TEXT_MAX_CHARS], link=spec.link_prefix)


def _cut_to_window(text: str, window: TextWindow, url: str) -> str:
    start = text.find(window.start)
    if start < 0:
        raise SourceError(f"Reading {url}: no {window.start!r} in the page text")
    ends = [index for end in window.ends if (index := text.find(end, start)) >= 0]
    if not ends:
        raise SourceError(f"Reading {url}: none of {window.ends!r} after {window.start!r}")
    return text[start : min(ends)].strip()


def _read_blog_feed(spec: NoteSource, body: bytes) -> SourceText:
    where = spec.fetch_url
    feed = as_object(field(as_object(parse_json(body, where), where), FeedField.FEED, where), where)
    entries = as_list(field(feed, FeedField.ENTRY, where), f"{where} entry")
    if not entries:
        raise SourceError(f"Reading {where}: the feed has no posts")
    entry = as_object(entries[0], f"{where} entry[0]")
    title = " ".join(_feed_value(entry, FeedField.TITLE, where).split())
    if not title or len(title) > BLOG_TITLE_MAX_CHARS:
        raise SourceError(f"Reading {where}: post title length {len(title)} out of range")
    posted = _feed_value(entry, FeedField.PUBLISHED, where)[:ISO_DATE_LENGTH]
    try:
        _ = dt.date.fromisoformat(posted)
    except ValueError as error:
        raise SourceError(f"Reading {where}: post date {posted!r} is not a date") from error
    link = _alternate_link(entry, where)
    if not link.startswith(spec.link_prefix):
        raise SourceError(f"Reading {where}: post link {link!r} is not under {spec.link_prefix}")
    content = markup_text(_feed_value(entry, FeedField.CONTENT, where))
    text = f"Title: {title}\nPosted: {posted}\n\n{content}"
    return SourceText(text=text[:SOURCE_TEXT_MAX_CHARS], link=link, title=title, posted=posted)


def _feed_value(entry: dict[str, object], name: str, where: str) -> str:
    holder = as_object(field(entry, name, where), f"{where} {name}")
    return as_str(field(holder, FeedField.VALUE, where), f"{where} {name}")


def _alternate_link(entry: dict[str, object], where: str) -> str:
    for item in as_list(field(entry, FeedField.LINK, where), f"{where} link"):
        link = as_object(item, f"{where} link")
        if link.get(FeedField.REL) == FEED_LINK_ALTERNATE:
            return as_str(field(link, FeedField.HREF, where), f"{where} link href")
    raise SourceError(f"Reading {where}: the post has no {FEED_LINK_ALTERNATE} link")
