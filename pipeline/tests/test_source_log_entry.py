"""One refresh's entry in the source log (plan 13, stage A), on the golden refresh."""

import copy
import gzip
import json
from pathlib import Path
from typing import cast

import pytest

from pipeline.json_shape import JsonObject, ShapeError, as_list, as_object
from pipeline.mountain import Mountain
from pipeline.mountain_read import config_path, read_mountain
from pipeline.source_log_entry import Extras, entry_path, log_entry
from pipeline.source_log_settings import (
    ROW_COLUMNS,
    CandidateField,
    CandidateSet,
    EntryField,
    FlightField,
    NumberField,
    PlaceKind,
    RowsField,
    SeriesField,
    Source,
)

GOLDEN = Path(__file__).parent / "fixtures" / "golden"
REFRESH = "2026-12-05T00:20:36+00:00"
STATION = "jl"
SNO_PARK = "marble"
SUMMIT = "summit"
NOTHING_EXTRA = Extras(None, ())


def golden(name: str) -> JsonObject:
    with gzip.open(GOLDEN / f"{name}.gz", "rt", encoding="utf-8") as file:
        return cast("JsonObject", json.load(file))


@pytest.fixture
def st_helens() -> Mountain:
    return read_mountain(config_path("mt-st-helens"))


@pytest.fixture
def forecast() -> JsonObject:
    return golden("forecast.json")


@pytest.fixture
def rows() -> JsonObject:
    return golden("rows.json")


def inside(container: object, *keys: str | int) -> JsonObject:
    """The object at a path, itself and not a copy, so a test can change it in place."""
    found = container
    for key in keys:
        found = cast("dict[str | int, object]", found)[key]
    return cast("JsonObject", found)


def place(entry: JsonObject, key: str) -> JsonObject:
    return as_object(as_object(entry[EntryField.PLACES], "places")[key], key)


def third_day(entry: JsonObject, key: str) -> JsonObject:
    return as_object(as_list(place(entry, key)[EntryField.DAYS], "days")[2], "day")


def test_an_entry_names_its_refresh_mountain_and_every_sources_run(
    forecast: JsonObject, rows: JsonObject, st_helens: Mountain
) -> None:
    entry = log_entry(forecast, rows, st_helens, NOTHING_EXTRA)

    assert entry[EntryField.REFRESH_UTC] == REFRESH
    assert entry[EntryField.MOUNTAIN] == "mt-st-helens"
    assert entry[EntryField.RUNS] == forecast["runs"]
    assert set(as_object(entry[EntryField.RUNS], "runs")) == set(Source)


def test_every_station_and_sno_park_is_a_place_of_its_kind(
    forecast: JsonObject, rows: JsonObject, st_helens: Mountain
) -> None:
    entry = log_entry(forecast, rows, st_helens, NOTHING_EXTRA)

    kinds = {
        key: as_object(block, key)[EntryField.KIND]
        for key, block in as_object(entry[EntryField.PLACES], "places").items()
    }
    assert kinds == {
        "jl": PlaceKind.STATION,
        "pc": PlaceKind.STATION,
        "sw": PlaceKind.STATION,
        "sm": PlaceKind.STATION,
        "sl": PlaceKind.STATION,
        "sc": PlaceKind.STATION,
        "marble": PlaceKind.SNO_PARK,
        "lonebutte": PlaceKind.SNO_PARK,
    }
    assert place(entry, STATION)[EntryField.ELEV_FT] == 3440
    assert place(entry, SNO_PARK)[EntryField.ELEV_FT] == 2700


def test_a_day_keeps_each_sources_numbers_as_the_forecast_wrote_them(
    forecast: JsonObject, rows: JsonObject, st_helens: Mountain
) -> None:
    entry = log_entry(forecast, rows, st_helens, NOTHING_EXTRA)

    day = third_day(entry, STATION)
    assert day[EntryField.DATE] == "2026-12-06"
    assert day[EntryField.PERIOD] == "day"
    assert day[EntryField.START] == "2026-12-06T08:00:00+00:00"
    assert day[EntryField.END] == "2026-12-07T08:00:00+00:00"
    assert as_object(day[EntryField.SOURCES], "sources")[Source.GFS] == {
        NumberField.TMAX_F: 39,
        NumberField.TMIN_F: 34,
        NumberField.PRECIP_IN: 0.0,
        NumberField.SNOW_IN: 0.0,
        NumberField.SNOW_SHARE: 0.17,
        NumberField.FRZ_FT: 6200.0,
        NumberField.WIND_MPH: 2,
        NumberField.GUST_MPH: 4,
        NumberField.WIND_DIR: "E",
    }
    # HRRR runs 48 hours, so it has no third day.
    assert Source.HRRR not in as_object(day[EntryField.SOURCES], "sources")


