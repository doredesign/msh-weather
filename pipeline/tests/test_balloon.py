"""The Salem balloon's freezing level: the RADAT code, and the flights of the last two days.

The fixtures are api.weather.gov's own replies, saved on 2026-12-20: its list
of FZL products for SLE (cut to Dec 17 to 19) and the eight products of the
four flights from Dec 18 00 UTC to Dec 19 12 UTC.
"""

import datetime as dt
import json
from collections.abc import Callable
from pathlib import Path
from typing import cast

import pytest

from pipeline.balloon import Product, decode_radat, flight_time, read_flight, recent_flights
from pipeline.balloon_settings import BALLOON_LOOKBACK_HOURS
from pipeline.json_shape import ShapeError
from pipeline.web import SourceError

FIXTURES = Path(__file__).parent / "fixtures" / "balloon"
LIST_URL = "https://api.weather.gov/products/types/FZL/locations/SLE"
PRODUCT_PREFIX = "https://api.weather.gov/products/"
NOW = dt.datetime(2026, 12, 19, 13, 0, tzinfo=dt.UTC)
ISSUED = dt.datetime(2026, 12, 18, 0, 1, tzinfo=dt.UTC)
THREE_CROSSINGS = "423f1e42-869a-42b3-8d86-dceb09795e24"  # the correction for Dec 18 00 UTC


def fixture_fetch(fetched: list[str]) -> Callable[[str], bytes]:
    """A fetch that answers from the saved replies and notes each URL asked for."""

    def fetch(url: str) -> bytes:
        fetched.append(url)
        name = "list" if url == LIST_URL else url.removeprefix(PRODUCT_PREFIX)
        return (FIXTURES / f"{name}.json").read_bytes()

    return fetch


def product_text(product_id: str) -> str:
    reply = cast(
        "dict[str, str]", json.loads((FIXTURES / f"{product_id}.json").read_text(encoding="utf-8"))
    )
    return reply["productText"]


# The examples in Aviation Weather Services (AC 00-45E), section 3.


def test_one_crossing_is_the_height_in_hundreds_of_feet() -> None:
    # "SJU 1200 RADAT 87160": the freezing level was 16,000 feet MSL.
    assert decode_radat("87160", "SJU") == [16000]


def test_two_crossings_name_which_one_the_humidity_belongs_to() -> None:
    # "OUN 0000 RADAT 87L024105": crossed at 2,400 and 10,500 feet MSL.
    assert decode_radat("87L024105", "OUN") == [2400, 10500]


def test_three_crossings() -> None:
    # "ALB 1200 RADAT 84M019045051": 1,900, 4,500 and 5,100 feet MSL.
    assert decode_radat("84M019045051", "ALB") == [1900, 4500, 5100]


def test_zero_means_below_freezing_from_the_ground_up() -> None:
    # "DNR 1200 RADAT ZERO": the whole flight was below zero degrees Celsius.
    assert decode_radat("ZERO", "DNR") == []


def test_more_than_three_crossings_code_three_and_count_the_rest() -> None:
    assert decode_radat("91H012030044/2", "made up") == [1200, 3000, 4400]


def test_heights_come_back_lowest_first() -> None:
    assert decode_radat("80H051019045", "made up") == [1900, 4500, 5100]


@pytest.mark.parametrize(
    ("group", "reason"),
    [
        ("MISG", "not a RADAT group"),  # a word the definition does not give
        ("8716", "not a RADAT group"),  # a height short a digit
        ("871600", "not a RADAT group"),  # a height and a stray digit
        ("87L160", "its letter must be absent"),  # one level needs no letter
        ("87024105", "its letter must be there"),  # two levels with no letter
        ("87L024105/1", "more crossings than the 2 it codes"),  # a count with two coded
    ],
)
def test_a_group_outside_the_code_is_refused(group: str, reason: str) -> None:
    with pytest.raises(ShapeError, match=reason):
        _ = decode_radat(group, "made up")


def test_a_real_product_with_three_crossings() -> None:
    at, flight = read_flight(
        product_text(THREE_CROSSINGS), Product(THREE_CROSSINGS, ISSUED), "the product"
    )
    assert at == dt.datetime(2026, 12, 18, 0, 0, tzinfo=dt.UTC)
    assert flight == {
        "station": "SLE",
        "time_utc": "2026-12-18T00:00:00+00:00",
        "product_id": THREE_CROSSINGS,
        "freezing_levels_ft": [5800, 6900, 8600],
        "radat": "75L058069086",
    }


def test_a_flight_is_dated_by_the_day_nearest_its_issue() -> None:
    # A midnight flight sent a little early belongs to the day about to start.
    early = dt.datetime(2026, 12, 17, 23, 50, tzinfo=dt.UTC)
    assert flight_time("0000", early, "made up") == dt.datetime(2026, 12, 18, tzinfo=dt.UTC)
    # And one sent just after midnight for the evening before, to that evening.
    late = dt.datetime(2026, 12, 18, 0, 10, tzinfo=dt.UTC)
    assert flight_time("2330", late, "made up") == dt.datetime(2026, 12, 17, 23, 30, tzinfo=dt.UTC)


