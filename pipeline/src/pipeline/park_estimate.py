"""A sno-park's snow depth: a fitted estimate, or a station's reading (plan 08).

The formulas and their fits live in the mountain's config (mountain.Estimate);
estimate_depth is the one rule that applies them, moved from update.py's
est_marble and est_lonebutte without changing a number. Each part takes the
first of its formulas whose stations all have a depth; the estimate is the
mean of the parts that could be worked out, never below zero.

base_depth covers every kind of base (ADR-0018, Q-0015): a station at the base
gives its own reading, with no typical error; the nearest station and a base
with no station give the base no number at all, since the page never calls a
station's depth the base's. data.json carries that station under "stations",
and each base's kind under "snow" (snow_fields), except for a fitted estimate,
whose data.json is the same as before plan 08.
"""

from collections.abc import Mapping
from dataclasses import dataclass

from pipeline.mountain import (
    BaseSnow,
    Estimate,
    Formula,
    MeasuredAtBase,
    NearestStation,
    NoSnowNumber,
    SnowKind,
)


@dataclass(frozen=True)
class ParkEstimate:
    depth_in: float
    method: str  # how it was worked out, or the station's name when measured
    typical_error_in: int | None  # None for a reading, which has no fitted error


# data.json's fields for a base's kind of snow.
SNOW_FIELD = "snow"
SNOW_KIND_FIELD = "kind"
SNOW_STATION_FIELD = "station"


def _apply(formula: Formula, depths: Mapping[str, float | None]) -> float | None:
    values = [depths.get(term.station) for term in formula.terms]
    known = [value for value in values if value is not None]
    if len(known) != len(values):
        return None
    total = sum(term.coefficient * value for term, value in zip(formula.terms, known, strict=True))
    return total + formula.intercept


def estimate_depth(estimate: Estimate, depths: Mapping[str, float | None]) -> ParkEstimate | None:
    """The estimate from one set of station depths, or None if no part can be worked out."""
    values: list[float] = []
    used: list[int | None] = []
    for formulas in estimate.parts:
        found = next(
            (
                (index, value)
                for index, formula in enumerate(formulas)
                if (value := _apply(formula, depths)) is not None
            ),
            None,
        )
        used.append(None if found is None else found[0])
        if found is not None:
            values.append(found[1])
    if not values:
        return None
    outcome = next(o for o in estimate.outcomes if o.formulas == tuple(used))
    return ParkEstimate(
        depth_in=max(0.0, sum(values) / len(values)),
        method=outcome.method,
        typical_error_in=outcome.typical_error_in,
    )


def gives_base_number(snow: BaseSnow) -> bool:
    """Only a fit or a station at the base gives the base a depth of its own."""
    return isinstance(snow, Estimate | MeasuredAtBase)


def base_depth(
    snow: BaseSnow, depths: Mapping[str, float | None], station_names: Mapping[str, str]
) -> ParkEstimate | None:
    """The base's depth from one set of station depths, or None if it has none."""
    match snow:
        case Estimate():
            return estimate_depth(snow, depths)
        case MeasuredAtBase(station=station):
            depth = depths.get(station)
            if depth is None:
                return None
            return ParkEstimate(depth, station_names[station], None)
        case NearestStation() | NoSnowNumber():
            return None


def snow_fields(snow: BaseSnow) -> dict[str, dict[str, str]]:
    """What data.json says about the base's kind: nothing for a fitted estimate."""
    match snow:
        case Estimate():
            return {}
        case MeasuredAtBase(station=station):
            return {SNOW_FIELD: {SNOW_KIND_FIELD: SnowKind.MEASURED, SNOW_STATION_FIELD: station}}
        case NearestStation(station=station):
            kind = SnowKind.NEAREST_STATION
            return {SNOW_FIELD: {SNOW_KIND_FIELD: kind, SNOW_STATION_FIELD: station}}
        case NoSnowNumber():
            return {SNOW_FIELD: {SNOW_KIND_FIELD: SnowKind.NONE}}
