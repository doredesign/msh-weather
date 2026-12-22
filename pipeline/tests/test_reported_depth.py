import datetime as dt
from pathlib import Path

import pytest

from pipeline.mountain_read import config_path, read_mountain
from pipeline.park_depth import Report
from pipeline.report_settings import (
    FOREST_SERVICE_MARBLE_URL,
    REPORT_PAGES,
    STATION_WORDS,
    DateStyle,
    ReportPage,
    ReportSource,
)
from pipeline.reported_depth import Refusal, read_reported_depth
from pipeline.scrape import page_text
from pipeline.settings import (
    DEFAULT_MOUNTAIN,
    MSHI_CONDITIONS_URL,
    PARK_LONE_BUTTE,
    PARK_MARBLE,
    TextWindow,
)

PAGES = Path(__file__).parent / "fixtures" / "reports"
TODAY = dt.date(2026, 12, 16)
FS_MARBLE, FS_LONE_BUTTE, MSHI = REPORT_PAGES
DATED = "12/14/2026: Marble Mountain Sno-Park is open for the season."
UPDATED = "Last update: December 10, 2026 Climber's Bivouac: closed."


def saved(name: str) -> str:
    return page_text((PAGES / name).read_text(encoding="utf-8"))


def forest_service(line: str) -> Report | Refusal:
    return read_reported_depth(FS_MARBLE, f"Current Conditions {DATED} {line} Permits", TODAY)


def institute(line: str) -> Report | Refusal:
    text = f"Intro. {UPDATED} {line} CLIMBING ROUTE INFORMATION Avalanche text."
    return read_reported_depth(MSHI, text, TODAY)


def depth_of(result: Report | Refusal) -> float | None:
    return result.depth_in if isinstance(result, Report) else None


def reason_of(result: Report | Refusal) -> str:
    return result.reason if isinstance(result, Refusal) else ""


def test_the_forest_service_marble_page_as_saved_on_2026_12_16() -> None:
    result = read_reported_depth(FS_MARBLE, saved("forest-service-marble.html"), TODAY)
    assert result == Report(
        ReportSource.FOREST_SERVICE,
        PARK_MARBLE,
        dt.date(2026, 12, 14),
        8.0,
        'about 8" of snow at Marble Mountain',
        FOREST_SERVICE_MARBLE_URL,
    )


def test_the_forest_service_lone_butte_page_has_no_dated_line() -> None:
    result = read_reported_depth(FS_LONE_BUTTE, saved("forest-service-lone-butte.html"), TODAY)
    assert isinstance(result, Refusal)
    assert result.reason == "no dated line (MM/DD/YYYY:)"
    assert "Lone Butte Sno-Park" in result.window


def test_the_institute_page_as_saved_on_2026_12_16() -> None:
    result = read_reported_depth(MSHI, saved("mshi-conditions.html"), TODAY)
    assert result == Report(
        ReportSource.MSHI,
        PARK_MARBLE,
        dt.date(2026, 12, 10),
        12.0,
        "about a foot of snow at Marble Mtn",
        MSHI_CONDITIONS_URL,
    )


@pytest.mark.parametrize(
    ("line", "depth_in"),
    [
        ('There is currently about 8" of snow at Marble Mountain.', 8.0),
        ("There are 8 inches of snow at the sno-park.", 8.0),
        ("Snow depth is 8 in. at the gate.", 8.0),
        ("An 8-inch snow base covers the lot.", 8.0),
        ("Roughly 2 feet of snow on the trails.", 24.0),
        ("Snow is 2 ft deep.", 24.0),
        ("Snow is 1.5 feet deep.", 18.0),
        ("There is 3' of snow.", 36.0),
        ("There is about a foot of snow.", 12.0),
        ("There is a foot and a half of snow.", 18.0),
        ("There is half a foot of snow.", 6.0),
        ("There are two feet of snow.", 24.0),
        ("There are six inches of snow.", 6.0),
        ("Snow at Lone Butte is 30 inches.", 30.0),
    ],
)
def test_forest_service_wordings_that_read(line: str, depth_in: float) -> None:
    assert depth_of(forest_service(line)) == depth_in


@pytest.mark.parametrize(
    ("line", "reason"),
    [
        ("There is 1 to 2 feet of snow.", "a range"),
        ("There are 6-8 inches of snow.", "a range"),
        ("There are 6 inches to a foot of snow.", "a range"),
        ("There is a foot or two of snow.", "a range"),
        ("There is 8 inches of snow here and 3 feet up high.", "more than one amount"),
        ("There are a few inches of snow.", "an amount in words not in the table"),
        ("There is less than 6 inches of snow.", "a bound, not a depth"),
        ("We got 6 inches of new snow.", "new snow, not a depth"),
        ("Snow lies on the lot at 300 feet.", "more than 240.0"),
        ("The sno-park is open.", "no snow depth in the dated line"),
        ("Snow at 2,700 feet elevation.", "no snow depth in the dated line"),
    ],
)
def test_forest_service_wordings_that_are_refused(line: str, reason: str) -> None:
    assert reason in reason_of(forest_service(line))


