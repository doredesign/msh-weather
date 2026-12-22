"""Read a reported depth out of a page's text by fixed patterns, never by Claude (plan 09).

Pure: page text and the fetch date in, a Report or the reason none could be
read out. A depth is a number with inches or feet (8", 8 in, 8 inches,
8-inch, 2 feet, 2 ft, 1.5 feet) or an amount from the fixed word tables in
report_settings ("a foot", "two feet"). Ranges, bounds, new snow and any
other amount in words are refused, as is a report with no date or a date
after the fetch. A sentence that names a SNOTEL station is passed over: its
depth is the station's, which the formula already reads from NRCS.
"""

import datetime as dt
import re
from collections.abc import Callable
from dataclasses import dataclass

from pipeline.park_depth import Report
from pipeline.report_check import ReportRejectedError, check_phrase
from pipeline.report_settings import (
    BOUNDS,
    DEPTH_WORDS,
    ENTRY_MAX_CHARS,
    INCHES_PER_FOOT,
    LOG_WINDOW_CHARS,
    NEW_SNOW_WORDS,
    NUMBER_WORDS,
    PARK_NAMES,
    PHRASE_MAX_CHARS,
    PHRASE_WORDS_AFTER,
    QUALIFIERS,
    REPORT_MAX_DEPTH_IN,
    STATION_WORDS,
    DateStyle,
    ReportPage,
)
from pipeline.settings import TextWindow


def _any_of(words: tuple[str, ...] | list[str]) -> str:
    return "|".join(re.escape(word) for word in sorted(words, key=len, reverse=True))


# A number with a unit. The lookbehind keeps "2,700 feet" and "1/2 foot" from
# reading as 700 and 2.
_NUMBER = r"(?<![\w.,/])(?P<number>\d{1,3}(?:\.\d+)?)"
_INCH_WORDS = r"\s?-?\s?(?:inches|inch|in)\b\.?"
_FOOT_WORDS = r"\s?-?\s?(?:feet|foot|ft)\b\.?"
_MARKS = r"""["\u201d\u2033]|['\u2019\u2032](?!\w)"""
NUMERIC_AMOUNT = re.compile(
    rf"{_NUMBER}(?P<unit>{_INCH_WORDS}|{_FOOT_WORDS}|{_MARKS})", re.IGNORECASE
)
_NUMBER_WORDS = _any_of(list(NUMBER_WORDS))
_TABLE_WORDS = _any_of(list(DEPTH_WORDS))
_COUNTED = rf"(?P<count>{_NUMBER_WORDS})[\s-]+(?P<unit>inches|inch|feet|foot)"
WORD_AMOUNT = re.compile(rf"\b(?:(?P<phrase>{_TABLE_WORDS})|{_COUNTED})\b", re.IGNORECASE)
# A unit in the plural after a word, with no number or table amount: "a few inches".
WORDS_ONLY_AMOUNT = re.compile(r"\b[a-z]+\s+(?:inches|feet)\b", re.IGNORECASE)
# A unit that means inches: "in", "inch", "inches", or an inch mark.
INCH_UNIT = re.compile(r"""in|["\u201d\u2033]""", re.IGNORECASE)

RANGE_BEFORE = re.compile(
    rf"(?:\d|\b(?:{_NUMBER_WORDS}|a|an))\s*(?:-|\u2013|to|or|and)\s*$", re.IGNORECASE
)
RANGE_AFTER = re.compile(
    rf"^\s*(?:-|\u2013|to|or)\s*(?:\d|\b(?:{_NUMBER_WORDS}|a|an)\b)", re.IGNORECASE
)
# Two amounts joined like this are a range ("6 inches to a foot").
RANGE_JOIN = re.compile(r"^\s*(?:-|\u2013|to|or|and)\s*$", re.IGNORECASE)
BOUND_BEFORE = re.compile(rf"\b(?:{_any_of(BOUNDS)})\s*$", re.IGNORECASE)
QUALIFIER_BEFORE = re.compile(rf"\b(?:{_any_of(QUALIFIERS)})\s*$", re.IGNORECASE)
NEW_SNOW_AFTER = re.compile(rf"^\s*(?:of\s+)?(?:{_any_of(NEW_SNOW_WORDS)})\b", re.IGNORECASE)
SNOW_WORD = re.compile(r"\bsnow\b", re.IGNORECASE)

