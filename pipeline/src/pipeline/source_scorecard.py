"""The source scorecard: how far each source was from the measurements (plan 13, stage B).

For each question, an `all` block and blocks by source, station, lead day and
month. A block gives the usable pairs, the distinct station days behind them
(the two refreshes of a day share a measurement, so pairs alone overstate how
much was measured), the pairs left out by reason, the bias (mean of ours minus
measured), the typical miss (mean absolute miss) and the worst miss with its
date and refresh. Beside them: the gaps, the days not yet over, what Peter saw
falling, and how close stage D is to being allowed. Pure.
"""

import datetime as dt
from collections import Counter
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from statistics import fmean

from pipeline.json_shape import JsonObject
from pipeline.source_entries import Entry
from pipeline.source_freezing import FlightCounts
from pipeline.source_pairs import PairKey, Scored, Tally, Unscored
from pipeline.source_score_settings import (
    MONTH_FORMAT,
    QUESTION_GROUPINGS,
    QUESTION_UNITS,
    RAIN_SHARE_MAX,
    READY_LEAD_DAYS,
    READY_MIN_DAYS,
    READY_MIN_PAIRS,
    READY_MIN_RAIN_DAYS,
    READY_MIN_SNOW_DAYS,
    READY_MIN_WET_DAYS,
    READY_SOURCE,
    SCORED_SOURCES,
    SNOW_SHARE_MIN,
    STAT_DECIMALS,
    CardField,
    Gap,
    Grouping,
    LeftOut,
    Question,
)
from pipeline.source_truth import StationHours, Window, spike_hours

SOURCE_ORDER = {name: index for index, name in enumerate(SCORED_SOURCES)}


@dataclass(frozen=True)
class Scores:
    """Everything the scorecard is built from."""

    entries: Sequence[Entry]
    tallies: Mapping[Question, Tally]
    wet_days: Mapping[tuple[str, dt.date], float]  # each wet station day's measured share of snow
    flights: FlightCounts
    observations: Sequence[JsonObject]
    readings: JsonObject  # readings_block's count of what each station sent


def _number(value: float) -> float:
    return round(value, STAT_DECIMALS)


def group_value(key: PairKey, grouping: Grouping) -> str:
    if grouping is Grouping.SOURCE:
        return key.source
    if grouping is Grouping.STATION:
        return key.place
    if grouping is Grouping.LEAD_DAY:
        return str(key.lead_day)
    return key.date.strftime(MONTH_FORMAT)


def _value_order(value: str) -> tuple[int, int, str]:
    """Sources in the scorecard's order, lead days by number, everything else by name."""
    return SOURCE_ORDER.get(value, len(SOURCE_ORDER)), int(value) if value.isdigit() else -1, value


def _worst(scored: Sequence[Scored]) -> JsonObject | None:
    if not scored:
        return None
    worst = max(scored, key=lambda pair: abs(pair.miss))
    return {
        CardField.MISS: _number(worst.miss),
        CardField.DATE: str(worst.key.date),
        CardField.REFRESH_UTC: worst.key.refresh_utc,
        CardField.STATION: worst.key.place,
        CardField.SOURCE: worst.key.source,
        CardField.LEAD_DAY: worst.key.lead_day,
    }


def pair_stats(scored: Sequence[Scored], left_out: Sequence[Unscored]) -> JsonObject:
    """Count, station days, reasons left out, bias, typical miss and worst miss of a group."""
    reasons = Counter(pair.reason for pair in left_out)
    misses = [pair.miss for pair in scored]
    return {
        CardField.PAIRS: len(scored),
        CardField.STATION_DAYS: len({(pair.key.place, pair.key.date) for pair in scored}),
        CardField.LEFT_OUT: {reason: reasons[reason] for reason in LeftOut},
        CardField.BIAS: _number(fmean(misses)) if misses else None,
        CardField.TYPICAL_MISS: _number(fmean(abs(miss) for miss in misses)) if misses else None,
        CardField.WORST_MISS: _worst(scored),
    }


def _grouped(tally: Tally, grouping: Grouping) -> JsonObject:
    keys = [pair.key for pair in (*tally.scored, *tally.left_out)]
    values = sorted({group_value(key, grouping) for key in keys}, key=_value_order)
    return {
        value: pair_stats(
            [pair for pair in tally.scored if group_value(pair.key, grouping) == value],
            [pair for pair in tally.left_out if group_value(pair.key, grouping) == value],
        )
        for value in values
    }


def question_block(question: Question, tally: Tally) -> JsonObject:
    return {
        CardField.UNIT: QUESTION_UNITS[question],
        CardField.ALL: pair_stats(tally.scored, tally.left_out),
        CardField.BY: {
            grouping: _grouped(tally, grouping) for grouping in QUESTION_GROUPINGS[question]
        },
        CardField.GAPS: {gap: tally.gaps[gap] for gap in Gap},
        CardField.NOT_DUE: tally.not_due,
    }


