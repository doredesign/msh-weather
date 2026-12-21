"""Read and check a mountain's config in mountains/<id>.json (plan 08).

Fails loudly, naming the file and the field, on anything that is not the
shape mountain.py describes: a missing field, a wrong type, a repeated key, a
level or sno-park at a point that does not exist, or an estimate whose
outcomes do not cover every way its formulas can come out.
"""

from enum import StrEnum
from itertools import product
from pathlib import Path

from pipeline.json_shape import (
    JsonObject,
    ShapeError,
    as_int,
    as_list,
    as_number,
    as_object,
    as_str,
    field,
    read_json,
)
from pipeline.mountain import (
    Access,
    Box,
    ContextStation,
    Estimate,
    Formula,
    Level,
    Mountain,
    Nomads,
    Outcome,
    Park,
    Point,
    Season,
    Station,
    Summit,
    Term,
)

MOUNTAINS_DIR = Path(__file__).resolve().parents[3] / "mountains"
CONFIG_SUFFIX = ".json"


class Key(StrEnum):
    """The config's field names, as mountains/*.json writes them."""

    ID = "id"
    NAME = "name"
    SUMMIT = "summit"
    LAT = "lat"
    LON = "lon"
    ELEV_FT = "elev_ft"
    NWS_OFFICE = "nws_office"
    NOMADS = "nomads"
    GFS_BOX = "gfs_box"
    HRRR_BOX = "hrrr_box"
    NORTH = "north"
    SOUTH = "south"
    WEST = "west"
    EAST = "east"
    POINTS = "points"
    KEY = "key"
    NWS_GRID = "nws_grid"
    LEVELS = "levels"
    PLACE = "place"
    POINT = "point"
    SEASON = "season"
    STATIONS = "stations"
    CONTEXT_STATIONS = "context_stations"
    TRIPLET = "triplet"
    NOHRSC_ID = "nohrsc_id"
    PARKS = "parks"
    ESTIMATE = "estimate"
    FIT = "fit"
    PARTS = "parts"
    TERMS = "terms"
    STATION = "station"
    COEFFICIENT = "coefficient"
    INTERCEPT = "intercept"
    READINGS = "readings"
    LOO_ERROR_IN = "loo_error_in"
    OUTCOMES = "outcomes"
    FORMULAS = "formulas"
    METHOD = "method"
    TYPICAL_ERROR_IN = "typical_error_in"
    ACCESS = "access"
    URL = "url"


def config_path(mountain_id: str, folder: Path = MOUNTAINS_DIR) -> Path:
    return folder / f"{mountain_id}{CONFIG_SUFFIX}"


def read_mountain(path: Path) -> Mountain:
    """Read and check a mountain's config; fails naming the file and the field."""
    return to_mountain(read_json(path), str(path))


def _object(container: JsonObject, key: Key, where: str) -> JsonObject:
    return as_object(field(container, key, where), f"{where}.{key}")


def _str(container: JsonObject, key: Key, where: str) -> str:
    return as_str(field(container, key, where), f"{where}.{key}")


def _optional_str(container: JsonObject, key: Key, where: str) -> str | None:
    value = field(container, key, where)
    return None if value is None else as_str(value, f"{where}.{key}")


def _number(container: JsonObject, key: Key, where: str) -> float:
    return as_number(field(container, key, where), f"{where}.{key}")


def _int(container: JsonObject, key: Key, where: str) -> int:
    return as_int(field(container, key, where), f"{where}.{key}")


def _objects(container: JsonObject, key: Key, where: str) -> list[tuple[JsonObject, str]]:
    items = as_list(field(container, key, where), f"{where}.{key}")
    return [
        (as_object(item, f"{where}.{key}[{index}]"), f"{where}.{key}[{index}]")
        for index, item in enumerate(items)
    ]


def _box(value: JsonObject, where: str) -> Box:
    box = Box(
        north=_number(value, Key.NORTH, where),
        south=_number(value, Key.SOUTH, where),
        west=_number(value, Key.WEST, where),
        east=_number(value, Key.EAST, where),
    )
    if box.south >= box.north or box.west >= box.east:
        raise ShapeError(f"{where}: south must be below north and west before east, got {box}")
    return box


