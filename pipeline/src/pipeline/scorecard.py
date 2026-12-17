"""The scorecard: how far the page's rules were off, by every grouping (plan 10).

For each question and each grouping that applies, it gives the usable pair
count, the pairs left out and why, the bias (mean of ours minus actual), the
typical miss (mean absolute miss, as the formulas' typical errors are
measured), the worst miss with its date (and the refresh, for projections),
and, where the actual is a reported depth, the share of misses within the
report's rounding. Beside them: the gaps, each report source's echo check,
the refreshes missing from the estimate log, and how close each retune is
to being allowed. The scorecard covers the current season's readings only,
since its actuals are this refresh's season series. Pure.
"""

import datetime as dt
import itertools
from collections import Counter
from collections.abc import Sequence
from dataclasses import dataclass
from statistics import fmean

from pipeline.json_shape import JsonObject, ShapeError
from pipeline.mountain import Mountain
from pipeline.score_inputs import LogEntry, Readings
from pipeline.score_pairs import (
    Pair,
    Tally,
    carry_forward_pairs,
    echo_checks,
    formula_pairs,
)
from pipeline.score_projection import model_pairs, park_projection_pairs, station_projection_pairs
from pipeline.score_reports import ForecastIssue, ScoredReport
from pipeline.score_settings import (
    DEPTH_BANDS,
    ECHO_STATIONS,
    LISTED_QUESTIONS,
    QUESTION_GROUPINGS,
    REFRESHES_PER_DAY,
    REPORT_QUESTIONS,
    RETUNE_CARRY_FORWARD_MIN_PAIRS,
    RETUNE_FORMULA_MIN_BANDS,
    RETUNE_FORMULA_MIN_PAIRS,
    RETUNE_PROJECTION_LEADS,
    RETUNE_PROJECTION_MIN_DAYS,
    RETUNE_PROJECTION_MIN_PAIRS,
    STAT_DECIMALS,
    WINTER_MONTHS,
    CardField,
    Gap,
    Grouping,
    LeftOut,
    Question,
)

SEASON_GROUPINGS = (Grouping.MONTH, Grouping.DEPTH_BAND)
BAND_ORDER = {label: index for index, (_, _, label) in enumerate(DEPTH_BANDS)}


@dataclass(frozen=True)
class Inputs:
    readings: Readings
    entries: tuple[LogEntry, ...]
    issues: tuple[ForecastIssue, ...]
    reports: tuple[ScoredReport, ...]  # reported depths and Peter's observations


def _number(value: float) -> float:
    return round(value, STAT_DECIMALS)


def _usable(pairs: Sequence[Pair]) -> list[Pair]:
    return [pair for pair in pairs if pair.left_out is None]


def _worst(usable: Sequence[Pair]) -> JsonObject | None:
    if not usable:
        return None
    worst = max(usable, key=lambda pair: abs(pair.miss))
    found: JsonObject = {CardField.MISS_IN: _number(worst.miss), CardField.DATE: str(worst.date)}
    if worst.refresh_utc is not None:
        found[CardField.REFRESH_UTC] = worst.refresh_utc
    return found


def pair_stats(pairs: Sequence[Pair], *, with_hits: bool) -> JsonObject:
    """Count, reasons left out, bias, typical miss and worst miss of a group of pairs."""
    usable = _usable(pairs)
    left_out = Counter(pair.left_out for pair in pairs if pair.left_out is not None)
    misses = [pair.miss for pair in usable]
    stats: JsonObject = {
        CardField.PAIRS: len(usable),
        CardField.LEFT_OUT: {reason: left_out[reason] for reason in LeftOut},
        CardField.BIAS_IN: _number(fmean(misses)) if misses else None,
        CardField.TYPICAL_MISS_IN: _number(fmean(abs(miss) for miss in misses)) if misses else None,
        CardField.WORST_MISS: _worst(usable),
    }
    if with_hits:
        hits = [pair.hit is True for pair in usable]
        stats[CardField.HIT_SHARE] = _number(fmean(hits)) if hits else None
    return stats


def _value_order(value: str) -> tuple[int, int, str]:
    """Depth bands in band order, lead days by number, everything else by name."""
    return BAND_ORDER.get(value, -1), int(value) if value.isdigit() else -1, value


def _listed(pair: Pair) -> JsonObject:
    row: JsonObject = {CardField.DATE: str(pair.date)}
    if pair.from_date is not None:
        row[CardField.FROM_DATE] = str(pair.from_date)
    row.update({str(grouping): value for grouping, value in pair.groups.items()})
    row.update(
        {
            CardField.OURS_IN: _number(pair.ours),
            CardField.ACTUAL_IN: _number(pair.actual),
            CardField.MISS_IN: _number(pair.miss),
            CardField.ROUNDING_IN: pair.half_width_in,
            CardField.HIT: pair.hit,
            CardField.LEFT_OUT: pair.left_out,
        }
    )
    return row


