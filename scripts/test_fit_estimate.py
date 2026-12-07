#!/usr/bin/env python3
"""Checks scripts/fit-estimate.py without the network (plan 08, stage C).

AWDB's answers were recorded on 2026-12-07 with --record, one gzipped file per
run, under scripts/fixtures/fit-estimate/: Marble Mountain's 21 mornings at
June Lake and Pepper Creek, and Lone Butte's 12 at Spencer Meadow, Surprise
Lakes and Pepper Creek. The readings are The Columbian's, from the old page's
"calibration" lists in reference/artifact-2026-12-02/climo.json.

The test that the script lost nothing: fitted to the readings each of the
config's formulas was fitted to, it gives the config's coefficients,
intercepts, readings counts and leave-one-out errors. Three of the five come
out exactly from AWDB as it answers today. The two with Pepper Creek come out
exactly once two of its morning depths are the ones the old page had: AWDB
has changed them since (see test_pepper_creek_changed_on_two_mornings).

Usage: python3 -I scripts/test_fit_estimate.py
"""

import contextlib
import copy
import datetime as dt
import importlib.util
import io
import json
import sys
import tempfile
from pathlib import Path

SCRIPT = Path(__file__).with_name("fit-estimate.py")
spec = importlib.util.spec_from_file_location("fit_estimate", SCRIPT)
assert spec is not None and spec.loader is not None
fit = importlib.util.module_from_spec(spec)
sys.modules[spec.name] = fit  # dataclasses look their module up here
spec.loader.exec_module(fit)

# Loading the script put this folder and the pipeline on the path.
from ground_config import DRAFT_KEY  # noqa: E402
from pipeline.json_shape import ShapeError  # noqa: E402
from pipeline.mountain_fields import Key  # noqa: E402
from pipeline.mountain_read import to_mountain  # noqa: E402
from pipeline.web import SourceError  # noqa: E402

REPO = Path(__file__).resolve().parent.parent
FIXTURES = Path(__file__).parent / "fixtures" / "fit-estimate"
ST_HELENS = json.loads((REPO / "mountains" / "mt-st-helens.json").read_text())
CLIMO = json.loads((REPO / "reference" / "artifact-2026-12-02" / "climo.json").read_text())

# The old page's climo.json: each sno-park's calibration list and its fields.
CALIBRATION = "calibration"
CALIBRATION_DATE = "date"
CALIBRATION_REPORTED = "reported"
CALIBRATION_ESTIMATE = "est"
CALIBRATION_METHOD = "method"

MARBLE = "marble"
LONE_BUTTE = "lonebutte"
JUNE_LAKE, PEPPER_CREEK, SPENCER_MEADOW, SURPRISE_LAKES = "jl", "pc", "sm", "sl"
MARBLE_FIXTURE = FIXTURES / "marble-awdb.json.gz"
LONE_BUTTE_FIXTURE = FIXTURES / "lonebutte-awdb.json.gz"

PARK = {park[Key.KEY]: park for park in ST_HELENS[Key.PARKS]}
TRIPLET = {station[Key.KEY]: station[Key.TRIPLET] for station in ST_HELENS[Key.STATIONS]}
MARBLE_STATIONS = {key: TRIPLET[key] for key in (JUNE_LAKE, PEPPER_CREEK)}
LONE_BUTTE_STATIONS = {key: TRIPLET[key] for key in (SPENCER_MEADOW, SURPRISE_LAKES, PEPPER_CREEK)}


def config_formulas(park: str) -> list[list[dict]]:
    return PARK[park][Key.SNOW][Key.PARTS]


def calibration(park: str) -> list[dict]:
    return CLIMO["parks"][park][CALIBRATION]


def readings_of(rows: list[dict]) -> list:
    return [fit.Reading(dt.date.fromisoformat(r[CALIBRATION_DATE]), float(r[CALIBRATION_REPORTED])) for r in rows]


def spec_of(formula: dict, intercept: bool) -> object:
    return fit.FormulaSpec(tuple(term[Key.STATION] for term in formula[Key.TERMS]), intercept)


# Marble Mountain's June Lake + Pepper Creek formula was fitted to the readings
# on which the old page had Pepper Creek's depth: the calibration rows whose
# method is this one, 20 of 21, as the config's count says.
MARBLE_BOTH = config_formulas(MARBLE)[0][0][Key.TERMS]
MARBLE_BOTH_METHOD = PARK[MARBLE][Key.SNOW][Key.OUTCOMES][0][Key.METHOD]


