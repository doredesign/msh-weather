"""What a station measured over a window, and each rule for messy readings (plan 13)."""

import datetime as dt

from pipeline.source_score_settings import (
    MIN_WINDOW_HOURS,
    PREC_STEP_DOWN_IN,
    TEMP_MAX_GAP_HOURS,
    TEMP_MIN_HOURS_SHARE,
    TEMP_SPIKE_F,
    WATER_JUMP_IN,
    WET_DAY_MIN_IN,
    LeftOut,
)
from pipeline.source_truth import (
    HighLow,
    StationHours,
    Window,
    high_low,
    precip_rise,
    snow_share,
    spike_hours,
    whole_hour,
    without_spikes,
)

# Dec 16, 2026, midnight to midnight Pacific.
MIDNIGHT = dt.datetime(2026, 12, 16, 8, tzinfo=dt.UTC)
DAY = Window(MIDNIGHT, MIDNIGHT + dt.timedelta(days=1))


def at(hour: int) -> dt.datetime:
    """The given hour of the day, counted from its midnight."""
    return MIDNIGHT + dt.timedelta(hours=hour)


def hourly(values: list[float], first_hour: int = 0) -> dict[dt.datetime, float]:
    return {at(first_hour + index): value for index, value in enumerate(values)}


def steady(value: float, hours: int = 25) -> dict[dt.datetime, float]:
    return hourly([value] * hours)


# A day from 28 F before dawn to 39 F in the afternoon.
TEMPERATURES = hourly(
    [30, 29, 29, 28, 28, 28, 29, 30, 32, 34, 36, 37, 38, 39, 39, 38, 36, 35, 34, 33, 33, 32, 32, 31]
)


def without(values: dict[dt.datetime, float], *hours: int) -> dict[dt.datetime, float]:
    gone = {at(hour) for hour in hours}
    return {hour: value for hour, value in values.items() if hour not in gone}


def test_the_settings_these_tests_are_written_for() -> None:
    assert (TEMP_SPIKE_F, TEMP_MIN_HOURS_SHARE, TEMP_MAX_GAP_HOURS) == (10.0, 0.75, 2)
    assert (MIN_WINDOW_HOURS, PREC_STEP_DOWN_IN, WATER_JUMP_IN, WET_DAY_MIN_IN) == (
        6,
        0.3,
        1.0,
        0.3,
    )


def test_a_window_counts_its_hours_from_the_start_up_to_the_end() -> None:
    assert DAY.hours == 24
    assert DAY.each_hour(with_end=False)[-1] == at(23)
    assert DAY.each_hour(with_end=True)[-1] == at(24)


def test_a_moment_belongs_to_its_hour_in_utc() -> None:
    pacific = dt.timezone(dt.timedelta(hours=-8))
    moment = dt.datetime(2026, 12, 16, 4, 52, 17, tzinfo=pacific)
    assert whole_hour(moment) == dt.datetime(2026, 12, 16, 12, tzinfo=dt.UTC)


def test_the_high_and_low_are_the_highest_and_lowest_hour() -> None:
    assert high_low(TEMPERATURES, DAY) == HighLow(39, 28)


def test_the_hour_that_ends_the_day_belongs_to_the_next_day() -> None:
    # Midnight's reading closes the window; a warm one there is not this day's high.
    assert high_low({**TEMPERATURES, at(24): 50}, DAY) == HighLow(39, 28)


def test_a_temperature_spike_is_left_out_of_the_high_and_low() -> None:
    # One hour at 55 F between 36 and 38: more than 10 F above both neighbors.
    spiked = {**TEMPERATURES, at(11): 55.0}
    assert spike_hours(spiked) == {at(11)}
    assert high_low(without_spikes(spiked), DAY) == HighLow(39, 28)
    # And a dip the same way.
    dipped = {**TEMPERATURES, at(4): 10.0}
    assert spike_hours(dipped) == {at(4)}
    assert high_low(without_spikes(dipped), DAY) == HighLow(39, 28)


def test_a_sharp_change_that_stays_is_not_a_spike() -> None:
    # A front: 40 F, then 25 F and staying there. Far from one neighbor only.
    front = hourly([40, 40, 40, 25, 25, 25])
    assert spike_hours(front) == frozenset()
    # A rise of exactly the limit over both neighbors is kept: more than it is a spike.
    assert spike_hours(hourly([30, 40, 30])) == frozenset()
    assert spike_hours(hourly([30, 40.1, 30])) == {at(1)}


def test_an_hour_with_a_neighbor_missing_cannot_be_judged_and_is_kept() -> None:
    assert spike_hours(without({**TEMPERATURES, at(11): 55.0}, 12)) == frozenset()


def test_a_missing_hour_is_bridged() -> None:
    # The 28 F hours before dawn remain; the afternoon's 39 F has a twin.
    assert high_low(without(TEMPERATURES, 13), DAY) == HighLow(39, 28)
    assert high_low(without(TEMPERATURES, 6, 7), DAY) == HighLow(39, 28)


def test_a_run_of_missing_hours_leaves_the_day_out() -> None:
    # Three hours in a row gone, more than the two that are bridged.
    assert high_low(without(TEMPERATURES, 12, 13, 14), DAY) is LeftOut.LONG_GAP


def test_a_day_with_too_few_hours_gives_no_high_or_low() -> None:
    # 17 of 24 hours, in holes of two: under three quarters of the day.
    holes = without(TEMPERATURES, 1, 2, 5, 6, 9, 10, 13)
    assert len(holes) == 17
    assert high_low(holes, DAY) is LeftOut.TOO_FEW_HOURS
    assert high_low({}, DAY) is LeftOut.TOO_FEW_HOURS
    # 18 of 24 is three quarters, and enough.
    assert high_low(without(TEMPERATURES, 1, 2, 5, 6, 9, 10), DAY) == HighLow(39, 28)


