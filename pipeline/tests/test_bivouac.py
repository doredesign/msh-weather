"""The Bivouac's status, read off the Forest Service's page in each state it has been seen in
or could plausibly take (plan 11, stage D). The fetch failing is in test_golden.py, which runs
forecast.py's finish step."""

import datetime as dt
from pathlib import Path

import pytest

from pipeline.bivouac import AccessField, BivouacReading, access_json, read_bivouac

PAGES = Path(__file__).parent / "fixtures" / "bivouac"
URL = "https://www.fs.usda.gov/r06/giffordpinchot/recreation/trailhead-climbers-bivouac-summer-climbing-route"
LINE = (
    "12/01/2026: Forest Road 81-830 is closed and gated for the winter."
    " The road typically reopens in mid-June."
)
TODAY = dt.date(2026, 12, 17)
BOX_OPENING = (
    '<div class="quick-snapshot border-2px"><div class="margin-bottom-1">'
    '<span class="text-bold">Current Conditions</span>'
)
UNREAD = BivouacReading(is_open=None, badge=None, conditions=None, closes=None)


def saved_page(day: str) -> str:
    return (PAGES / f"forest-service-{day}.html").read_text(encoding="utf-8")


def made_up_page(status: str | None, conditions: str | None, details: str | None = None) -> str:
    """The parts of the Forest Service's page the reader looks at, as on 2026-12-05."""
    under = f'<div class="status__details">{details}</div>' if details is not None else ""
    status_div = f'<div class="status__heading text-bold">{status}</div>'
    heading = f'<div class="wfs-status">{status_div}{under}</div>' if status is not None else ""
    box = (
        f"{BOX_OPENING}\n          <div>{conditions}</div></div></div>"
        if conditions is not None
        else ""
    )
    return f"<html><body><article>{heading}<h1>Trailhead</h1>{box}</article></body></html>"


def test_status_and_line_as_on_2026_12_05() -> None:
    reading = read_bivouac(saved_page("2026-12-05"), dt.date(2026, 12, 5))
    assert reading == BivouacReading(
        is_open=False, badge="Site Closed", conditions=LINE, closes=None
    )


def test_the_line_under_the_status_as_on_2026_12_17() -> None:
    # The dated line moved under the status, out of the Current Conditions
    # box (Q-0023). Read from there, the page shows "Forest Service, Dec 1"
    # with it again, as it did before the move.
    reading = read_bivouac(saved_page("2026-12-17"), TODAY)
    assert reading == BivouacReading(
        is_open=False, badge="Site Temporarily Closed", conditions=LINE, closes=None
    )


def test_the_box_wins_over_the_line_under_the_status() -> None:
    # On 2026-12-05 both were there: "Closed for Winter" under the status,
    # the dated line in the box. The box's is the one the page has shown.
    page = made_up_page("Site Closed", LINE, details="Closed for Winter")
    assert read_bivouac(page, TODAY).conditions == LINE


def test_a_status_with_nothing_under_it_and_no_box_has_no_line() -> None:
    page = made_up_page("Site Temporarily Closed", None, details="  ")
    assert read_bivouac(page, TODAY).conditions is None


def test_neither_status_nor_line_reads_as_unknown() -> None:
    assert read_bivouac(made_up_page(None, None), TODAY) == UNREAD


def test_a_line_without_a_status_leaves_open_unknown() -> None:
    reading = read_bivouac(made_up_page(None, LINE), TODAY)
    assert reading == BivouacReading(is_open=None, badge=None, conditions=LINE, closes=None)


# The bug this holds: a status heading with no words in it read as a status
# that doesn't say closed, so the Bivouac was written as open.
def test_an_empty_status_reads_as_no_status_not_open() -> None:
    assert read_bivouac(made_up_page(" <b> </b> ", None), TODAY) == UNREAD


@pytest.mark.parametrize(
    "status",
    [
        pytest.param("&lt;script&gt;alert(1)&lt;/script&gt;", id="markup"),
        pytest.param("Site\x07Closed", id="control character"),
        pytest.param("Site Closed " * 20, id="too long"),
    ],
)
def test_a_status_that_is_not_a_short_plain_line_reads_as_no_status(status: str) -> None:
    assert read_bivouac(made_up_page(status, None), TODAY) == UNREAD


@pytest.mark.parametrize(
    "conditions",
    [
        pytest.param("   ", id="empty"),
        pytest.param("Road closed &lt;b&gt;today&lt;/b&gt;", id="markup"),
        pytest.param("Road\x07closed", id="control character"),
    ],
)
def test_a_line_that_is_not_plain_text_reads_as_no_line(conditions: str) -> None:
    reading = read_bivouac(made_up_page("Site Closed", conditions), TODAY)
    assert reading == BivouacReading(
        is_open=False, badge="Site Closed", conditions=None, closes=None
    )


def test_a_long_line_is_cut_to_its_first_600_characters() -> None:
    reading = read_bivouac(made_up_page("Site Open", "Snow on the road. " * 50), TODAY)
    assert reading.conditions is not None
    assert len(reading.conditions) == 600


# The bug this holds: a closing date that is no real day (a typo on the page)
# raised, and forecast.json lost the whole Bivouac status, badge and line too.
def test_a_closing_date_that_is_no_real_day_reads_as_no_date() -> None:
    line = "The gate closes on 13/45/2026."
    reading = read_bivouac(made_up_page("Site Open", line), TODAY)
    assert reading == BivouacReading(is_open=True, badge="Site Open", conditions=line, closes=None)


@pytest.mark.parametrize(
    ("closes", "is_open"),
    [
        pytest.param(dt.date(2026, 12, 1), False, id="passed"),
        pytest.param(TODAY, False, id="today"),
        pytest.param(dt.date(2026, 12, 20), True, id="still to come"),
        pytest.param(dt.date(2026, 5, 1), True, id="last winter's note"),
    ],
)
def test_an_open_status_with_a_passed_gate_date_is_closed(
    closes: dt.date, *, is_open: bool
) -> None:
    line = f"Forest Road 830 gate closes on {closes.month}/{closes.day}/{closes.year}."
    reading = read_bivouac(made_up_page("Site Open", line), TODAY)
    assert reading == BivouacReading(
        is_open=is_open, badge="Site Open", conditions=line, closes=closes
    )


def test_the_json_keeps_forecast_json_field_order_and_formats() -> None:
    reading = BivouacReading(
        is_open=False, badge="Site Closed", conditions=LINE, closes=dt.date(2026, 11, 15)
    )
    checked = dt.datetime(2026, 12, 4, 16, 20, 36, 512, tzinfo=dt.timezone(dt.timedelta(hours=-8)))
    assert list(access_json(reading, URL, checked).items()) == [
        (AccessField.OPEN, False),
        (AccessField.BADGE, "Site Closed"),
        (AccessField.CONDITIONS, LINE),
        (AccessField.CLOSES, "2026-11-15"),
        (AccessField.URL, URL),
        (AccessField.CHECKED_UTC, "2026-12-05T00:20:36+00:00"),
    ]


def test_the_json_writes_each_unread_field_as_null() -> None:
    written = access_json(UNREAD, URL, dt.datetime(2026, 12, 17, 13, 6, tzinfo=dt.UTC))
    read_fields = (AccessField.OPEN, AccessField.BADGE, AccessField.CONDITIONS, AccessField.CLOSES)
    assert [written[field] for field in read_fields] == [None, None, None, None]