def test_a_page_with_no_date_is_refused() -> None:
    result = read_reported_depth(FS_MARBLE, 'There is about 8" of snow.', TODAY)
    assert reason_of(result) == "no dated line (MM/DD/YYYY:)"


def test_a_date_after_the_fetch_is_refused() -> None:
    result = read_reported_depth(FS_MARBLE, '12/17/2026: There is about 8" of snow.', TODAY)
    assert reason_of(result) == "dated 2026-12-17, after the fetch on 2026-12-16"


def test_a_date_that_is_not_real_is_refused() -> None:
    result = read_reported_depth(FS_MARBLE, '13/40/2026: There is about 8" of snow.', TODAY)
    assert "is not a real date" in reason_of(result)


def test_the_dated_line_ends_at_the_next_dated_line() -> None:
    text = "12/14/2026: Open for the season. 12/01/2026: There are 2 feet of snow."
    assert reason_of(read_reported_depth(FS_MARBLE, text, TODAY)) == (
        "no snow depth in the dated line"
    )


def test_the_institute_reading_is_for_the_sno_park_its_sentence_names() -> None:
    result = institute("At the bivouac 2 feet of snow. There is a foot of snow at Lone Butte.")
    assert isinstance(result, Report)
    assert (result.park, result.depth_in) == (PARK_LONE_BUTTE, 12.0)


def test_an_institute_depth_naming_no_sno_park_is_refused() -> None:
    result = institute("There is about a foot of snow on the trails.")
    assert reason_of(result) == "no snow depth in a sentence naming a sno-park"


def test_an_institute_sentence_naming_both_sno_parks_is_refused() -> None:
    result = institute("There is a foot of snow at Marble and at Lone Butte.")
    assert "names more than one sno-park" in reason_of(result)


def test_the_institute_report_is_read_only_inside_its_window() -> None:
    text = "Intro. CLIMBING ROUTE INFORMATION Marble has 2 feet of snow. Last update: Dec 9, 2026"
    assert reason_of(read_reported_depth(MSHI, text, TODAY)) == (
        "no snow depth in a sentence naming a sno-park"
    )


def test_an_institute_page_without_its_window_is_refused() -> None:
    result = read_reported_depth(MSHI, "There is a foot of snow at Marble.", TODAY)
    assert reason_of(result) == "no 'Last update' in the page text"


def test_an_institute_date_written_short_reads() -> None:
    text = "Last update: Dec. 9, 2026 There is a foot of snow at Marble."
    assert read_reported_depth(MSHI, text, TODAY) == Report(
        ReportSource.MSHI,
        PARK_MARBLE,
        dt.date(2026, 12, 9),
        12.0,
        "a foot of snow at Marble",
        MSHI.url,
    )


def test_an_institute_date_that_is_not_real_is_refused() -> None:
    text = "Last update: Smarch 9, 2026 There is a foot of snow at Marble."
    assert "is not a real date" in reason_of(read_reported_depth(MSHI, text, TODAY))


def test_an_institute_page_with_no_update_date_is_refused() -> None:
    page = ReportPage(ReportSource.MSHI, MSHI.url, DateStyle.LAST_UPDATE, None, TextWindow("A", ()))
    result = read_reported_depth(page, "A page. There is a foot of snow at Marble.", TODAY)
    assert reason_of(result) == "no 'Last update: Month D, YYYY' date"


def test_the_phrase_is_cut_to_its_limit() -> None:
    line = "About 8 inches of snow blankets incomprehensibly overwhelmingly windswept lots."
    result = forest_service(line)
    assert isinstance(result, Report)
    assert result.phrase == "About 8 inches of snow blankets incomprehensibly"


def test_a_phrase_that_fails_its_check_is_refused() -> None:
    result = forest_service("There is 8 inches of snow see www.example.")
    assert "phrase contains a link" in reason_of(result)


# The bug this holds: the Institute's page of 2026-12-21, whose words these are,
# was logged as 36 in at Marble Mountain. The depth is the June Lake station's.
STATION_SENTENCE = (
    "Marble Mountain: As of Sunday evening, there are 3 feet of snow at the June Lake SNOTEL "
    "and another foot may fall before the storm takes a break on Monday night."
)


def test_a_depth_at_a_snotel_station_is_not_a_sno_parks() -> None:
    result = institute(STATION_SENTENCE)
    assert reason_of(result) == "the only snow depth is a SNOTEL station's, not a sno-park's"


@pytest.mark.parametrize("station", STATION_WORDS)
def test_a_depth_at_any_station_named_is_refused(station: str) -> None:
    result = institute(f"Marble Mountain: there are 3 feet of snow at {station.title()}.")
    assert "SNOTEL station's" in reason_of(result)


def test_a_sno_park_depth_beside_a_stations_still_reads() -> None:
    result = institute(f"{STATION_SENTENCE} There are 2 feet of snow at Marble Mountain.")
    assert depth_of(result) == 24.0


def test_every_station_in_the_mountains_config_is_a_station_word() -> None:
    mountain = read_mountain(config_path(DEFAULT_MOUNTAIN))
    names = {s.name.lower() for s in (*mountain.stations, *mountain.context_stations)}
    assert names <= set(STATION_WORDS)