def marble_parts_and_readings() -> list[tuple[object, list]]:
    both, june_lake = config_formulas(MARBLE)[0]
    rows = calibration(MARBLE)
    with_pepper_creek = [r for r in rows if r[CALIBRATION_METHOD] == MARBLE_BOTH_METHOD]
    return [(spec_of(both, False), readings_of(with_pepper_creek)), (spec_of(june_lake, True), readings_of(rows))]


def lone_butte_parts_and_readings() -> list[tuple[object, list]]:
    (spencer,), (surprise_pepper, surprise) = config_formulas(LONE_BUTTE)
    rows = readings_of(calibration(LONE_BUTTE))
    return [(spec_of(spencer, False), rows), (spec_of(surprise_pepper, False), rows), (spec_of(surprise, False), rows)]


def depths_from(fixture: Path, stations: dict[str, str], park: str) -> dict:
    return fit.fetch_depths(fit.recorded(fixture), stations, readings_of(calibration(park)))


def old_page_pepper_creek(depths: dict) -> dict[dt.date, float]:
    """Pepper Creek's depth the old page had on each Marble Mountain morning, from its recorded estimate.

    The old page's estimate is 0.144 x June Lake + 1.546 x Pepper Creek, rounded
    to a tenth; SNOTEL depths are whole inches, so Pepper Creek's comes out of it.
    """
    june_lake, pepper_creek = (term[Key.COEFFICIENT] for term in MARBLE_BOTH)
    found: dict[dt.date, float] = {}
    for row in calibration(MARBLE):
        if row[CALIBRATION_METHOD] != MARBLE_BOTH_METHOD:
            continue
        day = dt.date.fromisoformat(row[CALIBRATION_DATE])
        found[day] = float(round((row[CALIBRATION_ESTIMATE] - june_lake * depths[JUNE_LAKE][day]) / pepper_creek))
    return found


def fitted_json(depths: dict, parts_and_readings: list[tuple[object, list]]) -> list[dict]:
    return [fit.formula_json(fit.fit_formula(s, rows, depths)) for s, rows in parts_and_readings]


CHANGED_MORNINGS = (dt.date(2015, 12, 23), dt.date(2016, 3, 2))


# --- The reproduction ---------------------------------------------------------------------


def test_readings_counts_pick_the_readings_each_formula_was_fitted_to() -> None:
    counts = [len(rows) for _, rows in marble_parts_and_readings() + lone_butte_parts_and_readings()]
    config = [f[Key.READINGS] for park in (MARBLE, LONE_BUTTE) for part in config_formulas(park) for f in part]
    assert counts == config == [20, 21, 12, 12, 12], (counts, config)


def test_june_lake_spencer_meadow_and_surprise_lakes_come_out_as_the_config_has_them() -> None:
    marble = fitted_json(depths_from(MARBLE_FIXTURE, MARBLE_STATIONS, MARBLE), marble_parts_and_readings())
    lone_butte = fitted_json(
        depths_from(LONE_BUTTE_FIXTURE, LONE_BUTTE_STATIONS, LONE_BUTTE), lone_butte_parts_and_readings()
    )
    ((_, june_lake),), ((spencer,), (_, surprise)) = config_formulas(MARBLE), config_formulas(LONE_BUTTE)
    assert marble[1] == june_lake, (marble[1], june_lake)
    assert lone_butte[0] == spencer, (lone_butte[0], spencer)
    assert lone_butte[2] == surprise, (lone_butte[2], surprise)


