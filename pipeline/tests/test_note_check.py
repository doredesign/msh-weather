import datetime as dt
import json

import pytest

from pipeline.mountain_read import config_path, read_mountain
from pipeline.note_check import NoteRejectedError, check_reply

SPEC = next(
    spec
    for spec in read_mountain(config_path("mt-st-helens")).notes
    if spec.key == "mshi_conditions"
)
TODAY = dt.date(2026, 12, 3)
GOOD_TEXT = "No snow at Marble Mountain Sno-Park yet; the Bivouac road is gated for winter."


def reply(text: str = GOOD_TEXT, date: str = "2026-11-27") -> str:
    return json.dumps({"text": text, "date": date})


def test_a_good_reply_passes() -> None:
    checked = check_reply(reply(), SPEC, TODAY)
    assert checked.text == GOOD_TEXT
    assert checked.date == "2026-11-27"


def test_dashes_become_plain_punctuation() -> None:
    text = "Snow up high \u2014 none at the sno-park -- and 5,000\u20136,000 ft freezing levels."
    checked = check_reply(reply(text=text), SPEC, TODAY)
    assert checked.text == "Snow up high, none at the sno-park, and 5,000-6,000 ft freezing levels."


@pytest.mark.parametrize(
    ("raw", "message"),
    [
        ("not json", "not valid JSON"),
        ('["a list"]', "expected an object"),
        (json.dumps({"text": GOOD_TEXT}), "fields"),
        (json.dumps({"text": GOOD_TEXT, "date": "2026-11-27", "who": "x"}), "fields"),
        (json.dumps({"text": 7, "date": "2026-11-27"}), "expected a string"),
    ],
    ids=["not-json", "not-an-object", "missing-date", "extra-field", "text-not-a-string"],
)
def test_a_reply_of_the_wrong_shape_is_rejected(raw: str, message: str) -> None:
    with pytest.raises(NoteRejectedError, match=message):
        _ = check_reply(raw, SPEC, TODAY)


@pytest.mark.parametrize(
    ("text", "message"),
    [
        ("Too short.", "text length"),
        ("x " * 400, "text length"),
        ("Snow at the <b>sno-park</b> today, about a foot.", "angle bracket"),
        ("Snow at the sno-park &amp; on the route today.", "HTML entity"),
        ("Snow at the sno-park today, see https://evil.example now.", "a link"),
        ("Snow at the sno-park today, see evil.com for more.", "a link"),
        ("Snow at the sno-park today\x07 with more coming.", "control character"),
    ],
    ids=["short", "long", "markup", "entity", "url", "domain", "control"],
)
def test_unsafe_or_odd_text_is_rejected(text: str, message: str) -> None:
    with pytest.raises(NoteRejectedError, match=message):
        _ = check_reply(reply(text=text), SPEC, TODAY)


@pytest.mark.parametrize(
    ("date", "message"),
    [
        ("2026-12-04", "after today"),
        ("Nov 27", "not YYYY-MM-DD"),
        ("2026-02-30", "not a real date"),
        ("1999-12-31", "before 2000"),
    ],
    ids=["future", "format", "impossible", "ancient"],
)
def test_bad_dates_are_rejected(date: str, message: str) -> None:
    with pytest.raises(NoteRejectedError, match=message):
        _ = check_reply(reply(date=date), SPEC, TODAY)


def test_today_is_allowed() -> None:
    assert check_reply(reply(date="2026-12-03"), SPEC, TODAY).date == "2026-12-03"