SENTENCE_BREAK = re.compile(r"(?<=[.!?])\s+")
PHRASE_TRAILING = ".,;:!?"
LINE_DATE = re.compile(r"(?<![\d/])(\d{1,2})/(\d{1,2})/(\d{4}):")
LAST_UPDATE_DATE = re.compile(r"Last update:\s*([A-Za-z]+)\.?\s+(\d{1,2}),?\s+(\d{4})")
MONTH_FORMATS = ("%B %d %Y", "%b %d %Y")


@dataclass(frozen=True)
class Refusal:
    """Why no reported depth could be read from a page, with the text it looked at."""

    url: str
    reason: str
    window: str
    # The page's date when its only depth is a SNOTEL station's: a sno-park
    # depth logged from this page for that date was a misreading.
    station_depth_on: dt.date | None = None


@dataclass(frozen=True)
class _Amount:
    start: int
    end: int
    depth_in: float


class _RefusedError(ValueError):
    """A reason no depth was read; caught in read_reported_depth."""


class _StationDepthError(_RefusedError):
    """The only depth found is a SNOTEL station's."""


def read_reported_depth(page: ReportPage, text: str, fetched_on: dt.date) -> Report | Refusal:
    """The page's reported depth, or the reason it has none we can read."""
    try:
        seen = _cut(text, page.window)
    except _RefusedError as error:
        return Refusal(page.url, str(error), text[:LOG_WINDOW_CHARS])
    try:
        date, entry = _dated_entry(seen, page.date_style, fetched_on)
    except _RefusedError as error:
        return Refusal(page.url, str(error), seen[:LOG_WINDOW_CHARS])
    try:
        park, depth_in, phrase = _read_entry(entry, page.park)
        checked = check_phrase(phrase, page.url)
    except _StationDepthError as error:
        return Refusal(page.url, str(error), seen[:LOG_WINDOW_CHARS], station_depth_on=date)
    except (_RefusedError, ReportRejectedError) as error:
        return Refusal(page.url, str(error), seen[:LOG_WINDOW_CHARS])
    return Report(page.source, park, date, depth_in, checked, page.url)


def _cut(text: str, window: TextWindow | None) -> str:
    if window is None:
        return text
    start = text.find(window.start)
    if start < 0:
        raise _RefusedError(f"no {window.start!r} in the page text")
    ends = [index for end in window.ends if (index := text.find(end, start)) >= 0]
    return text[start : min(ends, default=len(text))]


def _dated_entry(text: str, style: DateStyle, fetched_on: dt.date) -> tuple[dt.date, str]:
    """The report's date, and the text it dates."""
    date, entry = DATE_READERS[style](text)
    if date > fetched_on:
        raise _RefusedError(f"dated {date}, after the fetch on {fetched_on}")
    return date, entry


def _line_prefix_entry(text: str) -> tuple[dt.date, str]:
    """The first MM/DD/YYYY: line, up to the next one or ENTRY_MAX_CHARS."""
    found = LINE_DATE.search(text)
    if found is None:
        raise _RefusedError("no dated line (MM/DD/YYYY:)")
    following = LINE_DATE.search(text, found.end())
    end = found.end() + ENTRY_MAX_CHARS if following is None else following.start()
    return _line_date(found), text[found.end() : end].strip()


def _last_update_entry(text: str) -> tuple[dt.date, str]:
    """Everything after "Last update: Month D, YYYY"."""
    found = LAST_UPDATE_DATE.search(text)
    if found is None:
        raise _RefusedError("no 'Last update: Month D, YYYY' date")
    return _month_date(found), text[found.end() :].strip()


def _line_date(found: re.Match[str]) -> dt.date:
    month, day, year = (int(part) for part in found.groups())
    try:
        return dt.date(year, month, day)
    except ValueError as error:
        raise _RefusedError(f"{found.group(0)!r} is not a real date") from error


def _month_date(found: re.Match[str]) -> dt.date:
    written = " ".join(found.groups())
    for date_format in MONTH_FORMATS:
        try:
            return dt.datetime.strptime(written, date_format).date()  # noqa: DTZ007 (a date, no time)
        except ValueError:
            continue
    raise _RefusedError(f"{found.group(0)!r} is not a real date")