def test_a_days_middle_forecast_is_the_mid_of_each_number_with_no_snow_share(
    forecast: JsonObject, rows: JsonObject, st_helens: Mountain
) -> None:
    entry = log_entry(forecast, rows, st_helens, NOTHING_EXTRA)

    assert third_day(entry, STATION)[EntryField.MIDDLE] == {
        NumberField.TMAX_F: 37.5,
        NumberField.TMIN_F: 34.0,
        NumberField.PRECIP_IN: 0.0,
        NumberField.SNOW_IN: 0.0,
        NumberField.FRZ_FT: 6350.0,
        NumberField.WIND_MPH: 2.5,
        NumberField.GUST_MPH: 5.0,
        NumberField.WIND_DIR: "ESE",
    }


def test_a_number_no_source_gave_is_null_in_the_middle_and_in_the_source(
    forecast: JsonObject, rows: JsonObject, st_helens: Mountain
) -> None:
    changed = copy.deepcopy(forecast)
    day = inside(changed, "stations", STATION, "days", 2)
    day["frz"] = None
    day["wind_dir"] = None
    inside(day, "models", Source.GFS)["frz_ft"] = None

    logged = third_day(log_entry(changed, rows, st_helens, NOTHING_EXTRA), STATION)

    middle = as_object(logged[EntryField.MIDDLE], "middle")
    gfs = as_object(as_object(logged[EntryField.SOURCES], "sources")[Source.GFS], Source.GFS)
    assert (middle[NumberField.FRZ_FT], middle[NumberField.WIND_DIR]) == (None, None)
    assert gfs[NumberField.FRZ_FT] is None


def test_a_places_rows_are_the_forecasts_rows(
    forecast: JsonObject, rows: JsonObject, st_helens: Mountain
) -> None:
    entry = log_entry(forecast, rows, st_helens, NOTHING_EXTRA)

    given = as_object(as_object(rows[RowsField.PLACES], "places")[SNO_PARK], SNO_PARK)
    assert place(entry, SNO_PARK)[EntryField.ROWS] == given[RowsField.SOURCES]


def test_each_level_keeps_its_periods_and_its_series(
    forecast: JsonObject, rows: JsonObject, st_helens: Mountain
) -> None:
    entry = log_entry(forecast, rows, st_helens, NOTHING_EXTRA)

    levels = as_object(entry[EntryField.LEVELS], "levels")
    assert list(levels) == ["summit", "mid", "marble", "bivouac"]
    summit = as_object(levels[SUMMIT], SUMMIT)
    assert summit[EntryField.ELEV_FT] == 8363
    first = as_object(as_list(summit[EntryField.PERIODS], "periods")[0], "period")
    assert (first[EntryField.DATE], first[EntryField.PERIOD]) == ("2026-12-04", "Day")
    assert as_object(first[EntryField.MIDDLE], "middle")[NumberField.FRZ_FT] == 4300.0
    series = as_object(summit[EntryField.SERIES], "series")
    times = as_list(series[EntryField.TIMES], "times")
    golden_series = as_object(
        as_object(as_list(as_object(forecast["mountain"], "m")["levels"], "l")[0], "l")["series"],
        "series",
    )
    assert times == golden_series["times"]
    assert series[EntryField.SOURCES] == golden_series["models"]
    middle = as_object(series[EntryField.MIDDLE], "middle")
    assert [len(as_list(middle[name], name)) for name in SeriesField] == [len(times)] * 3
    assert middle[SeriesField.FRZ] == as_object(golden_series["frz"], "frz")["mid"]


