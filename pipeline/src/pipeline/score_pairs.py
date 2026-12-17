"""The pairs for the report questions: the formula, and carrying a report forward (plan 10).

Each pair is our number beside its actual. A reported depth makes one pair
by source, sno-park and date however many refreshes saw it, since the
reported depths log keeps one entry for each. A pair is shown but left out
of the numbers a retune would fit when its formula day had a station glitch,
or when its timing is unsure: a report written at midday on day r sits
between the readings dated r - 1 and r (each the depth at midnight ending
its date, Q-0021), and its date may be the page's edit date, so when the
formula over the readings dated r - 1, r and r + 1 spans more than the
report's rounding range, which day it describes matters more than its
rounding. Peter's measurements have a known time, so they are never timing
unsure: each meets the formula at its hour, between the two readings either
side of it (Q-0022). Missing pairs are counted, never filled. Pure.
"""

import datetime as dt
import itertools
from collections import Counter
from collections.abc import Iterator, Mapping, Sequence
from dataclasses import dataclass
from dataclasses import field as dataclass_field
from statistics import fmean

from pipeline.json_shape import ShapeError
from pipeline.mountain import Mountain, Park
from pipeline.park_estimate import estimate_depth
from pipeline.report_settings import REPORT_MAX_AGE_DAYS, REPORT_MAX_CHANGE_IN, ReportSource
from pipeline.score_inputs import DailySeries, Missing, Readings
from pipeline.score_reports import ScoredReport
from pipeline.score_settings import (
    DEPTH_BANDS,
    ECHO_MIN_REPORTS,
    ECHO_SHARE,
    Gap,
    Grouping,
    LeftOut,
    Limits,
)

TIMING_DAYS = (-1, 0, 1)
ONE_DAY = dt.timedelta(days=1)
HOURS_PER_DAY = 24


@dataclass(frozen=True)
class Pair:
    """Our number beside its actual, with what it is grouped by."""

    place: str  # a sno-park or station key
    date: dt.date  # the actual's date
    ours: float
    actual: float
    groups: Mapping[Grouping, str]
    refresh_utc: str | None = None  # projections: the refresh that made our number
    half_width_in: float | None = None  # report actuals: half the rounding range
    left_out: LeftOut | None = None
    from_date: dt.date | None = None  # carry forward: the earlier report's date

    @property
    def miss(self) -> float:
        return self.ours - self.actual

    @property
    def hit(self) -> bool | None:
        """Whether the miss is within the actual's rounding; None for a station actual."""
        return None if self.half_width_in is None else abs(self.miss) <= self.half_width_in


@dataclass
class Tally:
    """One question's pairs, and the pairs that could not be made."""

    pairs: list[Pair] = dataclass_field(default_factory=list[Pair])
    gaps: Counter[Gap] = dataclass_field(default_factory=Counter[Gap])
    not_this_season: int = 0

    def count_missing(self, missing: Missing, gap: Gap) -> None:
        """Count a pair with no value: a gap in the season, none at all before it."""
        if missing is Missing.NOT_THIS_SEASON:
            self.not_this_season += 1
        elif missing is Missing.NO_VALUE:
            self.gaps[gap] += 1


@dataclass(frozen=True)
class Echo:
    """How often a source's reports sat within rounding of a station's reading."""

    source: str
    station: str
    reports: int  # reports with the station's reading on their date
    within: int

    @property
    def share(self) -> float | None:
        return None if self.reports == 0 else self.within / self.reports

    @property
    def flagged(self) -> bool:
        share = self.share
        return self.reports >= ECHO_MIN_REPORTS and share is not None and share > ECHO_SHARE


def depth_band(depth: float) -> str:
    return next(label for low, high, label in DEPTH_BANDS if low <= depth < high)


def season_groups(day: dt.date, depth: float) -> dict[Grouping, str]:
    """The month of the actual's date and the depth band of the actual."""
    return {Grouping.MONTH: f"{day:%Y-%m}", Grouping.DEPTH_BAND: depth_band(max(0.0, depth))}


def method_on(park: Park, readings: Readings, day: dt.date) -> str:
    """The formula the sno-park's estimate used on `day`, from that day's readings."""
    found = estimate_depth(park.estimate, readings.depths_by_date.get(day, {}))
    if found is None:
        raise ShapeError(
            f"data.json parks.{park.key}: a formula value on {day} the stations do not work out"
        )
    return found.method


def timing_unsure(series: DailySeries, day: dt.date, half_width_in: float) -> bool:
    """Whether the formula moved more than the rounding range across the report's date."""
    values = [
        value
        for offset in TIMING_DAYS
        if (value := series.clean_at(day + dt.timedelta(days=offset))) is not None
    ]
    return bool(values) and max(values) - min(values) > 2 * half_width_in


def _formula_days(report: ScoredReport) -> tuple[dt.date, ...]:
    """The readings the formula is taken from for this report."""
    if report.hour is None:
        return (report.date,)
    return (report.date - ONE_DAY, report.date)


