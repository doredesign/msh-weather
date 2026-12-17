"""Warnings for reported depths far from the formula (plan 09, stage E).

A report that sits further from the formula estimate on its own day than
REPORT_GAP_TYPICAL_ERRORS typical errors is most likely a misread page (an
elevation read as a depth, a range read as one number). msh-check logs a
warning for each, naming the report and the phrase it was read from, so it
shows in the run's log. A warning never fails the run: the change limit in
park_depth already keeps such a report from being used after a storm.
"""

from pipeline.json_shape import JsonObject, as_list, as_number, as_object, as_str, field
from pipeline.report_settings import (
    REPORT_GAP_TYPICAL_ERRORS,
    BasisField,
    BasisReportField,
    ParkDataField,
    ReportField,
)
from pipeline.settings import DATA_FILE, DataField

CHECK_THE_PAGE = "check the page was read right"


def _report_warning(where: str, report: JsonObject, limit: float) -> str | None:
    then = report.get(BasisReportField.FORMULA_THEN_IN)
    if then is None:
        return None
    depth = as_number(field(report, ReportField.DEPTH_IN, where), f"{where} depth_in")
    formula = as_number(then, f"{where} formula_then_in")
    if abs(depth - formula) <= limit:
        return None
    source = as_str(field(report, ReportField.SOURCE, where), f"{where} source")
    date = as_str(field(report, ReportField.DATE, where), f"{where} date")
    phrase = as_str(field(report, ReportField.PHRASE, where), f"{where} phrase")
    status = as_str(field(report, BasisReportField.STATUS, where), f"{where} status")
    reported = f"{source} reported {depth:g} in on {date} ({phrase!r}, {status})"
    formula_said = f"the formula said {formula:g} in that day"
    return (
        f"{where}: {reported}, but {formula_said}, more than {limit:g} in apart; {CHECK_THE_PAGE}"
    )


def _park_warnings(key: str, park: JsonObject) -> list[str]:
    where = f"{DATA_FILE} parks.{key}"
    typical_error = park.get(DataField.ERR)
    if ParkDataField.BASIS not in park or typical_error is None:
        return []
    limit = REPORT_GAP_TYPICAL_ERRORS * as_number(typical_error, f"{where}.err")
    basis = as_object(park[ParkDataField.BASIS], f"{where}.basis")
    reports = as_list(field(basis, BasisField.REPORTS, where), f"{where}.basis.reports")
    found = (
        _report_warning(where, as_object(value, f"{where}.basis.reports[{index}]"), limit)
        for index, value in enumerate(reports)
    )
    return [warning for warning in found if warning is not None]


def report_gap_warnings(data: object) -> list[str]:
    """One warning per reported depth far from the formula on its day."""
    parks = as_object(field(as_object(data, DATA_FILE), DataField.PARKS, DATA_FILE), DATA_FILE)
    warnings: list[str] = []
    for key, value in parks.items():
        warnings.extend(_park_warnings(key, as_object(value, f"{DATA_FILE} parks.{key}")))
    return warnings
