"""What a station measured over a window, from its hourly readings (plan 13, stage B).

The measured side of every pair in the source scorecard: the highest and
lowest hourly temperature, the rise of the precipitation total, and the share
of that rise that stayed as water in the snow. A window is a forecast day,
midnight to midnight Pacific, or what was left of it when the refresh ran.

Readings are messy, and each rule for that has its setting in
source_score_settings.py: a temperature spike is left out of the high and the
low; a missing hour or two is bridged, a longer hole or too few hours leaves
the day out; a precipitation total that steps down leaves the day out and is
never counted as negative rain. Nothing missing is filled. Pure.
"""

import datetime as dt
import itertools
from collections.abc import Mapping
from dataclasses import dataclass

from pipeline.source_score_settings import (
    MIN_WINDOW_HOURS,
    PREC_STEP_DOWN_IN,
    READING_DECIMALS,
    TEMP_MAX_GAP_HOURS,
    TEMP_MIN_HOURS_SHARE,
    TEMP_SPIKE_F,
    WATER_JUMP_IN,
    WET_DAY_MIN_IN,
    LeftOut,
)

ONE_HOUR = dt.timedelta(hours=1)

# A station's readings of one kind by the hour they were taken, in UTC. An
# hour the station sent nothing for is absent.
type Hourly = Mapping[dt.datetime, float]


@dataclass(frozen=True)
class StationHours:
    """One station's hourly readings: degrees F, and two running totals in inches."""

    temperature_f: Hourly
    precip_total_in: Hourly
    water_in: Hourly  # the water in the snow


@dataclass(frozen=True)
class Window:
    """From `start` up to `end`, both on the hour, in UTC."""

    start: dt.datetime
    end: dt.datetime

    @property
    def hours(self) -> int:
        return (self.end - self.start) // ONE_HOUR

    def each_hour(self, *, with_end: bool) -> list[dt.datetime]:
        """Every hour from the start; the end itself only for a total read at both ends."""
        return [self.start + step * ONE_HOUR for step in range(self.hours + int(with_end))]


@dataclass(frozen=True)
class HighLow:
    high_f: float
    low_f: float


def whole_hour(moment: dt.datetime) -> dt.datetime:
    """The hour a moment falls in, in UTC."""
    return moment.astimezone(dt.UTC).replace(minute=0, second=0, microsecond=0)


def _fall(high: float, low: float) -> float:
    return round(high - low, READING_DECIMALS)


def spike_hours(temperatures: Hourly) -> frozenset[dt.datetime]:
    """Hours more than TEMP_SPIKE_F above both neighbors, or below both.

    An hour without a reading on each side cannot be judged, and is kept.
    """
    spikes: set[dt.datetime] = set()
    for hour, value in temperatures.items():
        before, after = temperatures.get(hour - ONE_HOUR), temperatures.get(hour + ONE_HOUR)
        if before is None or after is None:
            continue
        above = min(value - before, value - after)
        below = min(before - value, after - value)
        if max(above, below) > TEMP_SPIKE_F:
            spikes.add(hour)
    return frozenset(spikes)


def without_spikes(temperatures: Hourly) -> dict[dt.datetime, float]:
    spikes = spike_hours(temperatures)
    return {hour: value for hour, value in temperatures.items() if hour not in spikes}


def _longest_gap(present: list[bool]) -> int:
    """The longest run of missing hours."""
    runs = (
        len(list(run))
        for missing, run in itertools.groupby(present, key=lambda p: not p)
        if missing
    )
    return max(runs, default=0)


def high_low(temperatures: Hourly, window: Window) -> HighLow | LeftOut:
    """The highest and lowest hourly temperature in the window, spikes already out."""
    if window.hours < MIN_WINDOW_HOURS:
        return LeftOut.SHORT_WINDOW
    hours = window.each_hour(with_end=False)
    found = [temperatures[hour] for hour in hours if hour in temperatures]
    if len(found) < TEMP_MIN_HOURS_SHARE * len(hours):
        return LeftOut.TOO_FEW_HOURS
    if _longest_gap([hour in temperatures for hour in hours]) > TEMP_MAX_GAP_HOURS:
        return LeftOut.LONG_GAP
    return HighLow(max(found), min(found))


def precip_rise(totals: Hourly, window: Window) -> float | LeftOut:
    """How far the precipitation total rose across the window, in inches."""
    if window.hours < MIN_WINDOW_HOURS:
        return LeftOut.SHORT_WINDOW
    first, last = totals.get(window.start), totals.get(window.end)
    if first is None or last is None:
        return LeftOut.MISSING_READING
    highest = first
    for hour in window.each_hour(with_end=True):
        total = totals.get(hour)
        if total is None:
            continue
        if _fall(highest, total) > PREC_STEP_DOWN_IN:
            return LeftOut.STEP_DOWN
        highest = max(highest, total)
    return max(0.0, _fall(last, first))


def _water_jumped(water: Hourly, window: Window) -> bool:
    hours = window.each_hour(with_end=True)
    return any(
        abs(_fall(water[later], water[earlier])) > WATER_JUMP_IN
        for earlier, later in itertools.pairwise(hours)
        if earlier in water and later in water
    )


def snow_share(readings: StationHours, window: Window) -> float | LeftOut | None:
    """The share of the window's precipitation that stayed as water in the snow.

    The rise in the water in the snow over the rise in the precipitation
    total, held between 0 and 1. None when the station measured less than
    WET_DAY_MIN_IN, which is not a day to score rain or snow on.
    """
    rise = precip_rise(readings.precip_total_in, window)
    if isinstance(rise, LeftOut):
        return rise
    if rise < WET_DAY_MIN_IN:
        return None
    first, last = readings.water_in.get(window.start), readings.water_in.get(window.end)
    if first is None or last is None:
        return LeftOut.MISSING_READING
    if _water_jumped(readings.water_in, window):
        return LeftOut.WATER_JUMP
    return min(1.0, max(0.0, _fall(last, first) / rise))