def _need(needed: int, have: int) -> JsonObject:
    return {CardField.NEEDED: needed, CardField.HAVE: have, CardField.MET: have >= needed}


def _all_met(needs: Sequence[JsonObject]) -> bool:
    return all(need[CardField.MET] is True for need in needs)


def _lead_needs(tallies: Sequence[Tally], days: JsonObject) -> JsonObject:
    """READY_SOURCE's usable pairs at each lead day: the fewest among the questions given."""
    needs: dict[str, JsonObject] = {}
    for lead_day in READY_LEAD_DAYS:
        counts = [
            sum(
                1
                for pair in tally.scored
                if pair.key.source == READY_SOURCE and pair.key.lead_day == lead_day
            )
            for tally in tallies
        ]
        needs[str(lead_day)] = _need(READY_MIN_PAIRS, min(counts))
    return {CardField.LEAD_DAY: needs, CardField.MET: _all_met([days, *needs.values()])}


def ready_block(scores: Scores) -> JsonObject:
    """Plan 13's minimums before stage D may start, beside what the log has so far."""
    days = _need(READY_MIN_DAYS, len({entry.today for entry in scores.entries}))
    shares = list(scores.wet_days.values())
    wet = _need(READY_MIN_WET_DAYS, len(shares))
    rain = _need(READY_MIN_RAIN_DAYS, sum(1 for share in shares if share <= RAIN_SHARE_MAX))
    snow = _need(READY_MIN_SNOW_DAYS, sum(1 for share in shares if share >= SNOW_SHARE_MIN))
    tallies = scores.tallies
    return {
        CardField.DAYS: days,
        CardField.TEMPERATURE: _lead_needs([tallies[Question.HIGH], tallies[Question.LOW]], days),
        CardField.PRECIPITATION: _lead_needs([tallies[Question.PRECIP]], days),
        CardField.RAIN_OR_SNOW: {
            CardField.WET_STATION_DAYS: wet,
            CardField.MOSTLY_RAIN_DAYS: rain,
            CardField.MOSTLY_SNOW_DAYS: snow,
            CardField.MET: _all_met([wet, rain, snow]),
        },
    }


def readings_block(readings: Mapping[str, StationHours], window: Window | None) -> JsonObject:
    """The hours asked of NRCS, and how many of them each station sent, by kind of reading."""
    if window is None:
        return {CardField.FROM_UTC: None, CardField.TO_UTC: None, CardField.STATIONS: {}}
    return {
        CardField.FROM_UTC: window.start.isoformat(),
        CardField.TO_UTC: window.end.isoformat(),
        CardField.STATIONS: {
            key: {
                CardField.HOURS: window.hours + 1,
                CardField.TEMPERATURE: len(station.temperature_f),
                CardField.PRECIP_TOTAL: len(station.precip_total_in),
                CardField.WATER: len(station.water_in),
                CardField.TEMPERATURE_SPIKES: len(spike_hours(station.temperature_f)),
            }
            for key, station in readings.items()
        },
    }


def _questions(scores: Scores) -> JsonObject:
    blocks = {question: question_block(question, scores.tallies[question]) for question in Question}
    rain_or_snow = blocks[Question.RAIN_OR_SNOW]
    rain_or_snow[CardField.NOT_WET] = scores.tallies[Question.RAIN_OR_SNOW].not_wet
    rain_or_snow[CardField.OBSERVATIONS] = list(scores.observations)
    blocks[Question.FREEZING_LEVEL][CardField.FLIGHTS] = {
        CardField.ONE_CROSSING: scores.flights.one_crossing,
        CardField.SEVERAL_CROSSINGS: scores.flights.several_crossings,
        CardField.BELOW_FREEZING: scores.flights.below_freezing,
    }
    return {str(question): block for question, block in blocks.items()}


def build_source_scorecard(scores: Scores, mountain_id: str, now: dt.datetime) -> JsonObject:
    """The whole scorecard, its keys in a fixed order."""
    ordered = sorted(scores.entries, key=lambda entry: entry.refresh)
    return {
        CardField.GENERATED_UTC: now.astimezone(dt.UTC).replace(microsecond=0).isoformat(),
        CardField.MOUNTAIN: mountain_id,
        CardField.ENTRIES: len(ordered),
        CardField.FIRST_REFRESH_UTC: ordered[0].refresh_utc if ordered else None,
        CardField.LAST_REFRESH_UTC: ordered[-1].refresh_utc if ordered else None,
        CardField.DAYS: len({entry.today for entry in ordered}),
        CardField.READINGS: scores.readings,
        CardField.QUESTIONS: _questions(scores),
        CardField.READY: ready_block(scores),
    }