def _read_entry(entry: str, page_park: str | None) -> tuple[str, float, str]:
    """The first sentence about snow (naming a sno-park, when the page covers more than one)."""
    has_station_depth = False
    for sentence in SENTENCE_BREAK.split(entry):
        if not SNOW_WORD.search(sentence):
            continue
        park = page_park or _named_park(sentence)
        if park is None:
            continue
        if _names_station(sentence):
            has_station_depth = has_station_depth or bool(_amounts(sentence))
            continue
        amount = _one_amount(sentence)
        if amount is not None:
            return park, amount.depth_in, _phrase(sentence, amount)
    if has_station_depth:
        raise _StationDepthError("the only snow depth is a SNOTEL station's, not a sno-park's")
    where = "the dated line" if page_park else "a sentence naming a sno-park"
    raise _RefusedError(f"no snow depth in {where}")


def _names_station(sentence: str) -> bool:
    lowered = sentence.lower()
    return any(word in lowered for word in STATION_WORDS)


def _named_park(sentence: str) -> str | None:
    lowered = sentence.lower()
    named = [park for park, names in PARK_NAMES.items() if any(n in lowered for n in names)]
    if len(named) > 1:
        raise _RefusedError(f"one sentence names more than one sno-park: {sentence!r}")
    return named[0] if named else None


def _amounts(sentence: str) -> list[_Amount]:
    numeric = [
        _Amount(m.start(), m.end(), _numeric_depth(m)) for m in NUMERIC_AMOUNT.finditer(sentence)
    ]
    words = [_Amount(m.start(), m.end(), _word_depth(m)) for m in WORD_AMOUNT.finditer(sentence)]
    return sorted(numeric + words, key=lambda amount: amount.start)


def _numeric_depth(found: re.Match[str]) -> float:
    number = float(found.group("number"))
    inches = INCH_UNIT.match(found.group("unit").strip(" -.")) is not None
    return number if inches else number * INCHES_PER_FOOT


def _word_depth(found: re.Match[str]) -> float:
    phrase = found.group("phrase")
    if phrase is not None:
        return DEPTH_WORDS[phrase.lower()]
    count = NUMBER_WORDS[found.group("count").lower()]
    inches = INCH_UNIT.match(found.group("unit")) is not None
    return count if inches else count * INCHES_PER_FOOT


def _one_amount(sentence: str) -> _Amount | None:
    """The sentence's one depth, None if it has no amount; refuses anything unclear."""
    amounts = _amounts(sentence)
    if not amounts:
        if WORDS_ONLY_AMOUNT.search(sentence):
            raise _RefusedError(f"an amount in words not in the table: {sentence!r}")
        return None
    if len(amounts) > 1:
        between = sentence[amounts[0].end : amounts[1].start]
        kind = "a range" if RANGE_JOIN.search(between) else "more than one amount"
        raise _RefusedError(f"{kind}: {sentence!r}")
    amount = amounts[0]
    before, after = sentence[: amount.start], sentence[amount.end :]
    if RANGE_BEFORE.search(before) or RANGE_AFTER.search(after):
        raise _RefusedError(f"a range: {sentence!r}")
    if BOUND_BEFORE.search(before):
        raise _RefusedError(f"a bound, not a depth: {sentence!r}")
    if NEW_SNOW_AFTER.search(after):
        raise _RefusedError(f"new snow, not a depth: {sentence!r}")
    if amount.depth_in > REPORT_MAX_DEPTH_IN:
        raise _RefusedError(
            f"{amount.depth_in} in is more than {REPORT_MAX_DEPTH_IN}: {sentence!r}"
        )
    return amount


def _phrase(sentence: str, amount: _Amount) -> str:
    """The qualifier and the amount, then a few words after it, within the length limit."""
    qualifier = QUALIFIER_BEFORE.search(sentence[: amount.start])
    start = amount.start if qualifier is None else qualifier.start()
    core = sentence[start : amount.end].strip()
    words = sentence[amount.end :].split()[:PHRASE_WORDS_AFTER]
    while words and len(" ".join([core, *words])) > PHRASE_MAX_CHARS:
        del words[-1]
    return " ".join([core, *words]).rstrip(PHRASE_TRAILING)


DATE_READERS: dict[DateStyle, Callable[[str], tuple[dt.date, str]]] = {
    DateStyle.LINE_PREFIX: _line_prefix_entry,
    DateStyle.LAST_UPDATE: _last_update_entry,
}
