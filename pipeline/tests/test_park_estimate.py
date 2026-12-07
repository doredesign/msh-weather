"""The config's estimate rule gives update.py's old answers (est_marble, est_lonebutte).

The expected values are update.py's formulas written out by hand, as they
stood before plan 08 moved them into mountains/mt-st-helens.json.
"""

from dataclasses import replace

import pytest

from pipeline.mountain import Estimate, MeasuredAtBase
from pipeline.mountain_read import config_path, read_mountain
from pipeline.park_estimate import ParkEstimate, SnowNotBuiltError, estimate_depth, fitted_estimate

ST_HELENS = read_mountain(config_path("mt-st-helens"))
PARKS = {park.key: park for park in ST_HELENS.parks}


def estimate(key: str) -> Estimate:
    return fitted_estimate(PARKS[key])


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


def test_a_base_measured_at_a_station_is_refused_until_it_is_built() -> None:
    measured = replace(PARKS["marble"], snow=MeasuredAtBase(station="jl"))
    with pytest.raises(SnowNotBuiltError, match="marble's snow is MeasuredAtBase"):
        _ = fitted_estimate(measured)