def question_block(question: Question, tally: Tally) -> JsonObject:
    with_hits = question in REPORT_QUESTIONS
    by: JsonObject = {}
    for grouping in (*QUESTION_GROUPINGS[question], *SEASON_GROUPINGS):
        values = sorted({pair.groups[grouping] for pair in tally.pairs}, key=_value_order)
        by[grouping] = {
            value: pair_stats(
                [pair for pair in tally.pairs if pair.groups[grouping] == value],
                with_hits=with_hits,
            )
            for value in values
        }
    block: JsonObject = {
        CardField.ALL: pair_stats(tally.pairs, with_hits=with_hits),
        CardField.BY: by,
        CardField.GAPS: {gap: tally.gaps[gap] for gap in Gap},
        CardField.NOT_THIS_SEASON: tally.not_this_season,
    }
    if question in LISTED_QUESTIONS:
        ordered = sorted(
            tally.pairs, key=lambda pair: (pair.date, pair.place, _listed_source(pair))
        )
        block[CardField.LISTED] = [_listed(pair) for pair in ordered]
    return block


def _listed_source(pair: Pair) -> str:
    return pair.groups[Grouping.SOURCE]


def missing_refreshes(entries: Sequence[LogEntry]) -> int:
    """Refreshes short of REFRESHES_PER_DAY on each day strictly between the log's first and last.

    The first and last days are left out: the log may start or end partway
    through a day.
    """
    if not entries:
        return 0
    counts = Counter(entry.today for entry in entries)
    first, last = min(counts), max(counts)
    days = (first + dt.timedelta(days=step) for step in itertools.count(1))
    between = itertools.takewhile(lambda day: day < last, days)
    return sum(max(0, REFRESHES_PER_DAY - counts[day]) for day in between)


def _need(needed: int, have: int) -> JsonObject:
    return {CardField.NEEDED: needed, CardField.HAVE: have, CardField.MET: have >= needed}


def retune_block(tallies: dict[Question, Tally], entries: Sequence[LogEntry]) -> JsonObject:
    """Each retune's minimums from plan 10 beside the usable counts so far."""
    station_pairs = _usable(tallies[Question.PROJECTION_STATIONS].pairs)
    leads = Counter(pair.groups[Grouping.LEAD_DAY] for pair in station_pairs)
    winter_days = len({entry.today for entry in entries if entry.today.month in WINTER_MONTHS})
    days = _need(RETUNE_PROJECTION_MIN_DAYS, winter_days)
    lead_needs = {
        str(lead): _need(RETUNE_PROJECTION_MIN_PAIRS, leads[str(lead)])
        for lead in RETUNE_PROJECTION_LEADS
    }
    formula = _usable(tallies[Question.FORMULA].pairs)
    pairs_need = _need(RETUNE_FORMULA_MIN_PAIRS, len(formula))
    bands_need = _need(
        RETUNE_FORMULA_MIN_BANDS, len({pair.groups[Grouping.DEPTH_BAND] for pair in formula})
    )
    carried = _need(
        RETUNE_CARRY_FORWARD_MIN_PAIRS, len(_usable(tallies[Question.CARRY_FORWARD].pairs))
    )
    return {
        CardField.PROJECTION: {
            CardField.WINTER_DAYS: days,
            CardField.LEAD_DAY: lead_needs,
            CardField.MET: days[CardField.MET] is True
            and all(need[CardField.MET] is True for need in lead_needs.values()),
        },
        CardField.FORMULA: {
            CardField.USABLE_PAIRS: pairs_need,
            CardField.DEPTH_BANDS: bands_need,
            CardField.MET: pairs_need[CardField.MET] is True and bands_need[CardField.MET] is True,
        },
        CardField.CARRY_FORWARD: {
            CardField.USABLE_PAIRS: carried,
            CardField.MET: carried[CardField.MET],
        },
    }


def echo_block(inputs: Inputs, mountain: Mountain) -> list[JsonObject]:
    station = ECHO_STATIONS.get(mountain.id)
    if station is None:
        return []
    if station not in inputs.readings.stations:
        raise ShapeError(f"ECHO_STATIONS names {station!r}, not a station of {mountain.id}")
    return [
        {
            CardField.SOURCE: echo.source,
            CardField.STATION: echo.station,
            CardField.REPORTS: echo.reports,
            CardField.WITHIN_ROUNDING: echo.within,
            CardField.SHARE: None if echo.share is None else _number(echo.share),
            CardField.FLAGGED: echo.flagged,
        }
        for echo in echo_checks(inputs.readings, inputs.reports, station)
    ]


def build_scorecard(inputs: Inputs, mountain: Mountain) -> JsonObject:
    """The whole scorecard, its keys in a fixed order."""
    readings = inputs.readings
    tallies = {
        Question.FORMULA: formula_pairs(readings, mountain, inputs.reports),
        Question.CARRY_FORWARD: carry_forward_pairs(readings, mountain, inputs.reports),
        Question.PROJECTION_STATIONS: station_projection_pairs(readings, inputs.entries),
        Question.PROJECTION_SNO_PARKS: park_projection_pairs(inputs.entries, inputs.reports),
        Question.PROJECTION_MODELS: model_pairs(readings, mountain, inputs.entries, inputs.issues),
    }
    return {
        CardField.GENERATED_UTC: readings.refresh_utc,
        CardField.QUESTIONS: {
            question: question_block(question, tallies[question]) for question in Question
        },
        CardField.ECHO: echo_block(inputs, mountain),
        CardField.MISSING_REFRESHES: missing_refreshes(inputs.entries),
        CardField.RETUNE: retune_block(tallies, inputs.entries),
    }