def _point(value: JsonObject, where: str) -> Point:
    return Point(
        key=_str(value, Key.KEY, where),
        lat=_number(value, Key.LAT, where),
        lon=_number(value, Key.LON, where),
        nws_grid=_str(value, Key.NWS_GRID, where),
    )


def _level(value: JsonObject, where: str) -> Level:
    season = _optional_str(value, Key.SEASON, where)
    if season is not None and season not in set(Season):
        raise ShapeError(f"{where}.{Key.SEASON}: expected one of {list(Season)}, got {season!r}")
    return Level(
        id=_str(value, Key.ID, where),
        name=_str(value, Key.NAME, where),
        place=_str(value, Key.PLACE, where),
        point=_str(value, Key.POINT, where),
        elev_ft=_int(value, Key.ELEV_FT, where),
        season=None if season is None else Season(season),
    )


def _station(value: JsonObject, where: str) -> Station:
    return Station(
        key=_str(value, Key.KEY, where),
        name=_str(value, Key.NAME, where),
        triplet=_str(value, Key.TRIPLET, where),
        lat=_number(value, Key.LAT, where),
        lon=_number(value, Key.LON, where),
        elev_ft=_int(value, Key.ELEV_FT, where),
        nws_grid=_str(value, Key.NWS_GRID, where),
        nohrsc_id=_optional_str(value, Key.NOHRSC_ID, where),
    )


def _context_stations(container: JsonObject, where: str) -> tuple[ContextStation, ...]:
    """The stations shown for context only; a config without the list has none."""
    if Key.CONTEXT_STATIONS not in container:
        return ()
    return tuple(
        ContextStation(
            key=_str(value, Key.KEY, at),
            name=_str(value, Key.NAME, at),
            triplet=_str(value, Key.TRIPLET, at),
            lat=_number(value, Key.LAT, at),
            lon=_number(value, Key.LON, at),
            elev_ft=_int(value, Key.ELEV_FT, at),
        )
        for value, at in _objects(container, Key.CONTEXT_STATIONS, where)
    )


def _formula(value: JsonObject, where: str) -> Formula:
    terms = tuple(
        Term(
            station=_str(term, Key.STATION, term_where),
            coefficient=_number(term, Key.COEFFICIENT, term_where),
        )
        for term, term_where in _objects(value, Key.TERMS, where)
    )
    if not terms:
        raise ShapeError(f"{where}.{Key.TERMS}: a formula needs at least one station")
    return Formula(
        terms=terms,
        intercept=_number(value, Key.INTERCEPT, where),
        readings=_int(value, Key.READINGS, where),
        loo_error_in=_number(value, Key.LOO_ERROR_IN, where),
    )


def _formula_index(value: object, where: str) -> int | None:
    return None if value is None else as_int(value, where)


def _outcome(value: JsonObject, where: str) -> Outcome:
    used = as_list(field(value, Key.FORMULAS, where), f"{where}.{Key.FORMULAS}")
    return Outcome(
        formulas=tuple(
            _formula_index(index, f"{where}.{Key.FORMULAS}[{position}]")
            for position, index in enumerate(used)
        ),
        method=_str(value, Key.METHOD, where),
        typical_error_in=_int(value, Key.TYPICAL_ERROR_IN, where),
    )


def _estimate(value: JsonObject, where: str) -> Estimate:
    parts_where = f"{where}.{Key.PARTS}"
    parts = tuple(
        tuple(
            _formula(as_object(formula, f"{parts_where}[{part}][{index}]"), parts_where)
            for index, formula in enumerate(as_list(formulas, f"{parts_where}[{part}]"))
        )
        for part, formulas in enumerate(as_list(field(value, Key.PARTS, where), parts_where))
    )
    estimate = Estimate(
        fit=_str(value, Key.FIT, where),
        parts=parts,
        outcomes=tuple(_outcome(item, at) for item, at in _objects(value, Key.OUTCOMES, where)),
    )
    _check_outcomes(estimate, where)
    return estimate


