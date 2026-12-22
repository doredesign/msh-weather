"""The check on station depths (plan 16), on raw readings NRCS sent and on made up ones."""

import datetime as dt
from pathlib import Path
from typing import TYPE_CHECKING, cast

import pytest

from pipeline.depth_check import DepthReading, check_depths, depth_readings
from pipeline.depth_check_settings import DEPTH_ALLOWANCE_IN
from pipeline.json_shape import read_json
from pipeline.station_settings import AWDB_HOUR_FORMAT, AWDB_STANDARD_TIME, Element

if TYPE_CHECKING:
    from pipeline.station_readings import Values

READINGS = Path(__file__).parent / "fixtures" / "depth_check" / "readings.json"
START = dt.datetime(2026, 12, 10, tzinfo=dt.UTC)

type Row = tuple[str, float, float | None, float | None]


def real(name: str) -> list[DepthReading]:
    rows = cast("dict[str, list[Row]]", read_json(READINGS))[name]
    return [
        DepthReading(
            dt.datetime.strptime(time, AWDB_HOUR_FORMAT).replace(tzinfo=AWDB_STANDARD_TIME),
            depth,
            water,
            precip,
        )
        for time, depth, water, precip in rows
    ]


def hours(*depths: float, every: int = 1, water: float | None = 5.0) -> list[DepthReading]:
    """Depths `every` so many hours, with the water in the snow and the gauge unchanged."""
    return [
        DepthReading(START + dt.timedelta(hours=index * every), depth, water, water)
        for index, depth in enumerate(depths)
    ]


def refused(readings: list[DepthReading]) -> list[float]:
    return [refusal.reading.depth_in for refusal in check_depths(readings).refused]


def test_surprise_lakes_84_and_7_of_december_2026_are_refused() -> None:
    checked = check_depths(real("surprise_lakes_84_and_7"))
    assert [refusal.reading.depth_in for refusal in checked.refused] == [84, 7]
    assert checked.kept[-1].depth_in == 59


def test_spencer_meadows_173_is_refused_for_as_long_as_it_repeats() -> None:
    readings = real("spencer_meadow_173_repeating")
    assert set(refused(readings)) == {173}
    assert max(reading.depth_in for reading in check_depths(readings).kept) < 60


# The surprise the limits allow for: 26 to 49 in in an evening, with the
# snow's own scale hours behind.
def test_sheep_canyons_storm_of_january_2025_is_kept_whole() -> None:
    assert refused(real("sheep_canyon_storm")) == []


def test_a_move_of_exactly_the_allowance_is_kept_and_an_inch_more_is_not() -> None:
    top = 30 + DEPTH_ALLOWANCE_IN
    assert refused(hours(30, 30, top)) == []
    assert refused(hours(30, 30, top + 1)) == [top + 1]
    assert refused(hours(40, 40, 40 - DEPTH_ALLOWANCE_IN)) == []
    assert refused(hours(40, 40, 39 - DEPTH_ALLOWANCE_IN)) == [39 - DEPTH_ALLOWANCE_IN]


@pytest.mark.parametrize(("water", "precip"), [(7.0, 5.0), (5.0, 7.0), (None, 7.0)])
def test_water_from_either_instrument_explains_a_deep_storm(
    water: float | None, precip: float
) -> None:
    before = hours(30, 30)
    after = DepthReading(START + dt.timedelta(hours=9), 90, water, precip)
    assert refused([*before, after]) == []


def test_a_depth_with_no_water_reading_to_compare_is_kept() -> None:
    assert refused(hours(30, 30, 90, water=None)) == []


def test_a_new_level_that_lasts_is_believed_after_three_days() -> None:
    old, new = [30.0] * 12, [90.0, 91.0] * 5
    checked = check_depths(hours(*old, *new, every=12))
    assert checked.kept[-1].depth_in == 91
    assert len(checked.refused) == 6


def test_one_number_repeated_is_not_believed_however_long_it_lasts() -> None:
    checked = check_depths(hours(*[30.0] * 12, *[173.0] * 10, every=12))
    assert checked.kept[-1].depth_in == 30
    assert len(checked.refused) == 10


def test_a_wrong_first_reading_does_not_turn_the_good_ones_away() -> None:
    checked = check_depths(hours(173, 40, 41, 42))
    assert [reading.depth_in for reading in checked.kept] == [40, 41, 42]
    assert [refusal.reading.depth_in for refusal in checked.refused] == [173]


def test_no_readings_is_nothing_kept_and_nothing_refused() -> None:
    checked = check_depths([])
    assert (checked.kept, checked.refused) == ((), ())


def test_an_hour_with_no_depth_or_an_impossible_one_is_no_reading() -> None:
    times = tuple(START + dt.timedelta(hours=index) for index in range(4))
    values: dict[str, Values] = {
        Element.DEPTH: (12.0, None, -99.9, 400.0),
        Element.WATER: (3.0, 3.0, 3.0, 3.0),
        Element.PRECIP_TOTAL: (None, 9.0, 9.0, 9.0),
    }
    assert depth_readings(times, values) == (DepthReading(START, 12.0, 3.0, None),)
