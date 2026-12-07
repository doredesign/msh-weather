"""The config's estimate rule gives update.py's old answers (est_marble, est_lonebutte).

The expected values are update.py's formulas written out by hand, as they
stood before plan 08 moved them into mountains/mt-st-helens.json.
"""

import pytest

from pipeline.mountain import Estimate, MeasuredAtBase, NearestStation, NoSnowNumber, SnowKind
from pipeline.mountain_read import config_path, read_mountain
from pipeline.park_estimate import (
    ParkEstimate,
    base_depth,
    estimate_depth,
    gives_base_number,
    snow_fields,
)

ST_HELENS = read_mountain(config_path("mt-st-helens"))
PARKS = {park.key: park for park in ST_HELENS.parks}


STATION_NAMES = {station.key: station.name for station in ST_HELENS.stations}


def estimate(key: str) -> Estimate:
    snow = PARKS[key].snow
    assert isinstance(snow, Estimate)
    return snow


def test_marble_with_june_lake_and_pepper_creek() -> None:
    got = estimate_depth(estimate("marble"), {"jl": 50.0, "pc": 10.0})
    assert got == ParkEstimate(0.144 * 50.0 + 1.546 * 10.0, "June Lake + Pepper Creek", 8)


def test_marble_with_june_lake_alone() -> None:
    got = estimate_depth(estimate("marble"), {"jl": 50.0, "pc": None})
    assert got == ParkEstimate(0.56 * 50.0 - 6.1, "June Lake only", 13)


def test_marble_never_goes_below_zero() -> None:
    got = estimate_depth(estimate("marble"), {"jl": 2.0})
    assert got == ParkEstimate(0.0, "June Lake only", 13)


def test_marble_without_june_lake_has_no_estimate() -> None:
    assert estimate_depth(estimate("marble"), {"pc": 10.0}) is None


def test_lone_butte_with_every_station() -> None:
    got = estimate_depth(estimate("lonebutte"), {"sm": 40.0, "sl": 60.0, "pc": 10.0})
    expected = (0.782 * 40.0 + (0.353 * 60.0 + 0.832 * 10.0)) / 2
    assert got == ParkEstimate(expected, "Spencer Meadow + Surprise Lakes + Pepper Creek", 7)


def test_lone_butte_without_pepper_creek_uses_surprise_lakes_alone() -> None:
    got = estimate_depth(estimate("lonebutte"), {"sm": 40.0, "sl": 60.0})
    expected = (0.782 * 40.0 + 0.439 * 60.0) / 2
    assert got == ParkEstimate(expected, "Spencer Meadow + Surprise Lakes + Pepper Creek", 7)


def test_lone_butte_with_spencer_meadow_alone() -> None:
    got = estimate_depth(estimate("lonebutte"), {"sm": 40.0})
    assert got == ParkEstimate(0.782 * 40.0, "Spencer Meadow only", 9)


@pytest.mark.parametrize(
    ("depths", "expected"),
    [
        ({"sl": 60.0, "pc": 10.0}, 0.353 * 60.0 + 0.832 * 10.0),
        ({"sl": 60.0}, 0.439 * 60.0),
    ],
)
def test_lone_butte_without_spencer_meadow(depths: dict[str, float], expected: float) -> None:
    got = estimate_depth(estimate("lonebutte"), depths)
    assert got == ParkEstimate(expected, "Surprise Lakes", 9)


def test_lone_butte_with_no_stations_has_no_estimate() -> None:
    assert estimate_depth(estimate("lonebutte"), {"pc": 10.0}) is None


# Plan 08, stage D (ADR-0018, Q-0015): a base can also be measured by a
# station at it, shown from the nearest station, or have no number.
def test_a_fitted_base_gives_its_estimate() -> None:
    depths = {"jl": 50.0, "pc": 10.0}
    assert base_depth(PARKS["marble"].snow, depths, STATION_NAMES) == estimate_depth(
        estimate("marble"), depths
    )


def test_a_base_measured_at_a_station_gives_its_depth_and_no_typical_error() -> None:
    got = base_depth(MeasuredAtBase(station="sw"), {"sw": 81.0}, STATION_NAMES)
    assert got == ParkEstimate(81.0, "Swift Creek", None)


def test_a_measured_base_has_no_depth_when_its_station_has_none() -> None:
    assert base_depth(MeasuredAtBase(station="sw"), {"sw": None}, STATION_NAMES) is None


def test_the_nearest_station_never_gives_the_base_a_number() -> None:
    # ADR-0018: the page names the station; its depth is never the base's.
    assert base_depth(NearestStation(station="sw"), {"sw": 81.0}, STATION_NAMES) is None
    assert base_depth(NoSnowNumber(), {"sw": 81.0}, STATION_NAMES) is None


def test_only_a_fit_or_a_station_at_the_base_gives_a_base_number() -> None:
    assert gives_base_number(estimate("marble"))
    assert gives_base_number(MeasuredAtBase(station="sw"))
    assert not gives_base_number(NearestStation(station="sw"))
    assert not gives_base_number(NoSnowNumber())


def test_data_json_names_the_kind_only_when_it_is_not_an_estimate() -> None:
    # A fitted base adds nothing, so St. Helens' data.json is unchanged byte for byte.
    assert snow_fields(estimate("marble")) == {}
    assert snow_fields(MeasuredAtBase(station="sw")) == {
        "snow": {"kind": SnowKind.MEASURED, "station": "sw"}
    }
    assert snow_fields(NearestStation(station="sw")) == {
        "snow": {"kind": SnowKind.NEAREST_STATION, "station": "sw"}
    }
    assert snow_fields(NoSnowNumber()) == {"snow": {"kind": SnowKind.NONE}}