def test_the_pepper_creek_formulas_from_awdb_as_it_answers_today() -> None:
    """Close to the config's, not equal: AWDB changed two of Pepper Creek's mornings since."""
    marble = fitted_json(depths_from(MARBLE_FIXTURE, MARBLE_STATIONS, MARBLE), marble_parts_and_readings())
    lone_butte = fitted_json(
        depths_from(LONE_BUTTE_FIXTURE, LONE_BUTTE_STATIONS, LONE_BUTTE), lone_butte_parts_and_readings()
    )
    assert marble[0] == {
        Key.TERMS: [{Key.STATION: JUNE_LAKE, Key.COEFFICIENT: 0.149}, {Key.STATION: PEPPER_CREEK, Key.COEFFICIENT: 1.526}],
        Key.INTERCEPT: 0,
        Key.READINGS: 20,
        Key.LOO_ERROR_IN: 7.2,
    }, marble[0]
    assert lone_butte[1] == {
        Key.TERMS: [
            {Key.STATION: SURPRISE_LAKES, Key.COEFFICIENT: 0.355},
            {Key.STATION: PEPPER_CREEK, Key.COEFFICIENT: 0.817},
        ],
        Key.INTERCEPT: 0,
        Key.READINGS: 12,
        Key.LOO_ERROR_IN: 7.0,
    }, lone_butte[1]


def test_pepper_creek_changed_on_two_mornings() -> None:
    """The old page's estimates give Pepper Creek's depth it had; AWDB differs on two mornings only."""
    depths = depths_from(MARBLE_FIXTURE, MARBLE_STATIONS, MARBLE)
    old = old_page_pepper_creek(depths)
    differs = {day: (old[day], depths[PEPPER_CREEK].get(day)) for day in old if old[day] != depths[PEPPER_CREEK].get(day)}
    # 2015-12-23: the old page had 12 in; AWDB now has no 04:00 reading and 14 in at 03:00.
    # 2016-03-02: the old page had 3 in; AWDB now has 1 in.
    assert differs == {CHANGED_MORNINGS[0]: (12.0, 14.0), CHANGED_MORNINGS[1]: (3.0, 1.0)}, differs


def test_with_the_old_pages_pepper_creek_every_formula_comes_out_as_the_config_has_it() -> None:
    marble_depths = depths_from(MARBLE_FIXTURE, MARBLE_STATIONS, MARBLE)
    lone_butte_depths = depths_from(LONE_BUTTE_FIXTURE, LONE_BUTTE_STATIONS, LONE_BUTTE)
    old = old_page_pepper_creek(marble_depths)
    for depths in (marble_depths, lone_butte_depths):
        for day in CHANGED_MORNINGS:
            depths[PEPPER_CREEK][day] = old[day]
    marble = fitted_json(marble_depths, marble_parts_and_readings())
    lone_butte = fitted_json(lone_butte_depths, lone_butte_parts_and_readings())
    config = [f for park in (MARBLE, LONE_BUTTE) for part in config_formulas(park) for f in part]
    assert marble + lone_butte == config, (marble + lone_butte, config)


def test_the_morning_depths_give_the_old_pages_estimates() -> None:
    """The pairing is the old page's: its recorded Lone Butte estimates come out of these mornings too."""
    depths = depths_from(LONE_BUTTE_FIXTURE, LONE_BUTTE_STATIONS, LONE_BUTTE)
    old = old_page_pepper_creek(depths_from(MARBLE_FIXTURE, MARBLE_STATIONS, MARBLE))
    for day in CHANGED_MORNINGS:
        depths[PEPPER_CREEK][day] = old[day]
    (spencer,), (surprise_pepper, _) = config_formulas(LONE_BUTTE)

    def apply(formula: dict, day: dt.date) -> float:
        return sum(term[Key.COEFFICIENT] * depths[term[Key.STATION]][day] for term in formula[Key.TERMS])

    for row in calibration(LONE_BUTTE):
        day = dt.date.fromisoformat(row[CALIBRATION_DATE])
        estimate = round((apply(spencer, day) + apply(surprise_pepper, day)) / 2, 1)
        assert estimate == row[CALIBRATION_ESTIMATE], (day, estimate, row[CALIBRATION_ESTIMATE])


# --- The whole run ------------------------------------------------------------------------


def run_main(argv: list[str], fetch: object) -> tuple[int, str, str]:
    out, err = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        code = fit.main(argv, fetch)
    return code, out.getvalue(), err.getvalue()


def lone_butte_csv(folder: Path) -> Path:
    path = folder / "readings.csv"
    lines = [",".join(fit.READINGS_HEADER)]
    lines += [f"{r[CALIBRATION_DATE]},{r[CALIBRATION_REPORTED]}" for r in calibration(LONE_BUTTE)]
    path.write_text("\n".join(lines) + "\n")
    return path