def formula_for(series: DailySeries, report: ScoredReport) -> float | Missing:
    """The formula when the depth was seen: on its date, or at a measurement's hour."""
    end = series.value_at(report.date)
    if report.hour is None or isinstance(end, Missing):
        return end
    start = series.value_at(report.date - ONE_DAY)
    if isinstance(start, Missing):
        return start
    return start + (end - start) * report.hour / HOURS_PER_DAY


def _formula_left_out(
    series: DailySeries, sides: Sequence[tuple[ScoredReport, float]]
) -> LeftOut | None:
    """Why a pair is left out of fitting, from each report and its rounding range."""
    if any(day in series.glitches for report, _ in sides for day in _formula_days(report)):
        return LeftOut.GLITCH
    if any(
        report.hour is None and timing_unsure(series, report.date, width) for report, width in sides
    ):
        return LeftOut.TIMING_UNSURE
    return None


def formula_pairs(readings: Readings, mountain: Mountain, reports: Sequence[ScoredReport]) -> Tally:
    """Question 1: the formula on each report's date against the reported depth."""
    parks = {park.key: park for park in mountain.parks}
    tally = Tally()
    for report in reports:
        series = readings.parks[report.park]
        ours = formula_for(series, report)
        if isinstance(ours, Missing):
            tally.count_missing(ours, Gap.NO_FORMULA)
            continue
        groups = {
            Grouping.SNO_PARK: report.park,
            Grouping.METHOD: method_on(parks[report.park], readings, report.date),
            Grouping.SOURCE: report.source,
            **season_groups(report.date, report.depth_in),
        }
        left_out = _formula_left_out(series, ((report, report.half_width_in),))
        tally.pairs.append(
            Pair(
                report.park,
                report.date,
                ours,
                report.depth_in,
                groups,
                half_width_in=report.half_width_in,
                left_out=left_out,
            )
        )
    return tally


def _successive(
    reports: Sequence[ScoredReport], park: str
) -> Iterator[tuple[list[ScoredReport], ScoredReport]]:
    """Each report at the sno-park after the first, with the reports on the newest earlier date."""
    dated: dict[dt.date, list[ScoredReport]] = {}
    for report in sorted(reports, key=lambda r: r.date):
        if report.park == park:
            dated.setdefault(report.date, []).append(report)
    for earlier, later in itertools.pairwise(sorted(dated)):
        for report in dated[later]:
            yield dated[earlier], report


def _carried(
    readings: Readings, park: Park, earlier: Sequence[ScoredReport], later: ScoredReport
) -> Pair | Missing:
    """The earlier date's reports carried forward to `later`'s date, against it."""
    series = readings.parks[park.key]
    then, now = formula_for(series, earlier[0]), formula_for(series, later)
    if isinstance(then, Missing):
        return then
    if isinstance(now, Missing):
        return now
    change = now - then
    age = (later.date - earlier[0].date).days
    inside = age <= REPORT_MAX_AGE_DAYS and abs(change) < REPORT_MAX_CHANGE_IN
    groups = {
        Grouping.SNO_PARK: park.key,
        Grouping.LIMITS: Limits.INSIDE if inside else Limits.OUTSIDE,
        Grouping.METHOD: method_on(park, readings, later.date),
        Grouping.SOURCE: later.source,
        **season_groups(later.date, later.depth_in),
    }
    left_out = _formula_left_out(
        series,
        (
            (earlier[0], fmean(r.half_width_in for r in earlier)),
            (later, later.half_width_in),
        ),
    )
    return Pair(
        park.key,
        later.date,
        max(0.0, fmean(r.depth_in for r in earlier) + change),
        later.depth_in,
        groups,
        half_width_in=later.half_width_in,
        left_out=left_out,
        from_date=earlier[0].date,
    )


def carry_forward_pairs(
    readings: Readings, mountain: Mountain, reports: Sequence[ScoredReport]
) -> Tally:
    """Question 2: each sno-park's reports in date order, each carried forward to the next.

    A report pairs with the newest reports on an earlier date (their mean, as
    the carry forward rule takes it), moved by the formula's change between
    the two dates, whatever the rule's limits; each pair says whether it sat
    inside them.
    """
    tally = Tally()
    for park in mountain.parks:
        for earlier, report in _successive(reports, park.key):
            made = _carried(readings, park, earlier, report)
            if isinstance(made, Missing):
                tally.count_missing(made, Gap.NO_FORMULA)
            else:
                tally.pairs.append(made)
    return tally


def echo_checks(readings: Readings, reports: Sequence[ScoredReport], station: str) -> list[Echo]:
    """For each report source, how often its depth sat within rounding of the station's."""
    series = readings.stations[station]
    echoes: list[Echo] = []
    for source in ReportSource:
        compared = [
            (report, reading)
            for report in reports
            if report.source == source and (reading := series.clean_at(report.date)) is not None
        ]
        within = sum(
            1
            for report, reading in compared
            if abs(report.depth_in - reading) <= report.half_width_in
        )
        echoes.append(Echo(source, station, len(compared), within))
    return echoes