def test_a_flight_hours_from_its_issue_is_refused() -> None:
    with pytest.raises(ShapeError, match="more than 6 h from its product's issue"):
        _ = flight_time("1200", ISSUED, "made up")


def test_a_time_that_is_no_time_is_refused() -> None:
    with pytest.raises(ShapeError, match="'2561' is not a time of day"):
        _ = flight_time("2561", ISSUED, "made up")


@pytest.mark.parametrize(
    ("text", "reason"),
    [
        ("\n000\nUXUS46 KPQR 180001\nFZLSLE\n", "expected one RADAT line, found 0"),
        (
            "SLE 0000 RADAT 87160=\nSLE 0000 RADAT 87150=\n",
            "expected one RADAT line, found 2",
        ),
        ("OTX 0000 RADAT 87160=\n", "is for OTX, not SLE"),
    ],
)
def test_a_product_without_one_salem_line_is_refused(text: str, reason: str) -> None:
    with pytest.raises(ShapeError, match=reason):
        _ = read_flight(text, Product("made-up", ISSUED), "the product")


def test_recent_flights_are_each_kept_once_oldest_first() -> None:
    fetched: list[str] = []
    flights = recent_flights(fixture_fetch(fetched), NOW)
    assert [(f["time_utc"], f["freezing_levels_ft"], f["radat"]) for f in flights] == [
        ("2026-12-18T00:00:00+00:00", [5800, 6900, 8600], "75L058069086"),
        ("2026-12-18T12:00:00+00:00", [7500], "98075"),
        ("2026-12-19T00:00:00+00:00", [5600], "99056"),
        ("2026-12-19T12:00:00+00:00", [5800], "98058"),
    ]
    # Each flight comes from the product issued last, its correction.
    assert [f["product_id"] for f in flights] == [
        THREE_CROSSINGS,
        "37d29502-d3d3-4c3e-b3b5-9bf1b3e02fdf",
        "682ae044-66df-4918-b350-b57bc4201c8e",
        "610f1f38-7f9c-4986-b6c1-756dce4097f7",
    ]
    # The list, then the eight products inside the lookback; the two of Dec 17
    # 12 UTC are listed but older, and are not asked for.
    assert fetched[0] == LIST_URL
    assert len(fetched) == 9
    assert BALLOON_LOOKBACK_HOURS == 48


def test_a_flight_before_the_lookback_is_left_out() -> None:
    # At 00:30 on Dec 20 the correction of Dec 18 00 UTC (issued 00:01) is
    # outside the 48 hours, and so are both products of that flight.
    later = dt.datetime(2026, 12, 20, 0, 30, tzinfo=dt.UTC)
    flights = recent_flights(fixture_fetch([]), later)
    assert [f["time_utc"] for f in flights] == [
        "2026-12-18T12:00:00+00:00",
        "2026-12-19T00:00:00+00:00",
        "2026-12-19T12:00:00+00:00",
    ]


def test_a_product_issued_inside_the_lookback_for_an_older_flight_is_left_out() -> None:
    # 00:00:30 on Dec 20: the correction issued at 00:01 on Dec 18 is still
    # inside the 48 hours, its flight at 00:00 is not.
    now = dt.datetime(2026, 12, 20, 0, 0, 30, tzinfo=dt.UTC)
    flights = recent_flights(fixture_fetch([]), now)
    assert flights[0]["time_utc"] == "2026-12-18T12:00:00+00:00"


def test_a_failed_fetch_is_passed_on() -> None:
    def failing(url: str) -> bytes:
        raise SourceError(f"Fetching {url}: no route")

    with pytest.raises(SourceError, match=r"Fetching https://api\.weather\.gov/products/types/FZL"):
        _ = recent_flights(failing, NOW)


@pytest.mark.parametrize(
    ("listing", "reason"),
    [
        (b"<html>", "not valid JSON"),
        (b"{}", "missing @graph"),
        (b'{"@graph": [{"id": "a"}]}', "missing issuanceTime"),
        (b'{"@graph": [{"id": "a", "issuanceTime": "noon"}]}', "'noon' is not a time"),
        (
            b'{"@graph": [{"id": "a", "issuanceTime": "2026-12-19T12:00:00"}]}',
            "has no time zone",
        ),
    ],
)
def test_a_list_of_the_wrong_shape_names_the_url(listing: bytes, reason: str) -> None:
    with pytest.raises(ShapeError, match=reason) as raised:
        _ = recent_flights(lambda _url: listing, NOW)
    assert LIST_URL in str(raised.value)


def test_a_product_without_its_text_names_the_url() -> None:
    def fetch(url: str) -> bytes:
        if url == LIST_URL:
            return (FIXTURES / "list.json").read_bytes()
        return b'{"id": "a"}'

    with pytest.raises(
        ShapeError, match=r"api\.weather\.gov/products/d016c6a7.*missing productText"
    ):
        _ = recent_flights(fetch, NOW)
