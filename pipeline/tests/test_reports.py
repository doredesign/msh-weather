import datetime as dt
import json
import logging
from collections.abc import Mapping, Sequence
from pathlib import Path

import pytest

from pipeline import reports
from pipeline.json_shape import read_json
from pipeline.report_settings import (
    FOREST_SERVICE_LONE_BUTTE_URL,
    FOREST_SERVICE_MARBLE_URL,
)
from pipeline.settings import MSHI_CONDITIONS_URL
from pipeline.web import SourceError

PAGES = Path(__file__).parent / "fixtures" / "reports"
NOW = dt.datetime(2026, 12, 16, 13, 0, tzinfo=dt.UTC)
SAVED = {
    FOREST_SERVICE_MARBLE_URL: "forest-service-marble.html",
    FOREST_SERVICE_LONE_BUTTE_URL: "forest-service-lone-butte.html",
    MSHI_CONDITIONS_URL: "mshi-conditions.html",
}
FS_ENTRY = {
    "source": "forest_service",
    "park": "marble",
    "date": "2026-12-14",
    "depth_in": 8.0,
    "phrase": 'about 8" of snow at Marble Mountain',
    "url": FOREST_SERVICE_MARBLE_URL,
    "seen_utc": "2026-12-16T13:00:00Z",
}
MSHI_ENTRY = {
    "source": "mshi",
    "park": "marble",
    "date": "2026-12-10",
    "depth_in": 12.0,
    "phrase": "about a foot of snow at Marble Mtn",
    "url": MSHI_CONDITIONS_URL,
    "seen_utc": "2026-12-16T13:00:00Z",
}


def fetch_saved(url: str) -> bytes:
    return (PAGES / SAVED[url]).read_bytes()


def clock() -> dt.datetime:
    return NOW


def seeded(tmp_path: Path, entries: Sequence[Mapping[str, object]]) -> Path:
    path = tmp_path / "reported_depths.json"
    _ = path.write_text(
        json.dumps({"reports": [dict(entry) for entry in entries]}), encoding="utf-8"
    )
    return path


def run(path: Path, fetch: reports.Fetch = fetch_saved) -> int:
    return reports.main(["--log", str(path)], clock=clock, fetch=fetch)


def logged(path: Path) -> object:
    return read_json(path)


def test_the_saved_pages_add_two_reports_in_date_order(tmp_path: Path) -> None:
    path = seeded(tmp_path, [])
    assert run(path) == 0
    assert logged(path) == {"reports": [MSHI_ENTRY, FS_ENTRY]}


def test_a_repeat_keeps_the_entry_as_first_seen(tmp_path: Path) -> None:
    first_seen = FS_ENTRY | {"seen_utc": "2026-12-15T01:00:00Z"}
    path = seeded(tmp_path, [first_seen, MSHI_ENTRY])
    assert run(path) == 0
    assert logged(path) == {"reports": [MSHI_ENTRY, first_seen]}


def test_a_page_edited_without_a_new_date_replaces_its_entry(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    edited = FS_ENTRY | {"depth_in": 6.0, "phrase": "about 6 inches", "seen_utc": "earlier"}
    path = seeded(tmp_path, [edited])
    with caplog.at_level(logging.INFO):
        assert run(path) == 0
    assert logged(path) == {"reports": [MSHI_ENTRY, FS_ENTRY]}
    assert "the page was edited" in caplog.text


def test_older_entries_stay_and_the_log_stays_in_date_order(tmp_path: Path) -> None:
    older = FS_ENTRY | {"date": "2026-12-01", "depth_in": 2.0, "phrase": "2 inches"}
    other_park = MSHI_ENTRY | {"park": "lonebutte", "date": "2026-12-12"}
    path = seeded(tmp_path, [other_park, older])
    assert run(path) == 0
    assert logged(path) == {"reports": [older, MSHI_ENTRY, other_park, FS_ENTRY]}


def test_a_page_that_fails_to_fetch_is_skipped_and_the_run_goes_on(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    def fetch(url: str) -> bytes:
        if url == MSHI_CONDITIONS_URL:
            raise SourceError(f"Fetching {url}: HTTP Error 503")
        return fetch_saved(url)

    path = seeded(tmp_path, [])
    with caplog.at_level(logging.INFO):
        assert run(path, fetch) == 0
    assert logged(path) == {"reports": [FS_ENTRY]}
    assert "could not fetch: Fetching https://www.mshinstitute.org" in caplog.text
    assert "1 of 3 pages read, 2 skipped; the run goes on" in caplog.text


def test_a_page_that_cannot_be_read_is_logged_with_the_text_it_saw(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    path = seeded(tmp_path, [])
    with caplog.at_level(logging.INFO):
        assert run(path) == 0
    assert "no dated line (MM/DD/YYYY:). Text seen: " in caplog.text
    assert "Lone Butte Sno-Park" in caplog.text


def test_a_missing_log_fails_and_writes_nothing(tmp_path: Path) -> None:
    path = tmp_path / "reported_depths.json"
    assert run(path) == 1
    assert not path.exists()


def test_an_unreadable_log_fails_and_is_left_as_it_was(tmp_path: Path) -> None:
    path = tmp_path / "reported_depths.json"
    _ = path.write_text('{"reports": [{"source": "wta"}]}', encoding="utf-8")
    assert run(path) == 1
    assert path.read_text(encoding="utf-8") == '{"reports": [{"source": "wta"}]}'


def test_the_clock_is_the_real_time_when_none_is_passed(tmp_path: Path) -> None:
    path = seeded(tmp_path, [])
    assert reports.main(["--log", str(path)], fetch=fetch_saved) == 0
    entries = reports.read_log(path)
    assert [entry.report.date for entry in entries] == [
        dt.date(2026, 12, 10),
        dt.date(2026, 12, 14),
    ]
    assert all(entry.seen_utc.endswith("Z") for entry in entries)


# A depth logged before the reader knew a station's from a sno-park's: reading
# the same page again takes it out, and leaves every other entry.
def test_a_logged_depth_the_page_shows_was_a_stations_is_removed(tmp_path: Path) -> None:
    page = (
        b"Last update: December 15, 2026 Marble Mountain: there are 3 feet of snow at the "
        b"June Lake SNOTEL."
    )
    misread = MSHI_ENTRY | {"date": "2026-12-15", "depth_in": 36.0, "phrase": "3 feet of snow"}
    path = seeded(tmp_path, [MSHI_ENTRY, FS_ENTRY, misread])
    assert run(path, lambda url: page if url == MSHI_CONDITIONS_URL else fetch_saved(url)) == 0
    assert logged(path) == {"reports": [MSHI_ENTRY, FS_ENTRY]}
