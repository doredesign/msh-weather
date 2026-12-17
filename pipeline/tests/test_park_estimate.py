"""The config's estimate rule gives update.py's old answers (est_marble, est_lonebutte).

The expected values are update.py's formulas written out by hand, as they
stood before plan 08 moved them into mountains/mt-st-helens.json.
"""

import pytest

from pipeline.mountain import Park
from pipeline.mountain_read import config_path, read_mountain
from pipeline.park_estimate import ParkEstimate, estimate_depth

ST_HELENS = read_mountain(config_path("mt-st-helens"))
PARKS = {park.key: park for park in ST_HELENS.parks}


def park(key: str) -> Park:
    return PARKS[key]


def test_marble_with_june_lake_and_pepper_creek() -> None:
    got = estimate_depth(park("marble").estimate, {"jl": 50.0, "pc": 10.0})
    assert got == ParkEstimate(
        0.144 * 50.0 + 1.546 * 10.0, "June Lake + Pepper Creek", 8, ("jl", "pc")
    )


def test_marble_with_june_lake_alone() -> None:
    got = estimate_depth(park("marble").estimate, {"jl": 50.0, "pc": None})
    assert got == ParkEstimate(0.56 * 50.0 - 6.1, "June Lake only", 13, ("jl",))


def test_marble_never_goes_below_zero() -> None:
    got = estimate_depth(park("marble").estimate, {"jl": 2.0})
    assert got == ParkEstimate(0.0, "June Lake only", 13, ("jl",))


def test_marble_without_june_lake_has_no_estimate() -> None:
    assert estimate_depth(park("marble").estimate, {"pc": 10.0}) is None


def test_lone_butte_with_every_station() -> None:
    got = estimate_depth(park("lonebutte").estimate, {"sm": 40.0, "sl": 60.0, "pc": 10.0})
    expected = (0.782 * 40.0 + (0.353 * 60.0 + 0.832 * 10.0)) / 2
    method = "Spencer Meadow + Surprise Lakes + Pepper Creek"
    assert got == ParkEstimate(expected, method, 7, ("sm", "sl", "pc"))


def test_lone_butte_without_pepper_creek_uses_surprise_lakes_alone() -> None:
    got = estimate_depth(park("lonebutte").estimate, {"sm": 40.0, "sl": 60.0})
    expected = (0.782 * 40.0 + 0.439 * 60.0) / 2
    method = "Spencer Meadow + Surprise Lakes + Pepper Creek"
    assert got == ParkEstimate(expected, method, 7, ("sm", "sl"))


def test_lone_butte_with_spencer_meadow_alone() -> None:
    got = estimate_depth(park("lonebutte").estimate, {"sm": 40.0})
    assert got == ParkEstimate(0.782 * 40.0, "Spencer Meadow only", 9, ("sm",))


@pytest.mark.parametrize(
    ("depths", "expected", "stations"),
    [
        ({"sl": 60.0, "pc": 10.0}, 0.353 * 60.0 + 0.832 * 10.0, ("sl", "pc")),
        ({"sl": 60.0}, 0.439 * 60.0, ("sl",)),
    ],
)
def test_lone_butte_without_spencer_meadow(
    depths: dict[str, float], expected: float, stations: tuple[str, ...]
) -> None:
    got = estimate_depth(park("lonebutte").estimate, depths)
    assert got == ParkEstimate(expected, "Surprise Lakes", 9, stations)


def test_lone_butte_with_no_stations_has_no_estimate() -> None:
    assert estimate_depth(park("lonebutte").estimate, {"pc": 10.0}) is None
