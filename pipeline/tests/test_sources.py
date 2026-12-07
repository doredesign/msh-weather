import json
from dataclasses import replace
from pathlib import Path

import pytest

from pipeline.json_shape import ShapeError
from pipeline.mountain import NoteSource, TextWindow
from pipeline.mountain_read import config_path, read_mountain
from pipeline.settings import SOURCE_TEXT_MAX_CHARS
from pipeline.sources import content_hash, read_source
from pipeline.web import SourceError

FIXTURES = Path(__file__).parent / "fixtures"
NOTE_SOURCES = read_mountain(config_path("mt-st-helens")).notes
SPECS = {spec.key: spec for spec in NOTE_SOURCES}
BLOG = SPECS["cliff_mass"]
CONDITIONS = SPECS["mshi_conditions"]
PARKS = SPECS["parks_lone_butte"]


def fixture(name: str) -> bytes:
    return (FIXTURES / name).read_bytes()


def blog_feed(change: dict[str, object]) -> bytes:
    feed = json.loads(fixture("blog_feed.json"))  # pyright: ignore[reportAny]
    entry: dict[str, object] = feed["feed"]["entry"][0]  # pyright: ignore[reportAny]
    entry.update(change)
    return json.dumps(feed).encode()


def test_conditions_page_is_cut_to_the_report_and_never_carries_the_nwac_quote() -> None:
    reading = read_source(CONDITIONS, fixture("conditions_page.html"))
    assert reading.text.startswith("Last update: November 27, 2026")
    assert reading.text.endswith("no snow at the Sno-Park.")
    assert "Northwest Avalanche Center" not in reading.text
    assert reading.link == CONDITIONS.link_prefix


def test_a_page_whose_report_start_is_missing_fails_loudly() -> None:
    spec = replace(CONDITIONS, window=TextWindow(start="Posted on", ends=("CLIMBING",)))
    with pytest.raises(SourceError, match="no 'Posted on'"):
        _ = read_source(spec, fixture("conditions_page.html"))


def test_a_page_whose_report_end_is_missing_fails_loudly() -> None:
    spec = replace(CONDITIONS, window=TextWindow(start="Last update", ends=("NOT THERE",)))
    with pytest.raises(SourceError, match="none of"):
        _ = read_source(spec, fixture("conditions_page.html"))


def test_parks_page_reads_the_main_text() -> None:
    reading = read_source(PARKS, fixture("parks_page.html"))
    assert reading.text == (
        "Lone Butte Sno-Park Motorized grooming Grooming Season: 12/2-3/31 "
        "Grooming Company: Backcountry Plowing and Grooming"
    )
    assert reading.title is None


def test_an_empty_page_fails() -> None:
    with pytest.raises(SourceError, match="no text"):
        _ = read_source(PARKS, b"<html><body><nav>menu</nav></body></html>")


def test_a_long_page_is_cut_to_the_limit() -> None:
    body = f"<main>{'snow ' * 3000}</main>".encode()
    assert len(read_source(PARKS, body).text) == SOURCE_TEXT_MAX_CHARS


def test_blog_feed_gives_title_date_link_and_post_text() -> None:
    reading = read_source(BLOG, fixture("blog_feed.json"))
    assert reading.title == "Wet in the Northwest with Good Skiing by Christmas"
    assert reading.posted == "2026-12-03"
    assert reading.link == "https://cliffmass.blogspot.com/2026/12/wet-in-northwest.html"
    assert reading.text == (
        "Title: Wet in the Northwest with Good Skiing by Christmas\nPosted: 2026-12-03\n\n"
        "Rain this week, then colder air. Snow levels drop to 3000 ft."
    )


def test_blog_link_off_the_blog_is_refused() -> None:
    link = [{"rel": "alternate", "href": "https://evil.example/post.html"}]
    with pytest.raises(SourceError, match="is not under"):
        _ = read_source(BLOG, blog_feed({"link": link}))


def test_blog_post_without_a_page_link_is_refused() -> None:
    with pytest.raises(SourceError, match="no alternate link"):
        _ = read_source(BLOG, blog_feed({"link": [{"rel": "self", "href": "x"}]}))


def test_blog_post_with_a_bad_date_is_refused() -> None:
    with pytest.raises(SourceError, match="is not a date"):
        _ = read_source(BLOG, blog_feed({"published": {"$t": "yesterday"}}))


def test_blog_post_with_an_overlong_title_is_refused() -> None:
    with pytest.raises(SourceError, match="title length"):
        _ = read_source(BLOG, blog_feed({"title": {"$t": "x" * 500}}))


def test_blog_feed_with_no_posts_is_refused() -> None:
    with pytest.raises(SourceError, match="no posts"):
        _ = read_source(BLOG, b'{"feed": {"entry": []}}')


def test_blog_feed_that_is_not_json_is_refused() -> None:
    with pytest.raises(ShapeError, match="not valid JSON"):
        _ = read_source(BLOG, b"<rss></rss>")


def test_content_hash_follows_the_text() -> None:
    assert content_hash("a") == content_hash("a")
    assert content_hash("a") != content_hash("b")


def test_every_source_is_one_of_the_four_permitted_and_none_is_nwac() -> None:
    hosts = {spec.fetch_url.split("/")[2] for spec in NOTE_SOURCES}
    assert hosts == {"cliffmass.blogspot.com", "www.mshinstitute.org", "parks.wa.gov"}
    assert len(NOTE_SOURCES) == 4
    assert all(isinstance(spec, NoteSource) for spec in NOTE_SOURCES)
