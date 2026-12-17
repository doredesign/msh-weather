"""Reading the scorecard's estimate log and refresh times (plan 10)."""

import datetime as dt

import pytest

from pipeline.json_shape import ShapeError
from pipeline.mountain_read import config_path, read_mountain
from pipeline.report_settings import Way
from pipeline.score_inputs import ParkRow, read_entries, refresh_dates

ST_HELENS = read_mountain(config_path("mt-st-helens"))
ROW = {"date": "2026-12-10", "depth": 9.0, "tmean_f": 31.5}

type Json = dict[str, object]


def log_with(marble: Json, refresh_utc: str = "2026-12-10T22:52:00+00:00") -> Json:
    entry = {"refresh_utc": refresh_utc, "parks": {"marble": marble}, "stations": {}}
    return {"entries": [entry]}


def test_a_logged_basis_gives_the_way_and_its_absence_means_the_formula() -> None:
    with_basis: Json = {"method": "June Lake only", "projection": [ROW], "basis": {"way": "report"}}
    (entry,) = read_entries(log_with(with_basis), ST_HELENS)
    marble = entry.parks["marble"]
    assert (marble.method, marble.way) == ("June Lake only", Way.REPORT)
    assert marble.projection == (ParkRow(dt.date(2026, 12, 10), 9.0, 31.5),)
    (older,) = read_entries(log_with({"method": "June Lake only", "projection": []}), ST_HELENS)
    assert older.parks["marble"].way is Way.FORMULA
    assert (older.utc_date, older.today) == (dt.date(2026, 12, 10), dt.date(2026, 12, 10))


def test_a_sno_park_with_no_estimate_has_nothing_to_score() -> None:
    (entry,) = read_entries(log_with({"method": None, "projection": []}), ST_HELENS)
    assert entry.parks == {}


@pytest.mark.parametrize(
    ("marble", "message"),
    [
        ({"method": None, "projection": [ROW]}, "a projection with no estimate method"),
        (
            {"method": "June Lake only", "projection": [], "basis": {"way": "guess"}},
            "'guess' is not one of",
        ),
    ],
)
def test_a_bad_entry_fails_loudly(marble: Json, message: str) -> None:
    with pytest.raises(ShapeError, match=message):
        _ = read_entries(log_with(marble), ST_HELENS)


@pytest.mark.parametrize(
    ("text", "message"),
    [("soon", "'soon' is not a time"), ("2026-12-10T22:52:00", "has no time zone")],
)
def test_a_bad_refresh_time_fails_loudly(text: str, message: str) -> None:
    with pytest.raises(ShapeError, match=message):
        _ = refresh_dates(text, "test")


def test_an_evening_refresh_in_utc_is_the_day_before_in_pacific() -> None:
    assert refresh_dates("2026-12-05T00:20:41+00:00", "test") == (
        dt.date(2026, 12, 5),
        dt.date(2026, 12, 4),
    )
