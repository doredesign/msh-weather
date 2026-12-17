import datetime as dt
import json
from dataclasses import dataclass

import pytest

from pipeline.json_shape import ShapeError, as_list, as_object, as_str, parse_json
from pipeline.park_depth import ParkDepth, Report, carry_forward, read_reports, season_reports
from pipeline.report_settings import (
    FOREST_SERVICE_MARBLE_URL,
    BasisField,
    BasisReportField,
    ReportField,
    ReportSource,
    ReportStatus,
    Way,
)
from pipeline.settings import MSHI_CONDITIONS_URL, PARK_LONE_BUTTE, PARK_MARBLE

TODAY = dt.date(2026, 12, 16)
FS = ReportSource.FOREST_SERVICE
MSHI = ReportSource.MSHI


def report(source: str, day: int, depth_in: float, park: str = PARK_MARBLE) -> Report:
    url = FOREST_SERVICE_MARBLE_URL if source == FS else MSHI_CONDITIONS_URL
    return Report(source, park, dt.date(2026, 12, day), depth_in, f"about {depth_in} in", url)


def series(**by_day: float) -> dict[str, float]:
    return {f"2026-12-{int(day[1:]):02d}": value for day, value in by_day.items()}


def statuses(result: ParkDepth) -> list[tuple[str, str]]:
    entries = as_list(as_object(json_basis(result), "basis")[BasisField.REPORTS], "reports")
    return [
        (
            as_str(entry[ReportField.SOURCE], "source"),
            as_str(entry[BasisReportField.STATUS], "status"),
        )
        for entry in (as_object(item, "report") for item in entries)
    ]


def json_basis(result: ParkDepth) -> object:
    return parse_json(json.dumps(result.basis), "basis")


@dataclass(frozen=True)
class Case:
    """One row of the rule's table: what goes in, then what should come out."""

    formula_series: dict[str, float]
    formula_now: float | None
    reports: list[Report]
    way: Way
    depth_in: float | None
    listed: list[tuple[str, str]]  # each listed report's (source, status), newest first


RULE_TABLE = [
    pytest.param(Case(series(d16=11.0), 11.0, [], Way.FORMULA, 11.0, []), id="no reports"),
    pytest.param(
        Case(
            series(d14=12.6, d16=11.0),
            11.0,
            [report(FS, 14, 8.0)],
            Way.REPORT,
            6.4,
            [(FS, ReportStatus.USED)],
        ),
        id="a fresh report with a small change",
    ),
    pytest.param(
        Case(
            series(d8=12.0, d16=11.0),
            11.0,
            [report(FS, 8, 8.0)],
            Way.FORMULA,
            11.0,
            [(FS, ReportStatus.TOO_OLD)],
        ),
        id="too old",
    ),
    pytest.param(
        Case(
            series(d14=4.0, d16=10.0),
            10.0,
            [report(FS, 14, 8.0)],
            Way.FORMULA,
            10.0,
            [(FS, ReportStatus.CHANGED)],
        ),
        id="too big a rise",
    ),
    pytest.param(
        Case(
            series(d14=16.0, d16=10.0),
            10.0,
            [report(FS, 14, 8.0)],
            Way.FORMULA,
            10.0,
            [(FS, ReportStatus.CHANGED)],
        ),
        id="too big a drop",
    ),
    pytest.param(
        Case(
            series(d16=11.0),
            11.0,
            [report(FS, 14, 8.0)],
            Way.FORMULA,
            11.0,
            [(FS, ReportStatus.NO_FORMULA)],
        ),
        id="formula missing on the report's day",
    ),
    pytest.param(
        Case(
            series(d14=12.6),
            None,
            [report(FS, 14, 8.0)],
            Way.FORMULA,
            None,
            [(FS, ReportStatus.NO_FORMULA)],
        ),
        id="no formula now",
    ),
    pytest.param(
        Case(
            series(d12=12.0, d14=12.6, d16=11.0),
            11.0,
            [report(MSHI, 12, 10.0), report(FS, 14, 8.0)],
            Way.REPORT,
            6.4,
            [(FS, ReportStatus.USED), (MSHI, ReportStatus.OLDER)],
        ),
        id="two reports, newest wins",
    ),
    pytest.param(
        Case(
            series(d14=12.6, d16=11.0),
            11.0,
            [report(FS, 14, 8.0), report(MSHI, 14, 10.0)],
            Way.REPORT,
            7.4,
            [(FS, ReportStatus.USED), (MSHI, ReportStatus.USED)],
        ),
        id="two on one day, their mean",
    ),
    pytest.param(
        Case(
            series(d10=2.0, d14=12.6, d16=11.0),
            11.0,
            [report(MSHI, 10, 12.0), report(FS, 14, 8.0)],
            Way.REPORT,
            6.4,
            [(FS, ReportStatus.USED), (MSHI, ReportStatus.CHANGED)],
        ),
        id="the plan's example",
    ),
    pytest.param(
        Case(
            series(d14=6.0, d16=1.0),
            1.0,
            [report(FS, 14, 3.0)],
            Way.REPORT,
            0.0,
            [(FS, ReportStatus.USED)],
        ),
        id="never below zero",
    ),
    pytest.param(
        Case(
            series(d10=12.0, d14=12.6, d16=11.0),
            11.0,
            [report(FS, 10, 9.0), report(FS, 14, 8.0)],
            Way.REPORT,
            6.4,
            [(FS, ReportStatus.USED)],
        ),
        id="a source's older report is superseded by its own newer one",
    ),
    pytest.param(
        Case(series(d16=11.0), 11.0, [report(FS, 17, 8.0)], Way.FORMULA, 11.0, []),
        id="a report after today is not listed",
    ),
]


