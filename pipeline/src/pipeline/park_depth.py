"""The number the page shows for a sno-park: a reported depth carried forward, or the formula.

Plan 09's rule: the depth is the newest usable reported depth, moved by how
much the formula estimate changed since the report's date. With no usable
report it is the formula estimate as now. A report is usable when it is no
older than REPORT_MAX_AGE_DAYS, the formula can be worked out on its date and
now, and the formula moved less than REPORT_MAX_CHANGE_IN since. Pure: no
network, files or clock.
"""

import datetime as dt
from collections.abc import Mapping, Sequence
from dataclasses import dataclass

from pipeline.json_shape import ShapeError, as_list, as_number, as_object, as_str, field
from pipeline.report_check import ReportRejectedError, check_phrase
from pipeline.report_settings import (
    NUMBER_DECIMALS,
    REPORT_LIST_DAYS,
    REPORT_MAX_AGE_DAYS,
    REPORT_MAX_CHANGE_IN,
    BasisField,
    BasisReportField,
    ReportField,
    ReportSource,
    ReportStatus,
    Way,
)
from pipeline.settings import PARK_KEYS
from pipeline.web import HTTPS_SCHEME

SOURCE_ORDER = {source.value: index for index, source in enumerate(ReportSource)}


@dataclass(frozen=True)
class Report:
    """One entry of the state log: a depth someone reported at a sno-park."""

    source: str
    park: str
    date: dt.date
    depth_in: float
    phrase: str
    url: str


@dataclass(frozen=True)
class ParkDepth:
    depth_in: float | None  # the number the page shows
    way: Way
    basis: dict[str, object]  # JSON-ready (its enums are StrEnum): how it was worked out


@dataclass(frozen=True)
class _Judged:
    report: Report
    status: ReportStatus
    formula_then: float | None
    change: float | None


def parse_report(value: object, where: str) -> Report:
    """One log entry, narrowed and checked; raises ShapeError naming the field."""
    entry = as_object(value, where)
    source = as_str(field(entry, ReportField.SOURCE, where), f"{where}.source")
    park = as_str(field(entry, ReportField.PARK, where), f"{where}.park")
    date_text = as_str(field(entry, ReportField.DATE, where), f"{where}.date")
    depth_in = as_number(field(entry, ReportField.DEPTH_IN, where), f"{where}.depth_in")
    phrase = as_str(field(entry, ReportField.PHRASE, where), f"{where}.phrase")
    url = as_str(field(entry, ReportField.URL, where), f"{where}.url")
    if source not in SOURCE_ORDER:
        raise ShapeError(f"{where}.source: {source!r} is not one of {sorted(SOURCE_ORDER)}")
    if park not in PARK_KEYS:
        raise ShapeError(f"{where}.park: {park!r} is not one of {PARK_KEYS}")
    if depth_in < 0:
        raise ShapeError(f"{where}.depth_in: {depth_in} is below zero")
    if not url.startswith(HTTPS_SCHEME):
        raise ShapeError(f"{where}.url: {url!r} is not an https link")
    try:
        date = dt.date.fromisoformat(date_text)
        checked_phrase = check_phrase(phrase, where)
    except (ValueError, ReportRejectedError) as error:
        raise ShapeError(f"{where}: {error}") from error
    return Report(source, park, date, depth_in, checked_phrase, url)


def read_reports(log: object, park: str) -> tuple[Report, ...]:
    """This sno-park's reports from the parsed state log, in date order."""
    where = "reported depths log"
    entries = as_list(field(as_object(log, where), ReportField.REPORTS, where), where)
    reports = (parse_report(entry, f"{where}[{index}]") for index, entry in enumerate(entries))
    return tuple(sorted((r for r in reports if r.park == park), key=_date_order))


def _date_order(report: Report) -> tuple[dt.date, int]:
    return report.date, SOURCE_ORDER[report.source]


def _rounded(value: float | None) -> float | None:
    return None if value is None else round(value, NUMBER_DECIMALS)


