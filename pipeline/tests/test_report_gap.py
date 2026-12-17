"""msh-check's warning for a reported depth far from the formula (plan 09, stage E)."""

from pipeline.report_gap import report_gap_warnings

FS_URL = "https://www.fs.usda.gov/r06/giffordpinchot/recreation/sno-park-marble-mountain"


def report(depth_in: float, formula_then_in: float | None, status: str) -> dict[str, object]:
    return {
        "source": "forest_service",
        "date": "2026-12-14",
        "depth_in": depth_in,
        "phrase": 'about 8" of snow at Marble Mountain',
        "url": FS_URL,
        "formula_then_in": formula_then_in,
        "change_in": None,
        "status": status,
    }


def data_with(reports: list[dict[str, object]], err: int | None = 8) -> dict[str, object]:
    basis = {"way": "formula", "formula_in": 11.0, "stations": [], "reports": reports}
    return {"parks": {"marble": {"err": err, "basis": basis}}}


def test_a_report_more_than_twice_the_typical_error_away_is_warned() -> None:
    warnings = report_gap_warnings(data_with([report(30.0, 12.6, "changed")]))
    expected = (
        "data.json parks.marble: forest_service reported 30 in on 2026-12-14 "
        "('about 8\" of snow at Marble Mountain', changed), but the formula said 12.6 in "
        "that day, more than 16 in apart; check the page was read right"
    )
    assert warnings == [expected]


def test_a_report_within_twice_the_typical_error_is_not_warned() -> None:
    assert report_gap_warnings(data_with([report(8.0, 12.6, "used")])) == []


def test_no_formula_that_day_no_basis_or_no_estimate_means_no_warning() -> None:
    assert report_gap_warnings(data_with([report(30.0, None, "no_formula")])) == []
    assert report_gap_warnings({"parks": {"marble": {"err": 8}}}) == []
    assert report_gap_warnings(data_with([report(30.0, 2.0, "changed")], err=None)) == []