def _check_outcomes(estimate: Estimate, where: str) -> None:
    """Every combination the formulas can produce has exactly one outcome."""
    wanted = _combinations(estimate.parts)
    named = [outcome.formulas for outcome in estimate.outcomes]
    if sorted(named, key=str) != sorted(wanted, key=str):
        raise ShapeError(
            f"{where}.{Key.OUTCOMES}: expected one outcome for each of {wanted}, got {named}"
        )


def _combinations(parts: tuple[tuple[Formula, ...], ...]) -> list[tuple[int | None, ...]]:
    """Each way the parts can come out, leaving out the one where none could."""
    choices: list[list[int | None]] = [[*range(len(formulas)), None] for formulas in parts]
    return [done for done in product(*choices) if any(c is not None for c in done)]


def _park(value: JsonObject, where: str) -> Park:
    return Park(
        key=_str(value, Key.KEY, where),
        name=_str(value, Key.NAME, where),
        point=_str(value, Key.POINT, where),
        elev_ft=_int(value, Key.ELEV_FT, where),
        estimate=_estimate(_object(value, Key.ESTIMATE, where), f"{where}.{Key.ESTIMATE}"),
    )


def _access(container: JsonObject, where: str) -> Access | None:
    if Key.ACCESS not in container:
        return None
    value = _object(container, Key.ACCESS, where)
    at = f"{where}.{Key.ACCESS}"
    return Access(key=_str(value, Key.KEY, at), url=_str(value, Key.URL, at))


def to_mountain(value: object, where: str) -> Mountain:
    config = as_object(value, where)
    summit = _object(config, Key.SUMMIT, where)
    nomads = _object(config, Key.NOMADS, where)
    mountain = Mountain(
        id=_str(config, Key.ID, where),
        name=_str(config, Key.NAME, where),
        summit=Summit(
            lat=_number(summit, Key.LAT, f"{where}.{Key.SUMMIT}"),
            lon=_number(summit, Key.LON, f"{where}.{Key.SUMMIT}"),
            elev_ft=_int(summit, Key.ELEV_FT, f"{where}.{Key.SUMMIT}"),
        ),
        nws_office=_str(config, Key.NWS_OFFICE, where),
        nomads=Nomads(
            gfs_box=_box(_object(nomads, Key.GFS_BOX, where), f"{where}.{Key.GFS_BOX}"),
            hrrr_box=_box(_object(nomads, Key.HRRR_BOX, where), f"{where}.{Key.HRRR_BOX}"),
        ),
        points=tuple(_point(item, at) for item, at in _objects(config, Key.POINTS, where)),
        levels=tuple(_level(item, at) for item, at in _objects(config, Key.LEVELS, where)),
        stations=tuple(_station(item, at) for item, at in _objects(config, Key.STATIONS, where)),
        context_stations=_context_stations(config, where),
        parks=tuple(_park(item, at) for item, at in _objects(config, Key.PARKS, where)),
        access=_access(config, where),
    )
    _check_references(mountain, where)
    return mountain


def _check_references(mountain: Mountain, where: str) -> None:
    """Every key is unique, and every name a level, park or formula uses exists."""
    points = [point.key for point in mountain.points]
    stations = [station.key for station in mountain.stations]
    shown = [*stations, *(station.key for station in mountain.context_stations)]
    triplets = [s.triplet for s in (*mountain.stations, *mountain.context_stations)]
    for kind, keys in (
        ("point keys", points),
        ("station keys", shown),
        ("station triplets", triplets),
    ):
        if len(set(keys)) != len(keys):
            raise ShapeError(f"{where}: {kind} repeat: {keys}")
    if set(points) & set(shown):
        raise ShapeError(f"{where}: a station key is also a point key: {set(points) & set(shown)}")
    for user, point in [(level.id, level.point) for level in mountain.levels] + [
        (park.key, park.point) for park in mountain.parks
    ]:
        if point not in points:
            raise ShapeError(f"{where}: {user} names point {point!r}, not one of {points}")
    for park in mountain.parks:
        used = {term.station for part in park.estimate.parts for f in part for term in f.terms}
        if unknown := used - set(stations):
            raise ShapeError(f"{where}: {park.key}'s estimate names unknown stations {unknown}")