def lone_butte_argv(readings: Path) -> list[str]:
    stations = [f"--station={key}={triplet}" for key, triplet in LONE_BUTTE_STATIONS.items()]
    return [str(readings), *stations, "--part", "sm", "--part", "sl+pc", "sl"]


def test_main_prints_a_snow_block_in_the_configs_shape() -> None:
    with tempfile.TemporaryDirectory() as folder:
        code, out, err = run_main(lone_butte_argv(lone_butte_csv(Path(folder))), fit.recorded(LONE_BUTTE_FIXTURE))
    assert code == 0, err
    block = json.loads(out)
    config = PARK[LONE_BUTTE][Key.SNOW]
    assert list(block) == list(config), (list(block), list(config))
    assert [o[Key.FORMULAS] for o in block[Key.OUTCOMES]] == [o[Key.FORMULAS] for o in config[Key.OUTCOMES]]
    assert block[Key.FIT] == {DRAFT_KEY: "what the readings are, who printed them, and when"}
    for outcome in block[Key.OUTCOMES]:
        assert set(outcome[Key.METHOD]) == {DRAFT_KEY} and set(outcome[Key.TYPICAL_ERROR_IN]) == {DRAFT_KEY}
    assert "sm: 12 readings, leave-one-out error 7.15 in" in err, err


def test_the_printed_block_reads_once_its_drafts_are_filled_and_not_before() -> None:
    with tempfile.TemporaryDirectory() as folder:
        _, out, _ = run_main(lone_butte_argv(lone_butte_csv(Path(folder))), fit.recorded(LONE_BUTTE_FIXTURE))
    block = json.loads(out)
    config = copy.deepcopy(ST_HELENS)
    lone_butte = next(p for p in config[Key.PARKS] if p[Key.KEY] == LONE_BUTTE)
    lone_butte[Key.SNOW] = block
    try:
        to_mountain(config, "draft")
    except ShapeError:
        pass
    else:
        raise AssertionError("a block with drafts in it was read")
    block[Key.FIT] = "The Columbian's readings"
    for outcome in block[Key.OUTCOMES]:
        outcome[Key.METHOD] = "Lone Butte estimate"
        outcome[Key.TYPICAL_ERROR_IN] = 7
    to_mountain(config, "filled")


def test_record_writes_what_recorded_answers() -> None:
    answers = {"https://example.test/a": "[1]", "https://example.test/b": "[]"}
    with tempfile.TemporaryDirectory() as folder:
        path = Path(folder) / "run.json.gz"
        fit.write_recording(path, answers)
        replay = fit.recorded(path)
        assert [replay(url).decode() for url in answers] == list(answers.values())
        try:
            replay("https://example.test/c")
        except fit.FitError as error:
            assert "no recorded answer" in str(error), error
        else:
            raise AssertionError("an unrecorded URL was answered")


def test_main_refuses_bad_input_naming_it() -> None:
    with tempfile.TemporaryDirectory() as folder:
        readings = lone_butte_csv(Path(folder))
        code, _, err = run_main([str(readings), "--station", "sm=776:WA:SNTL", "--part", "sx"], fit.recorded(LONE_BUTTE_FIXTURE))
    assert code == 1 and "formula 'sx'" in err, err


# --- Reading the inputs -------------------------------------------------------------------


def expect_fit_error(call: object, words: str) -> None:
    try:
        call()  # type: ignore[operator]
    except fit.FitError as error:
        assert words in str(error), (words, str(error))
    else:
        raise AssertionError(f"expected a FitError saying {words!r}")


def test_readings_are_read_oldest_first_and_blank_lines_skipped() -> None:
    readings = fit.parse_readings("date,depth_in\n2016-01-06,62\n\n2015-12-30, 60.5\n", "r.csv")
    assert readings == [fit.Reading(dt.date(2015, 12, 30), 60.5), fit.Reading(dt.date(2016, 1, 6), 62.0)], readings


def test_readings_refuse_a_wrong_header_a_repeated_date_and_a_bad_depth() -> None:
    expect_fit_error(lambda: fit.parse_readings("day,depth\n2016-01-06,62\n", "r.csv"), "expected the header")
    expect_fit_error(lambda: fit.parse_readings("date,depth_in\n2016-01-06,62\n2016-01-06,60\n", "r.csv"), "read twice")
    expect_fit_error(lambda: fit.parse_readings("date,depth_in\n2016-01-06,-3\n", "r.csv"), "outside 0")
    expect_fit_error(lambda: fit.parse_readings("date,depth_in\n2016-01-06,deep\n", "r.csv"), "r.csv:2")
    expect_fit_error(lambda: fit.parse_readings("date,depth_in\n", "r.csv"), "no readings")