@pytest.mark.parametrize("case", RULE_TABLE)
def test_the_rule(case: Case) -> None:
    result = carry_forward(case.formula_series, case.formula_now, case.reports, TODAY)
    assert (result.way, result.depth_in, statuses(result)) == (case.way, case.depth_in, case.listed)
    assert result.basis[BasisField.WAY] == case.way


def test_the_plans_example_basis_in_full() -> None:
    result = carry_forward(
        series(d10=2.0, d14=12.6, d16=11.0),
        11.0,
        [report(MSHI, 10, 12.0), report(FS, 14, 8.0)],
        TODAY,
    )
    assert json_basis(result) == {
        "way": "report",
        "formula_in": 11.0,
        "reports": [
            {
                "source": "forest_service",
                "date": "2026-12-14",
                "depth_in": 8.0,
                "phrase": "about 8.0 in",
                "url": FOREST_SERVICE_MARBLE_URL,
                "formula_then_in": 12.6,
                "change_in": -1.6,
                "status": "used",
            },
            {
                "source": "mshi",
                "date": "2026-12-10",
                "depth_in": 12.0,
                "phrase": "about 12.0 in",
                "url": MSHI_CONDITIONS_URL,
                "formula_then_in": 2.0,
                "change_in": 9.0,
                "status": "changed",
            },
        ],
    }


def test_a_too_old_report_keeps_its_formula_numbers_and_no_formula_has_none() -> None:
    old = carry_forward(series(d1=10.0, d16=11.0), 11.0, [report(FS, 1, 8.0)], TODAY)
    missing = carry_forward(series(d16=11.0), 11.0, [report(FS, 14, 8.0)], TODAY)
    entry = {
        "source": "forest_service",
        "date": "2026-12-01",
        "depth_in": 8.0,
        "phrase": "about 8.0 in",
        "url": FOREST_SERVICE_MARBLE_URL,
    }
    assert as_object(json_basis(old), "old")["reports"] == [
        entry | {"formula_then_in": 10.0, "change_in": 1.0, "status": "too_old"}
    ]
    assert as_object(json_basis(missing), "missing")["reports"] == [
        entry
        | {"date": "2026-12-14", "formula_then_in": None, "change_in": None, "status": "no_formula"}
    ]


def test_reports_older_than_the_list_window_are_left_out() -> None:
    result = carry_forward(
        {"2026-11-01": 3.0},
        11.0,
        [Report(FS, PARK_MARBLE, dt.date(2026, 11, 1), 3.0, "3 in", "https://x")],
        TODAY,
    )
    assert result.basis[BasisField.REPORTS] == []


def log_entry(**overrides: object) -> dict[str, object]:
    entry: dict[str, object] = {
        "source": "forest_service",
        "park": "marble",
        "date": "2026-12-14",
        "depth_in": 8,
        "phrase": 'about 8" of snow',
        "url": FOREST_SERVICE_MARBLE_URL,
        "seen_utc": "2026-12-16T13:00:00Z",
    }
    return entry | overrides


def test_read_reports_keeps_this_sno_parks_in_date_order() -> None:
    log = {
        "reports": [
            log_entry(date="2026-12-14"),
            log_entry(park=PARK_LONE_BUTTE),
            log_entry(source="mshi", date="2026-12-10", url=MSHI_CONDITIONS_URL),
        ]
    }
    assert read_reports(log, PARK_MARBLE) == (
        Report(
            MSHI, PARK_MARBLE, dt.date(2026, 12, 10), 8.0, 'about 8" of snow', MSHI_CONDITIONS_URL
        ),
        Report(
            FS,
            PARK_MARBLE,
            dt.date(2026, 12, 14),
            8.0,
            'about 8" of snow',
            FOREST_SERVICE_MARBLE_URL,
        ),
    )


@pytest.mark.parametrize(
    ("overrides", "message"),
    [
        ({"source": "wta"}, "source: 'wta' is not one of"),
        ({"park": "lot"}, "park: 'lot' is not one of"),
        ({"depth_in": -1}, "depth_in: -1.0 is below zero"),
        ({"url": "http://example.org"}, "is not an https link"),
        ({"date": "Dec 14"}, "Invalid isoformat"),
        ({"phrase": "<b>8</b>"}, "an angle bracket"),
        ({"depth_in": "8"}, "expected a number"),
    ],
)
def test_read_reports_refuses_a_bad_entry(overrides: dict[str, object], message: str) -> None:
    with pytest.raises(ShapeError, match=message):
        _ = read_reports({"reports": [log_entry(**overrides)]}, PARK_MARBLE)


def test_read_reports_refuses_a_log_without_its_list() -> None:
    with pytest.raises(ShapeError, match="missing reports"):
        _ = read_reports(parse_json("{}", "test"), PARK_MARBLE)


def test_season_reports_from_the_season_start_in_date_order() -> None:
    reports = [report(FS, 14, 8.0), report(MSHI, 10, 12.0), report(FS, 1, 2.0)]
    assert season_reports(reports, dt.date(2026, 12, 2)) == [
        {ReportField.SOURCE: MSHI, ReportField.DATE: "2026-12-10", ReportField.DEPTH_IN: 12.0},
        {ReportField.SOURCE: FS, ReportField.DATE: "2026-12-14", ReportField.DEPTH_IN: 8.0},
    ]
