"""The scorecard's reported depths, Peter's observations and model snow, narrowed (plan 10).

A reported depth carries a rounding range by how it was written: an amount
in words or in feet ("a foot", "two feet", "1.5 ft") is rounded more than a
number of inches ("about 8 inches"), and a depth Peter measured least of
all. A report's time of day is unknown; a measurement's is recorded, so it
carries its hour (Q-0022). Pure: parsed JSON in.
"""

import datetime as dt
from dataclasses import dataclass

from pipeline.json_shape import ShapeError, as_list, as_number, as_object, as_str, field
from pipeline.mountain import Mountain
from pipeline.park_depth import read_reports
from pipeline.reported_depth import INCH_UNIT, NUMERIC_AMOUNT, WORD_AMOUNT
from pipeline.score_inputs import parse_date
from pipeline.score_settings import (
    OBSERVATION_SOURCE,
    OBSERVATION_TIME_FORMAT,
    OBSERVATIONS_FILE,
    REPORT_ROUNDING,
    UNIT_STRIP,
    ObservationField,
    Rounding,
)
from pipeline.settings import FORECAST_LOG_FILE, DataField

MINUTES_PER_HOUR = 60


@dataclass(frozen=True)
class ScoredReport:
    """A depth someone saw at a sno-park, with how far off its wording lets it be."""

    source: str
    park: str
    date: dt.date
    depth_in: float
    half_width_in: float
    # Hours after midnight, Pacific, when the depth was seen: known for
    # Peter's measurements, None for a report, whose date may even be the
    # day its page was edited.
    hour: float | None = None


@dataclass(frozen=True)
class ModelDay:
    """One weather model's snow and precipitation for one day at one sno-park."""

    park: str
    date: dt.date
    model: str
    snow_in: float
    precip_in: float


@dataclass(frozen=True)
class ForecastIssue:
    issued: dt.date  # the UTC date forecast.py keys its log by
    days: tuple[ModelDay, ...]


def rounding_of(phrase: str, where: str) -> Rounding:
    """How the phrase wrote its depth: a number of inches, or words or feet."""
    numeric = NUMERIC_AMOUNT.search(phrase)
    if numeric is not None:
        unit = numeric.group("unit").strip(UNIT_STRIP)
        return Rounding.INCHES if INCH_UNIT.match(unit) else Rounding.WORDS_OR_FEET
    if WORD_AMOUNT.search(phrase) is not None:
        return Rounding.WORDS_OR_FEET
    raise ShapeError(f"{where}: no amount in the phrase {phrase!r} to judge its rounding")


def read_scored_reports(reports_log: object, mountain: Mountain) -> list[ScoredReport]:
    """Every reported depth at the mountain's sno-parks, with its rounding range."""
    scored: list[ScoredReport] = []
    for park in mountain.parks:
        for report in read_reports(reports_log, park.key):
            where = f"reported depths log {report.source} {park.key} {report.date}"
            half_width = REPORT_ROUNDING[rounding_of(report.phrase, where)]
            scored.append(
                ScoredReport(report.source, park.key, report.date, report.depth_in, half_width)
            )
    return scored


def _hour_of(text: str, where: str) -> float:
    """Hours after midnight from a 24 hour "HH:MM" time."""
    try:
        moment = dt.datetime.strptime(text, OBSERVATION_TIME_FORMAT)  # noqa: DTZ007 (a Pacific wall clock time, no date)
    except ValueError as error:
        raise ShapeError(f"{where}: {text!r} is not a time like 12:00") from error
    return moment.hour + moment.minute / MINUTES_PER_HOUR


def read_observations(observations: object, mountain: Mountain) -> list[ScoredReport]:
    """Peter's measured depths, each scored as the observation source."""
    where = OBSERVATIONS_FILE
    root = as_object(observations, where)
    parks = {park.key for park in mountain.parks}
    scored: list[ScoredReport] = []
    items = as_list(field(root, ObservationField.OBSERVATIONS, where), where)
    for index, item in enumerate(items):
        here = f"{where} observations[{index}]"
        entry = as_object(item, here)
        place = as_str(field(entry, ObservationField.PLACE, here), f"{here}.place")
        if place not in parks:
            raise ShapeError(f"{here}.place: {place!r} is not one of {sorted(parks)}")
        date_text = as_str(field(entry, ObservationField.DATE, here), f"{here}.date")
        depth = as_number(field(entry, ObservationField.SNOW_DEPTH_IN, here), f"{here} depth")
        if depth < 0:
            raise ShapeError(f"{here}.snow_depth_in: {depth} is below zero")
        date = parse_date(date_text, f"{here}.date")
        time_text = as_str(field(entry, ObservationField.TIME, here), f"{here}.time")
        scored.append(
            ScoredReport(
                OBSERVATION_SOURCE,
                place,
                date,
                depth,
                REPORT_ROUNDING[Rounding.MEASURED],
                hour=_hour_of(time_text, f"{here}.time"),
            )
        )
    return scored


def _model_days(value: object, park: str, where: str) -> list[ModelDay]:
    days: list[ModelDay] = []
    for index, item in enumerate(as_list(value, where)):
        here = f"{where}[{index}]"
        day = as_object(item, here)
        date = parse_date(as_str(field(day, DataField.DATE, here), here), f"{here}.date")
        models = as_object(field(day, DataField.MODELS, here), f"{here}.models")
        for model, amounts in models.items():
            there = f"{here}.models.{model}"
            numbers = as_object(amounts, there)
            days.append(
                ModelDay(
                    park,
                    date,
                    model,
                    as_number(field(numbers, DataField.SNOW_IN, there), f"{there}.snow_in"),
                    as_number(field(numbers, DataField.PRECIP_IN, there), f"{there}.precip_in"),
                )
            )
    return days


def read_issues(forecast_log: object, mountain: Mountain) -> list[ForecastIssue]:
    """Each issued forecast's model snow at the mountain's sno-parks, in issue order."""
    where = FORECAST_LOG_FILE
    forecasts = as_object(field(as_object(forecast_log, where), DataField.FORECASTS, where), where)
    issues: list[ForecastIssue] = []
    for issued_text, value in sorted(forecasts.items()):
        here = f"{where} forecasts.{issued_text}"
        issue = as_object(value, here)
        days = [
            day
            for park in mountain.parks
            for day in _model_days(field(issue, park.key, here), park.key, f"{here}.{park.key}")
        ]
        issues.append(ForecastIssue(parse_date(issued_text, here), tuple(days)))
    return issues