def test_formulas_name_their_stations_and_an_intercept() -> None:
    stations = {"jl": "553:WA:SNTL", "pc": "1104:WA:SNTL"}
    assert fit.parse_formula("jl+pc", stations) == fit.FormulaSpec(("jl", "pc"), False)
    assert fit.parse_formula("jl+1", stations) == fit.FormulaSpec(("jl",), True)
    assert str(fit.parse_formula("jl+1", stations)) == "jl+1"
    for bad in ("1", "jl+jl", "jl+sm", "", "jl+1+pc"):
        expect_fit_error(lambda bad=bad: fit.parse_formula(bad, stations), "expected distinct station keys")


def test_stations_are_key_equals_triplet() -> None:
    assert fit.parse_station("jl=553:WA:SNTL") == ("jl", "553:WA:SNTL")
    for bad in ("jl553:WA:SNTL", "JL=553:WA:SNTL", "jl=553:WA"):
        expect_fit_error(lambda bad=bad: fit.parse_station(bad), "expected key=triplet")


# --- Fetching -----------------------------------------------------------------------------


def awdb_answer(values: dict[str, list[tuple[str, object]]]) -> bytes:
    return json.dumps(
        [
            {"stationTriplet": triplet, "data": [{"values": [{"date": t, "value": v} for t, v in points]}] if points else []}
            for triplet, points in values.items()
        ]
    ).encode()


def test_the_morning_url_asks_for_hourly_depths_to_four() -> None:
    url = fit.morning_url(["553:WA:SNTL", "1104:WA:SNTL"], dt.date(2016, 1, 20))
    assert url == (
        "https://wcc.sc.egov.usda.gov/awdbRestApi/services/v1/data?stationTriplets=553:WA:SNTL,1104:WA:SNTL"
        "&elements=SNWD&duration=HOURLY&beginDate=2016-01-20%2000:00&endDate=2016-01-20%2004:00"
    ), url


def test_the_morning_depth_is_the_last_reading_to_four() -> None:
    day = dt.date(2015, 12, 23)
    body = awdb_answer(
        {
            "553:WA:SNTL": [("2015-12-23 02:00", 66), ("2015-12-23 03:00", 67), ("2015-12-23 04:00", None)],
            "1104:WA:SNTL": [("2015-12-23 01:00", 12), ("2015-12-23 03:00", 900), ("2015-12-23 05:00", 16)],
            "776:WA:SNTL": [],
        }
    )
    stations = {"jl": "553:WA:SNTL", "pc": "1104:WA:SNTL", "sm": "776:WA:SNTL"}
    # June Lake: no value at 04:00, so 03:00's. Pepper Creek: 03:00 is a glitch and 05:00 is after four.
    assert fit.parse_morning(body, stations, day) == {"jl": 67.0, "pc": 12.0}
    expect_fit_error(lambda: fit.parse_morning(body, {"jl": "553:WA:SNTL"}, day), "was not asked for")


def test_polite_tries_a_failed_request_again() -> None:
    calls: list[str] = []

    def flaky(url: str) -> bytes:
        calls.append(url)
        if len(calls) < fit.FETCH_TRIES:
            raise SourceError(f"Fetching {url}: HTTP Error 500")
        return b"[]"

    with contextlib.redirect_stderr(io.StringIO()):
        assert fit.polite(flaky, gap_s=0, retry_s=0)("https://example.test") == b"[]"
    assert len(calls) == fit.FETCH_TRIES

    def broken(url: str) -> bytes:
        raise SourceError(f"Fetching {url}: HTTP Error 500")

    with contextlib.redirect_stderr(io.StringIO()):
        try:
            fit.polite(broken, gap_s=0, retry_s=0)("https://example.test")
        except SourceError:
            pass
        else:
            raise AssertionError("a request that always fails returned")


# --- Fitting ------------------------------------------------------------------------------