def test_what_is_left_of_a_day_is_scored_from_the_refresh() -> None:
    # A refresh at 2 PM: the high so far that day is not in its window.
    afternoon = Window(at(14), at(24))
    assert high_low(TEMPERATURES, afternoon) == HighLow(39, 31)
    assert high_low(TEMPERATURES, Window(at(16), at(24))) == HighLow(36, 31)


def test_a_window_of_a_few_hours_is_not_scored() -> None:
    evening = Window(at(19), at(24))
    assert high_low(TEMPERATURES, evening) is LeftOut.SHORT_WINDOW
    assert precip_rise(steady(10.0), evening) is LeftOut.SHORT_WINDOW
    assert snow_share(StationHours({}, steady(10.0), steady(2.0)), evening) is LeftOut.SHORT_WINDOW


def test_precipitation_is_the_rise_of_the_total_across_the_window() -> None:
    # June Lake, Dec 16, 2026: 38.1 in at midnight, 38.9 in at the next.
    totals = hourly([38.1] * 8 + [38.3] * 8 + [38.6] * 8 + [38.9])
    assert precip_rise(totals, DAY) == 0.8
    # The total at the window's start is where the count begins.
    assert precip_rise(totals, Window(at(8), at(24))) == 0.6


def test_a_total_missing_at_either_end_leaves_the_day_out() -> None:
    totals = steady(12.0)
    assert precip_rise(without(totals, 0), DAY) is LeftOut.MISSING_READING
    assert precip_rise(without(totals, 24), DAY) is LeftOut.MISSING_READING
    # An hour missing between the two ends takes nothing from the rise.
    assert precip_rise(without(totals, 7, 8, 9), DAY) == 0.0


def test_a_total_that_wobbles_down_a_tenth_is_not_negative_rain() -> None:
    # 12.0 in, an hour at 11.9, back to 12.0, ending the day at 11.9.
    wobble = {**steady(12.0), at(5): 11.9, at(24): 11.9}
    assert precip_rise(wobble, DAY) == 0.0
    # A wobble of 0.3 in is still within the gauge's own noise.
    assert precip_rise({**steady(12.0), at(5): 11.7}, DAY) == 0.0


def test_a_total_that_steps_down_leaves_the_day_out() -> None:
    # A reset on Oct 1, or a correction by NRCS: 12.0 in, then 0.4 less.
    stepped = {**steady(12.0), **hourly([11.6] * 15, first_hour=10)}
    assert precip_rise(stepped, DAY) is LeftOut.STEP_DOWN
    # A dip and a recovery within the day too: the hours between are in doubt.
    assert precip_rise({**steady(12.0), at(5): 11.6}, DAY) is LeftOut.STEP_DOWN
    # The fall is counted from the highest total so far, not from the last hour.
    slide = {**steady(12.0), at(5): 11.8, at(6): 11.6, at(7): 12.0}
    assert precip_rise(slide, DAY) is LeftOut.STEP_DOWN


def test_the_share_of_snow_is_the_water_gained_over_the_precipitation() -> None:
    precip = hourly([20.0] * 12 + [20.5] * 12 + [21.0])
    all_snow = StationHours({}, precip, hourly([5.0] * 12 + [5.5] * 12 + [6.0]))
    half = StationHours({}, precip, hourly([5.0] * 12 + [5.2] * 12 + [5.5]))
    assert snow_share(all_snow, DAY) == 1.0
    assert snow_share(half, DAY) == 0.5


def test_the_share_is_held_between_none_and_all() -> None:
    precip = hourly([20.0] * 12 + [20.5] * 12 + [21.0])
    # Rain on snow, melting it: the water fell while 1.0 in came down.
    melting = StationHours({}, precip, hourly([5.0] * 12 + [4.8] * 12 + [4.6]))
    assert snow_share(melting, DAY) == 0.0
    # The pillow gained more than the gauge caught.
    drifting = StationHours({}, precip, hourly([5.0] * 12 + [5.8] * 12 + [6.4]))
    assert snow_share(drifting, DAY) == 1.0


def test_a_day_with_little_measured_is_not_scored_for_rain_or_snow() -> None:
    damp = StationHours({}, hourly([20.0] * 24 + [20.2]), steady(5.0))
    assert snow_share(damp, DAY) is None
    # 0.3 in is enough.
    wet = StationHours({}, hourly([20.0] * 24 + [20.3]), steady(5.0))
    assert snow_share(wet, DAY) == 0.0


def test_rain_or_snow_needs_the_precipitation_and_the_water_at_both_ends() -> None:
    precip = hourly([20.0] * 24 + [21.0])
    assert (
        snow_share(StationHours({}, precip, without(steady(5.0), 24)), DAY)
        is LeftOut.MISSING_READING
    )
    assert snow_share(StationHours({}, precip, {}), DAY) is LeftOut.MISSING_READING
    stepped = {**precip, at(5): 19.0}
    assert snow_share(StationHours({}, stepped, steady(5.0)), DAY) is LeftOut.STEP_DOWN


def test_water_that_jumps_in_an_hour_leaves_the_day_out() -> None:
    precip = hourly([20.0] * 24 + [21.0])
    # Surprise Lakes' pillow, Nov 2026: 3.5 in gone for an hour, then back.
    glitch = {**steady(5.0), at(9): 1.5}
    assert snow_share(StationHours({}, precip, glitch), DAY) is LeftOut.WATER_JUMP
    # An inch in an hour is the limit, not past it.
    fast = hourly([5.0] * 12 + [6.0] * 13)
    assert snow_share(StationHours({}, precip, fast), DAY) == 1.0
