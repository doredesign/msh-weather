"""What Peter saw falling, beside what each source's day said (plan 13, stage B).

mountains/<id>/observations.json holds what Peter saw himself. An observation
that says what was falling (`falling`: snow, mix, rain or none) at a sno-park
is listed in the source scorecard beside what each source's day at that
sno-park came to, in the page's own words and by the page's own thresholds
(forecast.py's precip_type), for every refresh that ran before he looked. It
is a list to read, not a statistic: one person's look at one moment, set
beside a whole day's share. Pure: parsed JSON in.
"""

import datetime as dt
from collections.abc import Sequence
from dataclasses import dataclass

from pipeline.json_shape import JsonObject, ShapeError, as_list, as_object, as_str, field
from pipeline.mountain import Mountain
from pipeline.score_inputs import parse_date
from pipeline.score_settings import OBSERVATION_TIME_FORMAT, OBSERVATIONS_FILE, ObservationField
from pipeline.settings import PACIFIC
from pipeline.source_entries import DayNumbers, Entry
from pipeline.source_log_settings import MIDDLE
from pipeline.source_score_settings import (
    OBSERVATION_FALLING,
    RAIN_SHARE_MAX,
    SNOW_SHARE_MIN,
    SOURCE_WET_MIN_IN,
    CardField,
    PrecipType,
)


@dataclass(frozen=True)
class Seen:
    """What was falling at a sno-park when Peter looked."""

    park: str
    date: dt.date
    time: str  # Pacific, as written
    moment: dt.datetime
    falling: PrecipType


def said_type(numbers: DayNumbers) -> PrecipType | None:
    """What a source's day came to; None when it gave no precipitation or no share to judge by."""
    if numbers.precip_in is None:
        return None
    if numbers.precip_in < SOURCE_WET_MIN_IN:
        return PrecipType.NONE
    if numbers.snow_share is None:
        return None
    if numbers.snow_share >= SNOW_SHARE_MIN:
        return PrecipType.SNOW
    return PrecipType.RAIN if numbers.snow_share <= RAIN_SHARE_MAX else PrecipType.MIX


def _moment(date: dt.date, time: str, where: str) -> dt.datetime:
    try:
        clock = dt.datetime.strptime(time, OBSERVATION_TIME_FORMAT).replace(tzinfo=PACIFIC)
    except ValueError as error:
        raise ShapeError(f"{where}: {time!r} is not a time like 12:00") from error
    return dt.datetime.combine(date, clock.time(), PACIFIC)


def read_seen(observations: object, mountain: Mountain) -> list[Seen]:
    """Each observation that says what was falling; one that does not is passed over."""
    where = OBSERVATIONS_FILE
    items = as_list(
        field(as_object(observations, where), ObservationField.OBSERVATIONS, where), where
    )
    parks = {park.key for park in mountain.parks}
    seen: list[Seen] = []
    for index, item in enumerate(items):
        here = f"{where} observations[{index}]"
        entry = as_object(item, here)
        if OBSERVATION_FALLING not in entry:
            continue
        falling = as_str(entry[OBSERVATION_FALLING], f"{here}.{OBSERVATION_FALLING}")
        if falling not in set(PrecipType):
            raise ShapeError(f"{here}.falling: {falling!r} is not one of {list(PrecipType)}")
        park = as_str(field(entry, ObservationField.PLACE, here), f"{here}.place")
        if park not in parks:
            raise ShapeError(f"{here}.place: {park!r} is not one of {sorted(parks)}")
        date = parse_date(as_str(field(entry, ObservationField.DATE, here), here), f"{here}.date")
        time = as_str(field(entry, ObservationField.TIME, here), f"{here}.time")
        moment = _moment(date, time, f"{here}.time")
        seen.append(Seen(park, date, time, moment, PrecipType(falling)))
    return seen


def _said(entry: Entry, seen: Seen) -> JsonObject | None:
    """What one refresh's sources said for the observation's day; None when it does not cover it."""
    if entry.refresh > seen.moment:
        return None
    day = next((day for day in entry.parks.get(seen.park, ()) if day.date == seen.date), None)
    if day is None:
        return None
    types = {
        source: said_type(numbers) for source, numbers in day.numbers.items() if source != MIDDLE
    }
    return {
        CardField.REFRESH_UTC: entry.refresh_utc,
        CardField.LEAD_DAY: day.lead_day,
        CardField.SOURCES: {source: said for source, said in types.items() if said is not None},
    }


def observation_rows(seen: Sequence[Seen], entries: Sequence[Entry]) -> list[JsonObject]:
    """Each observation with what every earlier refresh's sources said for its day."""
    rows: list[JsonObject] = []
    for looked in sorted(seen, key=lambda looked: (looked.moment, looked.park)):
        said = [found for entry in entries if (found := _said(entry, looked)) is not None]
        rows.append(
            {
                CardField.DATE: str(looked.date),
                CardField.TIME: looked.time,
                CardField.PLACE: looked.park,
                CardField.FALLING: looked.falling,
                CardField.SAID: said,
            }
        )
    return rows