def synthetic(rows: list[tuple[float, float, float]]) -> tuple[list, dict]:
    """Readings and depths from (a, b, reported) rows, one a day from 2020-01-01."""
    days = [dt.date(2020, 1, 1) + dt.timedelta(days=i) for i in range(len(rows))]
    readings = [fit.Reading(day, row[2]) for day, row in zip(days, rows, strict=True)]
    depths = {"a": {day: row[0] for day, row in zip(days, rows, strict=True)}}
    depths["b"] = {day: row[1] for day, row in zip(days, rows, strict=True)}
    return readings, depths


def test_an_exact_formula_is_found_with_no_error() -> None:
    readings, depths = synthetic([(a, b, 0.5 * a + 2 * b) for a, b in ((10, 1), (20, 5), (30, 2), (40, 8), (50, 3))])
    fitted = fit.fit_formula(fit.FormulaSpec(("a", "b"), False), readings, depths)
    assert [round(c, 9) for c in fitted.coefficients] == [0.5, 2.0] and fitted.intercept == 0.0
    assert round(fitted.loo_error_in, 9) == 0.0


def test_an_intercept_is_fitted_when_asked() -> None:
    readings, depths = synthetic([(a, 0, 0.5 * a - 6) for a in (20, 30, 40, 50)])
    fitted = fit.fit_formula(fit.FormulaSpec(("a",), True), readings, depths)
    assert round(fitted.coefficients[0], 9) == 0.5 and round(fitted.intercept, 9) == -6.0, fitted


def test_leave_one_out_error_by_hand() -> None:
    # depth = c x a through zero; leaving out each reading in turn:
    # without (1, 2): c = (2x4 + 3x3) / (4 + 9) = 17/13, gives 17/13 for 2, off by 9/13
    # without (2, 4): c = (1x2 + 3x3) / (1 + 9) = 1.1, gives 2.2 for 4, off by 1.8
    # without (3, 3): c = (1x2 + 2x4) / (1 + 4) = 2, gives 6 for 3, off by 3
    readings, depths = synthetic([(1, 0, 2), (2, 0, 4), (3, 0, 3)])
    fitted = fit.fit_formula(fit.FormulaSpec(("a",), False), readings, depths)
    assert abs(fitted.loo_error_in - (9 / 13 + 1.8 + 3) / 3) < 1e-12, fitted.loo_error_in


def test_a_left_out_fit_below_zero_counts_as_zero() -> None:
    # Without the first reading, the fit through (2, 10) and (3, 20) is 10a - 10,
    # which gives -5 for a = 0.5: the page would show 0, so 0 is what is compared.
    readings, depths = synthetic([(0.5, 0, 0), (2, 0, 10), (3, 0, 20)])
    x = fit.design(fit.FormulaSpec(("a",), True), readings, depths)
    predicted = fit.loo_predictions(x, fit.np.array([r.depth_in for r in readings]))
    assert predicted[0] == 0.0, predicted


def test_a_formula_uses_only_readings_with_every_stations_depth() -> None:
    readings, depths = synthetic([(a, 1, a) for a in (10, 20, 30, 40, 50)])
    del depths["b"][readings[0].day]
    fitted = fit.fit_formula(fit.FormulaSpec(("a", "b"), False), readings, depths)
    assert fitted.readings == tuple(readings[1:]), fitted.readings


def test_too_few_readings_and_stations_that_move_together_are_refused() -> None:
    readings, depths = synthetic([(10, 1, 5), (20, 2, 9), (30, 3, 16)])
    expect_fit_error(lambda: fit.fit_formula(fit.FormulaSpec(("a", "b"), False), readings[:3], depths), "needs at least 4")
    readings, depths = synthetic([(a, 2 * a, a) for a in (10, 20, 30, 40, 50)])
    expect_fit_error(lambda: fit.fit_formula(fit.FormulaSpec(("a", "b"), False), readings, depths), "tell the terms apart")


def test_combinations_come_in_the_configs_order() -> None:
    parts = [["one"], ["first", "second"]]
    assert fit.combinations(parts) == [(0, 0), (0, 1), (0, None), (None, 0), (None, 1)]


if __name__ == "__main__":
    import types

    tests = [v for k, v in sorted(globals().items()) if k.startswith("test_") and isinstance(v, types.FunctionType)]
    for test in tests:
        test()
        print(f"ok {test.__name__}")
    print(f"{len(tests)} passed", file=sys.stderr)
