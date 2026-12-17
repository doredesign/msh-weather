"""A sno-park's estimated snow depth from nearby SNOTEL depths (plan 08).

The formulas and their fits live in the mountain's config (mountain.Estimate);
this is the one rule that applies them, moved from update.py's est_marble and
est_lonebutte without changing a number. Each part takes the first of its
formulas whose stations all have a depth; the estimate is the mean of the
parts that could be worked out, never below zero. It also names the
stations the formulas used, for the note on how the number was worked out
(plan 09).
"""

from collections.abc import Mapping
from dataclasses import dataclass

from pipeline.mountain import Estimate, Formula


@dataclass(frozen=True)
class ParkEstimate:
    depth_in: float
    method: str
    typical_error_in: int
    stations: tuple[str, ...]  # the stations the formulas used, in formula order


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
    stations: list[str] = []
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
            stations.extend(
                term.station for term in formulas[found[0]].terms if term.station not in stations
            )
    if not values:
        return None
    outcome = next(o for o in estimate.outcomes if o.formulas == tuple(used))
    return ParkEstimate(
        depth_in=max(0.0, sum(values) / len(values)),
        method=outcome.method,
        typical_error_in=outcome.typical_error_in,
        stations=tuple(stations),
    )