def _candidates(reports: Sequence[Report], today: dt.date) -> list[Report]:
    """Each source's newest report within REPORT_LIST_DAYS, newest first."""
    listed = [r for r in reports if 0 <= (today - r.date).days <= REPORT_LIST_DAYS]
    newest: dict[str, Report] = {}
    for report in sorted(listed, key=_date_order):
        newest[report.source] = report
    return sorted(newest.values(), key=lambda r: (-r.date.toordinal(), SOURCE_ORDER[r.source]))


def _judge(
    report: Report,
    formula_series: Mapping[str, float],
    formula_now: float | None,
    today: dt.date,
) -> _Judged:
    then = formula_series.get(report.date.isoformat())
    change = None if then is None or formula_now is None else formula_now - then
    if (today - report.date).days > REPORT_MAX_AGE_DAYS:
        return _Judged(report, ReportStatus.TOO_OLD, then, change)
    if change is None:
        return _Judged(report, ReportStatus.NO_FORMULA, None, None)
    if abs(change) >= REPORT_MAX_CHANGE_IN:
        return _Judged(report, ReportStatus.CHANGED, then, change)
    return _Judged(report, ReportStatus.USED, then, change)


def _pick_newest(judged: list[_Judged]) -> list[_Judged]:
    """The newest usable date's reports stay used; older usable ones become older."""
    usable_dates = [j.report.date for j in judged if j.status is ReportStatus.USED]
    newest = max(usable_dates, default=None)
    return [
        _Judged(j.report, ReportStatus.OLDER, j.formula_then, j.change)
        if j.status is ReportStatus.USED and j.report.date != newest
        else j
        for j in judged
    ]


def _basis_entry(judged: _Judged) -> dict[str, object]:
    report = judged.report
    return {
        ReportField.SOURCE: report.source,
        ReportField.DATE: report.date.isoformat(),
        ReportField.DEPTH_IN: _rounded(report.depth_in),
        ReportField.PHRASE: report.phrase,
        ReportField.URL: report.url,
        BasisReportField.FORMULA_THEN_IN: _rounded(judged.formula_then),
        BasisReportField.CHANGE_IN: _rounded(judged.change),
        BasisReportField.STATUS: judged.status,
    }


def carry_forward(
    formula_series: Mapping[str, float],
    formula_now: float | None,
    reports: Sequence[Report],
    today: dt.date,
) -> ParkDepth:
    """The depth to show and its basis, from the formula and this sno-park's reports."""
    judged = _pick_newest(
        [_judge(r, formula_series, formula_now, today) for r in _candidates(reports, today)]
    )
    used = [j.report for j in judged if j.status is ReportStatus.USED]
    way = Way.REPORT if used and formula_now is not None else Way.FORMULA
    basis: dict[str, object] = {
        BasisField.WAY: way,
        BasisField.FORMULA_IN: _rounded(formula_now),
        BasisField.REPORTS: [_basis_entry(j) for j in judged],
    }
    if way is Way.FORMULA or formula_now is None:
        return ParkDepth(depth_in=_rounded(formula_now), way=way, basis=basis)
    # A used report always has the formula on its date (_judge), and all used
    # reports share one date.
    change = formula_now - formula_series[used[0].date.isoformat()]
    mean_depth = sum(r.depth_in for r in used) / len(used)
    depth_in = max(0.0, round(mean_depth + change, NUMBER_DECIMALS))
    return ParkDepth(depth_in=depth_in, way=way, basis=basis)


def season_reports(reports: Sequence[Report], season_start: dt.date) -> list[dict[str, object]]:
    """data.json's reported_depths: each report from season_start on, in date order."""
    in_season = sorted((r for r in reports if r.date >= season_start), key=_date_order)
    return [
        {
            ReportField.SOURCE: r.source,
            ReportField.DATE: r.date.isoformat(),
            ReportField.DEPTH_IN: _rounded(r.depth_in),
        }
        for r in in_season
    ]