def test_a_station_the_forecast_left_out_is_left_out_of_the_entry(
    forecast: JsonObject, rows: JsonObject, st_helens: Mountain
) -> None:
    changed = copy.deepcopy(forecast)
    del inside(changed, "stations")[STATION]

    entry = log_entry(changed, rows, st_helens, NOTHING_EXTRA)

    assert STATION not in as_object(entry[EntryField.PLACES], "places")
    assert len(as_object(entry[EntryField.PLACES], "places")) == 7


def test_rows_from_another_forecast_are_refused(
    forecast: JsonObject, rows: JsonObject, st_helens: Mountain
) -> None:
    stale = {**rows, RowsField.GENERATED_UTC: "2026-12-04T12:52:10+00:00"}

    with pytest.raises(ShapeError, match=r"rows\.json is from the forecast of 2026-12-04T12:52:10"):
        _ = log_entry(forecast, stale, st_helens, NOTHING_EXTRA)


@pytest.mark.parametrize("column", ROW_COLUMNS)
def test_a_rows_column_shorter_than_its_hours_is_refused(
    forecast: JsonObject, rows: JsonObject, st_helens: Mountain, column: RowsField
) -> None:
    changed = copy.deepcopy(rows)
    block = inside(changed, RowsField.PLACES, STATION, RowsField.SOURCES, Source.GFS)
    block[column] = as_list(block[column], column)[:-1]

    with pytest.raises(ShapeError, match=rf"jl\.sources\.gfs\.{column}: 48 values for 49 hours"):
        _ = log_entry(forecast, changed, st_helens, NOTHING_EXTRA)


def test_without_candidates_the_entry_has_no_candidates_field(
    forecast: JsonObject, rows: JsonObject, st_helens: Mountain
) -> None:
    entry = log_entry(forecast, rows, st_helens, NOTHING_EXTRA)

    assert EntryField.CANDIDATES not in entry
    assert entry[EntryField.FLIGHTS] == []


def test_candidate_sets_and_flights_are_kept_as_given(
    forecast: JsonObject, rows: JsonObject, st_helens: Mountain
) -> None:
    sets: JsonObject = {
        CandidateSet.RRFS: {
            CandidateField.RUN_UTC: "2026-12-04T18:00:00+00:00",
            CandidateField.START_UTC: "2026-12-04T18:00:00+00:00",
            CandidateField.PLACES: {STATION: {CandidateField.HOURS: [0, 3]}},
        }
    }
    candidates: JsonObject = {
        CandidateField.GENERATED_UTC: "2026-12-05T00:24:00+00:00",
        CandidateField.ERRORS: {CandidateSet.IFS_01: "Fetching the index: timed out"},
        CandidateField.SETS: sets,
    }
    flight: JsonObject = {
        FlightField.STATION: "SLE",
        FlightField.TIME_UTC: "2026-12-05T00:00:00+00:00",
        FlightField.PRODUCT_ID: "abc",
        FlightField.FREEZING_LEVELS_FT: [4200],
    }

    entry = log_entry(forecast, rows, st_helens, Extras(candidates, (flight,)))

    assert entry[EntryField.CANDIDATES] == sets
    assert entry[EntryField.FLIGHTS] == [flight]


def test_candidates_without_their_sets_are_refused(
    forecast: JsonObject, rows: JsonObject, st_helens: Mountain
) -> None:
    with pytest.raises(ShapeError, match=r"candidates\.json: missing sets"):
        _ = log_entry(forecast, rows, st_helens, Extras({}, ()))


def test_an_entry_lives_under_its_month_named_by_its_time_in_utc(tmp_path: Path) -> None:
    assert entry_path(tmp_path, REFRESH) == tmp_path / "2026-12" / "2026-12-05T002036Z.json"
    # 4:52 PM Pacific on New Year's Eve is already January in UTC.
    late = entry_path(tmp_path, "2026-12-31T16:52:10-08:00")
    assert late == tmp_path / "2027-01" / "2027-01-01T005210Z.json"


@pytest.mark.parametrize(
    ("refresh", "reason"),
    [("yesterday", "is not a time"), ("2026-12-05T00:20:36", "has no time zone")],
)
def test_a_refresh_time_that_is_not_one_is_refused(
    tmp_path: Path, refresh: str, reason: str
) -> None:
    with pytest.raises(ShapeError, match=reason):
        _ = entry_path(tmp_path, refresh)
