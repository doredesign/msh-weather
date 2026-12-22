"""Leave out a station depth the snow could not have reached (plan 16, ADR-0035).

Pure. A depth is compared with the station's last good one. It is refused when
it moved more than DEPTH_ALLOWANCE_IN beyond what the water gained explains:
up, after allowing SNOW_PER_WATER_IN of snow for each inch of water, or down.
The limits are wide, and a doubt is settled for the reading:

  - The water gained is the larger of what the snow's own scale and the
    precipitation gauge say, so one that lags cannot refuse a real storm.
  - With no water reading to compare, the depth is kept.
  - With nothing good for BELIEVE_AFTER, the station's new level is believed,
    unless it has sent the same number every time.

The first reading given may itself be the wrong one, and every good reading
after it would then look wrong. So when any is refused, the check also starts
from each reading that disagreed, and keeps the start that refuses fewest.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING

from pipeline.depth_check_settings import (
    BELIEVE_AFTER,
    DEPTH_ALLOWANCE_IN,
    DEPTH_RANGE_IN,
    SNOW_PER_WATER_IN,
)
from pipeline.station_settings import Element

if TYPE_CHECKING:
    import datetime as dt
    from collections.abc import Mapping, Sequence

    from pipeline.station_readings import Values

CHECK_ELEMENTS = (Element.DEPTH, Element.WATER, Element.PRECIP_TOTAL)


@dataclass(frozen=True)
class DepthReading:
    """One hour a station sent a depth, with what its other instruments said."""

    time: dt.datetime
    depth_in: float
    water_in: float | None
    precip_in: float | None


@dataclass(frozen=True)
class RefusedDepth:
    reading: DepthReading
    last_good: DepthReading
    water_gained_in: float


@dataclass(frozen=True)
class CheckedDepths:
    kept: tuple[DepthReading, ...]
    refused: tuple[RefusedDepth, ...]


def depth_readings(
    times: Sequence[dt.datetime], values: Mapping[str, Values]
) -> tuple[DepthReading, ...]:
    """A station's hours with a depth, from fetch_station_readings' lists of CHECK_ELEMENTS."""
    lowest, highest = DEPTH_RANGE_IN
    depths, waters, precips = (values[element] for element in CHECK_ELEMENTS)
    return tuple(
        DepthReading(time, depth, water, precip)
        for time, depth, water, precip in zip(times, depths, waters, precips, strict=True)
        if depth is not None and lowest <= depth < highest
    )


def water_gained(before: DepthReading, after: DepthReading) -> float | None:
    """The most water either instrument says was added; None when neither can say."""
    pairs = ((before.water_in, after.water_in), (before.precip_in, after.precip_in))
    gains = [late - early for early, late in pairs if early is not None and late is not None]
    return max(0.0, *gains) if gains else None


def _refusal(reading: DepthReading, last_good: DepthReading) -> RefusedDepth | None:
    gained = water_gained(last_good, reading)
    if gained is None:
        return None
    rise = reading.depth_in - last_good.depth_in
    is_too_high = rise - gained * SNOW_PER_WATER_IN > DEPTH_ALLOWANCE_IN
    is_too_low = -rise > DEPTH_ALLOWANCE_IN
    return RefusedDepth(reading, last_good, gained) if is_too_high or is_too_low else None


def _is_new_level(reading: DepthReading, last_good: DepthReading, sent: set[float]) -> bool:
    """Whether to start again from this reading; `sent` is every depth refused since."""
    is_one_number = sent == {reading.depth_in}
    return reading.time - last_good.time > BELIEVE_AFTER and not is_one_number


def _check_from(readings: Sequence[DepthReading], start: int) -> CheckedDepths:
    """The check with readings[start] taken as good; those before it count as refused."""
    last_good = readings[start]
    kept = [last_good]
    refused = [RefusedDepth(reading, last_good, 0.0) for reading in readings[:start]]
    sent: set[float] = set()
    for reading in readings[start + 1 :]:
        refusal = _refusal(reading, last_good)
        if refusal is not None and not _is_new_level(reading, last_good, sent):
            refused.append(refusal)
            sent.add(reading.depth_in)
            continue
        last_good = reading
        kept.append(reading)
        sent.clear()
    return CheckedDepths(tuple(kept), tuple(refused))


def check_depths(readings: Sequence[DepthReading]) -> CheckedDepths:
    """The readings, in time order, that could be right, and each one that could not."""
    if not readings:
        return CheckedDepths((), ())
    first = _check_from(readings, 0)
    disagreed = {refusal.reading.time for refusal in first.refused}
    others = [
        _check_from(readings, index)
        for index, reading in enumerate(readings)
        if reading.time in disagreed
    ]
    return min((first, *others), key=lambda checked: len(checked.refused))
